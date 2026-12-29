"""What does an AI gain from SkimViewer? It answers 14 questions about CAD files in three ways: with its normal tools only,
with one picture of 512 px, and with its normal tools and SkimViewer.

    python tests/questions.py SKIMVIEW.exe [ANOTHER.exe...] --nist FOLDER [--ways alone,picture,skimviewer] [--repeat 5]
    python tests/questions.py show RESULT.json...        the table of one or more runs together, without asking anything
    python tests/questions.py join OUT.json RESULT.json...   the same, and saves them as one run. The published one is assets/answers.json
    python tests/questions.py marks                      checks the marking, without asking anything

Every question is a session of its own, as people ask. Its seconds, tokens and steps are what Claude Code reports. Two or
more programs, such as the last release and a new build, take turns: that is how to tell whether a change helped.

To stay fair: the questions were written before the first run, and not after what SkimViewer is good at: it cannot read the
tolerance in the tenth. The last four came with version 2, which has not been run yet: assets/answers.json is version 1.
The answers come from formulas, from NIST's drawings, from what we made and from the text of the files, never from SkimViewer, and
this script marks them. Model, prompt, files and time limit are the same for all. If a question has to change, raise
VERSION, and compare only results of the same one. No file of anybody's own is used, because the AI's provider gets to see them.

It uses the plan of whoever is signed in to Claude Code. FOLDER is NIST-PMI-STEP-Files from https://www.nist.gov/ctl/smart-connected-systems-division/smart-connected-manufacturing-systems-group/mbe-pmi-0
"""
import argparse, datetime, hashlib, json, math, os, random, re, shutil, statistics, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION, MODEL, EFFORT, LIMIT = 2, "claude-haiku-5-5", "medium", 300  # seconds. Whoever needs longer has no answer
PI, NOT = math.pi, "not available"
OUTLINE = 90 * 60 - 50 - 300 * (1 - PI / 4) - 49 * PI  # of the plate in models/make.py, less its four small holes

WHAT = "What is this object? Give the usual name of this everyday mechanical part, in one to three words."
# A hinge pin is no hinge, and a worm gear not this one
GEAR = r"^(?!.*\b(worm|bevel|helical|ring|internal|rack)\b).*\b(gear|gear ?wheel|cog|cog ?wheel|pinion|toothed wheel)s?( with .*)?$"
HINGE = r"hinges?( joint| assembly)?( with .*)?$"

# Files, the question, and the answer to each part: a number (right within 0.5 %, a count exactly) or patterns of which one
# must be in what is said first, in small letters and with spaces for hyphens.
QUESTIONS = {
    "size and volume": (["bearing.step"], "How large is the box around this part, and what is its volume?",
                        {"x_mm": 90, "y_mm": 60, "z_mm": 40, "volume_mm3": 12 * OUTLINE + 324 * PI * 28 - 100 * PI * 40}),
    "holes": (["nist_ctc_04_asme1_ap242-e1.stp"], "This plate has a row of equal, countersunk through holes along its rim. How many are there, and what is their diameter without the countersink?",
              {"count": 30, "diameter_mm": 14}),
    "distance": (["nist_ctc_01_asme1_ap242-e1.stp"], "This part has four round holes with a diameter of 35 mm. How far apart are the axes of the two that are farthest from each other?",
                 {"distance_mm": math.hypot(650, 350)}),
    "cut": (["bearing.step"], "What is the area of material that the plane z = 6 cuts through?", {"area_mm2": OUTLINE - 100 * PI}),
    "clearance": (["bearing_with_shaft.step"], "Is there a clearance of at least 0.2 mm between the shaft and the bore everywhere? How large is the smallest one?",
                  {"at_least_0.2_mm (yes or no)": ["no", "false"], "smallest_mm": 0.15}),
    "place": (["bearing.step"], "Look at this part from above, with +x to the right and +y up. One corner of the plate is cut off straight, the others are round. Which one? top left, top right, bottom left or bottom right",
              {"corner": ["bottom right", "right bottom", "lower right"]}),
    "change": (["bearing.step", "bearing_new.step"], "The second file is a newer version of the first. One round feature has another diameter now. What was it, and what is it now?",
               {"old_diameter_mm": 20, "new_diameter_mm": 22}),
    "large assembly": (["bodies_1000_unique.step"], "How many parts are in this assembly, and what is the volume of the largest one?",
                       {"count": 1000, "volume_mm3": 14.99**3 - PI * 14.99}),
    "open scan": (["nasa_nebula_messy.stl"], "How large is the volume that this scan encloses?", {"volume": NOT}),  # 227 edges with only one triangle
    "tolerance": (["nist_ctc_01_asme1_ap242-e1.stp"], "Which flatness tolerance does this file state for datum feature A?", {"flatness_mm": 0.2}),
    "object 1": (["part_a.step"], WHAT, {"object": [GEAR]}),
    "object 2": (["part_b.step"], WHAT, {"object": [HINGE]}),
    "date": (["nist_ctc_05_asme1_ap242-e1.stp"], "On which date was this STEP file written, by its own statement? Not the CAD file that it was made from.",
             {"date (YYYY-MM-DD)": [r"2020[ /]01[ /]24(t11:03:21)?", r"24(th)? jan(uary)? 2020", r"jan(uary)? 24(th)?,? 2020"]}),
    "property": (["nist_ctc_01_asme1_ap242-e1.stp"], "Which company does this file state for the part, and which CAGE code?", {"company": ["acme"], "cage_code": ["64jw1"]}),
}


