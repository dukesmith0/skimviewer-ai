"""Starts the server with the settings in this repository, as Claude Code and Codex do, and asks it something.
Also checks that every command and option in the skill exists.

    python tests/connect.py [SKIMVIEW.exe]
"""
import json, os, re, shutil, struct, subprocess, sys, tempfile, tomllib
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = {"inspect", "find", "measure", "section", "check", "render", "diff"}


def cube(size):
    """A closed STL file with 12 triangles."""
    out = []
    for axis, side in product(range(3), (0, 1)):
        a, b, c, d = [[*corner[:axis], side, *corner[axis:]] for corner in ([0, 0], [1, 0], [1, 1], [0, 1])]
        for three in ((a, b, c), (a, c, d)):
            outward = three if side == (axis != 1) else three[::-1]
            out.append(struct.pack("<12fH", 0, 0, 0, *(size * v for corner in outward for v in corner), 0))
    return bytes(80) + struct.pack("<I", len(out)) + b"".join(out)


def talk(command, folder, start_in):
    messages = [("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}}), ("tools/list", {}),
                ("tools/call", {"name": "inspect", "arguments": {"file": str(folder / "cube.stl"), "units": "mm"}}),
                ("tools/call", {"name": "inspect", "arguments": {"file": str(folder.parent / "secret.stl"), "units": "mm"}}),
                ("tools/call", {"name": "inspect", "arguments": {"file": str(folder / "bearing.step")}})]
    server = subprocess.Popen(command, cwd=start_in, stdin=subprocess.PIPE, stdout=subprocess.PIPE, env={**os.environ, "SKIMVIEW_CACHE": str(folder.parent / "cache")})
    answers = []
    for number, (method, parameters) in enumerate(messages):
        server.stdin.write(json.dumps({"jsonrpc": "2.0", "id": number, "method": method, "params": parameters}).encode() + b"\n")
        server.stdin.flush()
        answers.append(json.loads(server.stdout.readline())["result"])
        if number == 0:
            server.stdin.write(b'{"jsonrpc": "2.0", "method": "notifications/initialized"}\n')
    server.stdin.close()
    assert server.wait(10) == 0
    return answers


def skill(exe):
    text = (ROOT / "plugins/cli/skills/skimview/SKILL.md").read_text("utf-8")
    rows = [line for line in text.splitlines() if line.startswith("| `skimview ")]
    for row in rows:
        name = row.split()[2]
        shown = subprocess.run([exe, name, "--help"], capture_output=True, text=True, encoding="utf-8")
        assert shown.returncode == 0, f"there is no command {name}"
        for option in re.findall(r"--[a-z-]+", row):
            assert option + " " in shown.stdout, f"{name} has no {option}"
    assert TOOLS <= {row.split()[2] for row in rows}, "a command is missing in the skill"
    print(f"Skill: all {len(rows)} commands and their options exist")


def main(exe=None):
    exe = os.path.abspath(exe or shutil.which("skimview") or sys.exit("skimview is not on the PATH. Pass the path to it"))
    with tempfile.TemporaryDirectory() as outside:
        folder = Path(outside).resolve() / "models"
        folder.mkdir()
        (folder / "cube.stl").write_bytes(cube(10))
        (folder.parent / "secret.stl").write_bytes(cube(10))
        shutil.copy(ROOT / "tests/models/bearing.step", folder)
        claude = json.loads((ROOT / "plugins/mcp/.mcp.json").read_text("utf-8"))["mcpServers"]["skimviewer"]
        codex = tomllib.loads((ROOT / "codex/config.toml").read_text("utf-8"))["mcp_servers"]["skimviewer"]
        # Claude Code fills in the folder. Codex starts the server there.
        for name, server, start_in in (("Claude Code", claude, ROOT), ("Codex", codex, folder)):
            assert server["command"] == "skimview"
            arguments = [a.replace("${CLAUDE_PROJECT_DIR}", str(folder)) for a in server["args"]]
            _, tools, allowed, refused, step = talk([exe, *arguments], folder, start_in)
            assert {t["name"] for t in tools["tools"]} == TOOLS, tools
            facts = json.loads(allowed["content"][0]["text"])
            assert not allowed.get("isError") and abs(facts["whole"]["volume"] - 1000) < 1e-3, facts
            assert refused["isError"] and "not in a folder" in refused["content"][0]["text"], refused
            assert not step.get("isError") and json.loads(step["content"][0]["text"])["bodies"] == 1, step
            print(f"{name}: seven tools, the right volume, a STEP file, and no file from outside the folder")
    skill(exe)


if __name__ == "__main__":
    main(*sys.argv[1:])