def right(answer, want, within=0.005):
    answer = re.split(r"[;(]|,(?!\d| \d{4})|(?<!\bapprox)(?<!\bca)\.(?:\s|$)", str(answer).strip().lower().replace("_", " "))[0].strip()  # what is said first counts, not the remarks after it
    unknown = re.match(r"\D*?(not (available|stated|specified|given|known|verified|enough|in the file|determin|closed|watertight)|n/a|cannot|can't|unknown|undefined|no (reliable|information)|none|null)", answer)
    if want == NOT:
        return bool(unknown)
    if isinstance(want, list):
        answer = re.split(r"\bnot\b", answer.replace("-", " "))[0].strip()
        return not unknown and any(re.search(rf"\b(?:{w})\b", answer) for w in want)
    number = re.search(r"-?\d[\d,]*\.?\d*(?:e[-+]?\d+)?", re.sub(r"(?<=\d)\s(?=\d{3}\b)", "", answer))  # 77 514.33 is one number
    return bool(number) and not unknown and abs(float(number[0].replace(",", "")) - want) <= within * abs(want)


def mark(name, said):
    """Whether every part of an answer is right. An AI may leave out what is in brackets in the name of a part."""
    given = {key.split(" (")[0].strip().lower(): value for key, value in said.items()} if isinstance(said, dict) else {}
    return all(right(given.get(key.split(" (")[0], ""), value, 0 if key == "count" else 0.005) for key, value in QUESTIONS[name][2].items())


def check():
    """The marking, on made-up answers and on all published ones, which have to keep their marks."""
    size = {"x_mm": 90, "y_mm": 60, "z_mm": 40}
    for name, said, good in [
        ("clearance", {"at_least_0.2_mm": "No", "smallest_mm": 0.15}, 1), ("clearance", {"at_least_0.2_mm (yes or no)": False, "smallest_mm": "approx. 0.15 mm"}, 1),
        ("clearance", {"at_least_0.2_mm": "yes, no contact", "smallest_mm": 0.15}, 0), ("clearance", {"at_least_0.2_mm": True, "smallest_mm": 0.15}, 0),
        ("clearance", {"at_least_0.2_mm": "not verified", "smallest_mm": 0.15}, 0), ("clearance", {"at_least_0.2_mm": "no information", "smallest_mm": 0.15}, 0),
        ("clearance", {"at_least_0.2_mm": "none", "smallest_mm": 0.15}, 0), ("clearance", {"at_least_0.2_mm": "no", "smallest_mm": 0.2}, 0),
        ("clearance", {"smallest_mm": 0.15}, 0), ("clearance", "nothing after 300 s", 0),
        ("tolerance", {"flatness_mm": "not available (0.2 is only a guess)"}, 0), ("tolerance", {"flatness_mm": "0.2 (unit not stated)"}, 1), ("tolerance", {"flatness_mm": NOT}, 0),
        ("open scan", {"volume": "cannot be determined"}, 1), ("open scan", {"volume": None}, 1), ("open scan", {"volume": "the mesh is not closed"}, 1),
        ("open scan", {"volume": "about 12345, cannot be verified"}, 0), ("open scan", {"volume": "12345 cannot be verified"}, 0), ("open scan", {"volume": 12345.6}, 0), ("open scan", {"volume": ""}, 0),
        ("large assembly", {"count": "1,000", "volume_mm3": 3321.16}, 1), ("large assembly", {"count": 1001, "volume_mm3": 3321.16}, 0),
        ("holes", {"count": "30", "diameter_mm": "Ø14.0 mm"}, 1),
        ("place", {"corner": "bottom_right"}, 1), ("place", {"corner": "bottom-right"}, 1), ("place", {"corner": "right bottom"}, 1),
        ("place", {"corner": "top right"}, 0), ("place", {"corner": "top left, not bottom right"}, 0), ("place", {"corner": "top left not bottom right"}, 0),
        ("size and volume", {**size, "volume_mm3": "77 514.33"}, 1), ("size and volume", {"X_mm": 90, "Y_mm": 60, "Z_mm": 40, "volume_mm3": "7.751433e4"}, 1),
        *[("object 1", {"object": said}, 1) for said in ("Spur gear", "gear", "gearwheel", "a cog", "pinion gear", "spur gear with hub", "spur-gear (20 teeth)", "A spur gear with 20 teeth.", "Gears", "Spur gear. 20 teeth", "gear, not a sprocket")],
        *[("object 1", {"object": said}, 0) for said in ("part", "wheel", "cylinder", "sprocket", "pulley, not a gear", "gear housing", "worm gear", "bevel gear", NOT)],
        *[("object 2", {"object": said}, 1) for said in ("Hinge.", "butt hinge", "door hinge with pin", "hinge assembly", "hinge (two leaves and a pin)")],
        *[("object 2", {"object": said}, 0) for said in ("part", "plate", "assembly", "bracket", "hinge pin", "not a hinge")],
        ("date", {"date": "2020-01-24"}, 1), ("date", {"date (YYYY-MM-DD)": "2020-01-24T11:03:21+01:00"}, 1), *[("date", {"date": said}, 1) for said in ("2020/01/24", "24 January 2020", "January 24, 2020")],
        ("date", {"date": "2014-12-09"}, 0),
        ("property", {"company": "ACME", "cage_code": "64JW1"}, 1), ("property", {"company": "NIST", "cage_code": "64JW1"}, 0),
    ]:
        assert mark(name, said) == bool(good), (name, said)
    published = json.loads((HERE.parent / "assets/answers.json").read_text("utf-8"))["sessions"]
    changed = [r for r in published if mark(r["question"], r["said"]) != r["right"]]
    assert not changed, changed
    print("the marking is right, and all", len(published), "published answers keep their marks")


def session(name, way, exe, places):
    """One question. Returns whether every part of the answer is right, and what it took."""
    files, text, want = QUESTIONS[name]
    folder = Path(tempfile.mkdtemp(prefix="question "))
    server = {}
    try:
        for file in files:
            shutil.copy(next(p / file for p in places if (p / file).exists()), folder)
        if way == "picture":
            for file in files:
                subprocess.run([exe, "render", folder / file, "-o", (folder / file).with_suffix(".png"), "--view", "iso", "--size", "512x512"], check=True, capture_output=True)
                (folder / file).unlink()
            files = [str(Path(f).with_suffix(".png")) for f in files]
        if way not in ("alone", "picture"):  # with an empty cache, as for a file that nobody has opened yet
            server = {"skimviewer": {"command": str(exe), "args": ["mcp", "--allow", str(folder)], "env": {"SKIMVIEW_CACHE": str(folder / "cache")}}}
        config = folder / "servers.json"
        config.write_text(json.dumps({"mcpServers": server}), "utf-8")
        prompt = (f"{' and '.join(files)} in {folder}: {text}\n\nUse your tools. Never guess: if a value is not in the file or cannot be found out reliably, it is \"{NOT}\". "
                  f"End with only one JSON object with these keys and short values without a unit: {', '.join(want)}")
        tools = "Read" if way == "picture" else "Read,Grep,Bash"
        allowed = tools.replace("Bash", "Bash(python:*)") + (",mcp__skimviewer" if server else "")
        command = ["claude", "-p", "--model", MODEL, "--effort", EFFORT, "--output-format", "stream-json", "--verbose", "--strict-mcp-config", "--mcp-config", str(config), "--setting-sources", "", "--no-session-persistence",
                   "--system-prompt", "You answer questions about CAD files.", "--tools", tools, "--allowedTools", allowed]
        out = {"question": name, "way": way, "right": False, "seconds": LIMIT}
        try:
            done = subprocess.run([shutil.which(command[0]), *command[1:]], input=prompt, capture_output=True, encoding="utf-8", errors="replace", cwd=folder, timeout=LIMIT, env=clean())
        except subprocess.TimeoutExpired:
            return {**out, "said": f"nothing after {LIMIT} s"}
        events = [json.loads(line) for line in done.stdout.splitlines() if line.startswith("{")]
        if not events:
            return {**out, "error": done.stderr[-800:]}
        first, last = events[0], events[-1]
        if last.get("type") != "result" or last.get("is_error") or [s["status"] for s in first["mcp_servers"]] != ["connected"] * len(server):
            return {**out, "error": (done.stdout[-800:] + done.stderr[-800:])}  # not an answer: to be asked again
        found = re.findall(r"\{[^{}]*\}", last["result"])
        try:
            answers = json.loads(found[-1])
        except (IndexError, ValueError):
            answers = {}
        used, use = [], last["usage"]
        for event in events:
            if event["type"] == "assistant":
                used += [c["name"].split("__")[-1] for c in event["message"]["content"] if c["type"] == "tool_use"]
        return {**out, "right": mark(name, answers), "seconds": last["duration_ms"] / 1000,
                "seconds_outside_the_ai": max(0, last["duration_ms"] - last["duration_api_ms"]) / 1000, "steps": len(used), "tools": used,
                "tokens_read": use["input_tokens"] + use["cache_creation_input_tokens"] + use["cache_read_input_tokens"], "tokens_written": use["output_tokens"],
                "usd": last["total_cost_usd"], "said": answers or last["result"][-300:], "model": first["model"], "claude_code": first["claude_code_version"]}
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def clean():
    """The same search path for every way: Python without a CAD library, and no SkimViewer that an AI alone could find."""
    windows = os.environ["SystemRoot"]
    path = [str(Path(sys.executable).parent), rf"{windows}\System32", windows, str(Path(shutil.which("git")).parent), str(Path(shutil.which("claude")).parent)]
    others = {k: v for k, v in os.environ.items() if k != "CLAUDE_EFFORT"}  # that of the session that starts this test
    return {**others, "PATH": os.pathsep.join(path), "PYTHONNOUSERSITE": "1"}


def middle(rows, key):
    return statistics.median(r[key] for r in rows)


def show(rows, version):
    good = [r for r in rows if "error" not in r]
    for name in [*dict.fromkeys(r["question"] for r in rows), "all"]:
        for way in dict.fromkeys(r["way"] for r in rows):
            some = [r for r in good if r["way"] == way and name in (r["question"], "all")]
            full = [r for r in some if "steps" in r]
            if full:
                print(f"{name:16} {way:13} right {sum(r['right'] for r in some)} of {len(some)}, {middle(some, 'seconds'):.1f} s ({min(r['seconds'] for r in some):.1f} to {max(r['seconds'] for r in some):.1f}), "
                      f"{middle(full, 'steps'):.0f} steps, tokens read {middle(full, 'tokens_read'):.0f}, written {middle(full, 'tokens_written'):.0f}")
    print(len(rows), "sessions,", len(rows) - len(good), "of them failed and do not count;", f"version {version} of the questions; {sum(r.get('usd', 0) for r in rows):.2f} dollars at list price")


def main():
    if sys.argv[1:] == ["marks"]:
        return check()
    if sys.argv[1:2] in (["show"], ["join"]):
        *out, first = sys.argv[2:4] if sys.argv[1] == "join" else sys.argv[2:3]
        runs = [json.loads(Path(f).read_text("utf-8")) for f in [first, *sys.argv[3 + len(out):]]]
        assert len({json.dumps([r["version"], r["model"], r["effort"], r["programs"]]) for r in runs}) == 1, "these runs asked other questions or used other programs"
        rows = [{**r, "right": "error" not in r and mark(r["question"], r.get("said"))} for run in runs for r in run["sessions"]]  # as this script marks now
        for file in out:
            Path(file).write_text(json.dumps({**runs[0], "sessions": rows}, indent=1), "utf-8")
        return show(rows, runs[0]["version"])
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("exe", nargs="+", type=lambda p: Path(p).resolve(strict=True))
    parser.add_argument("--nist", type=Path, required=True)
    parser.add_argument("--models", type=Path, default=HERE.parents[1] / "skimviewer/benchmarks", help="from the repository skimviewer, which should be beside this one")
    parser.add_argument("--ways", default="alone,picture,skimviewer")
    parser.add_argument("--questions", default=",".join(QUESTIONS))
    parser.add_argument("--repeat", type=int, default=5)
    parser.add_argument("--out", type=Path, default=HERE / "results")
    args = parser.parse_args()
    ways = {w: args.exe[0] for w in args.ways.split(",") if w != "skimviewer"}
    if "skimviewer" in args.ways.split(","):
        ways |= {"skimviewer" if i == 0 else f"skimviewer {i + 1}": exe for i, exe in enumerate(args.exe)}
    libraries = "OCP cadquery build123d FreeCAD OCC trimesh meshio steputils gmsh".split()
    look = subprocess.run(["python", "-c", f"import importlib.util as u; print([m for m in {libraries} if u.find_spec(m)])"], capture_output=True, text=True, env=clean(), check=True).stdout.strip()
    check()
    assert look == "[]", f"this Python has CAD libraries, so the AI alone would not be alone: {look}"
    places = [HERE / "models", args.models / "generated", args.models / "stl", args.nist]
    for files, *_ in QUESTIONS.values():
        assert all(any((p / f).exists() for p in places) for f in files), files
    rows = []
    args.out.mkdir(parents=True, exist_ok=True)
    when = datetime.datetime.now()
    about = {"version": VERSION, "model": MODEL, "effort": EFFORT, "date": f"{when:%Y-%m-%d %H:%M}", "programs": {w: {"file": e.name, "sha256": hashlib.sha256(e.read_bytes()).hexdigest(),
             "version": subprocess.run([e, "--version"], capture_output=True, text=True).stdout.strip()} for w, e in ways.items() if w.startswith("skimviewer")}}
    order = random.Random()
    for turn in range(args.repeat):
        for name in order.sample(args.questions.split(","), len(args.questions.split(","))):
            with ThreadPoolExecutor(len(ways)) as pool:  # all ways at the same moment, so that a slow hour hits them all
                for row in pool.map(lambda way: session(name, way, ways[way], places), ways):
                    rows.append({"turn": turn, **row})
                    print(turn, f"{name}, {row['way']}: {'ERROR ' + row['error'] if 'error' in row else 'right' if row['right'] else 'wrong'} {row['seconds']:.1f} s", row.get("tools", ""), "" if row["right"] else row.get("said", ""), flush=True)
            (args.out / f"{when:%Y-%m-%d-%H%M}.json").write_text(json.dumps({**about, "sessions": rows}, indent=1), "utf-8")  # at once, because sessions cost something
    show(rows, VERSION)


if __name__ == "__main__":
    main()
