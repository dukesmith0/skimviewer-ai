<!-- Here: how to connect an assistant, for people and for the assistant itself, and what it gains. Not here: how SkimViewer works, and all numbers and limits of the AI test (docs/BENCHMARKS.md in skimviewer). -->
# SkimViewer for AI assistants

Lets Claude, Codex and other assistants measure, check, compare and draw STEP and STL files on your computer.

- **Measured, not guessed:** every value comes from the geometry and says how exact it is. What a file does not state, such as a tolerance, is "not available"
- **Stays on your computer:** The MCP server and the `skimview` command never open a network connection. The assistant itself sends what it is told, such as sizes and pictures, to whoever runs it

You need Windows and [SkimViewer](https://github.com/dukesmith0/skimviewer) 0.1.2 or newer, which does the work. This repository only connects it.

**The easy way:** give this sentence to Claude Code or Codex.

> Set up SkimViewer for me, following github.com/dukesmith0/skimviewer-ai

## What an AI gains from it

**Answers in 0.40 of the time and with a third fewer tokens, but not more right ones.** 14 questions about CAD files, as people ask them in workshops and forums, five times each, to the same AI: alone with its normal tools, and with SkimViewer.

**The AI is Claude Haiku 5.5** at medium effort. No other model was tested, and with another one it may come out differently.

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/right-dark.svg"><img alt="Right answers and median seconds: 56 of 70 in 7.9 s with SkimViewer, 58 of 70 in 23 s alone" src="assets/right-light.svg"></picture>

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/tokens-dark.svg"><img alt="Right answers and median tokens for one answer: 56 of 70 with 100,545 tokens with SkimViewer, 58 of 70 with 189,686 alone" src="assets/tokens-light.svg"></picture>

The graphs show the middle answer of each. Compared question by question, SkimViewer takes 0.40 of the time (0.28 to 0.58) and 0.66 of the tokens (0.52 to 0.83). [The questions with the right answers](https://github.com/dukesmith0/skimviewer/blob/main/docs/BENCHMARK-QUESTIONS.md), [all numbers and limits of the test](https://github.com/dukesmith0/skimviewer/blob/main/docs/BENCHMARKS.md#answers-for-an-ai-alone-and-with-skimviewer), and [every answer](assets/answers.json).

- **It helps with measuring.** The thinnest wall of a part was right five times of five, and three times alone. The weight of two parts took 7 s instead of 62
- **It cannot read tolerances.** Asked for one, the AI took the wrong holes every time. Alone, it found the tolerance in the text of the file every time
- **What changed between two versions was its weak point.** In the test, `diff` named a moved hole only by the numbers of its faces, and three times of five the AI then said that nothing had moved. The 0.1.2 that was released says which hole moved, and from where to where. The test was not repeated with it, so look twice

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/learn-dark.svg"><img alt="Tokens to read: 487 to 498 for SkimViewer's summary, 47,665 to 8,640,219 for the whole file" src="assets/learn-light.svg"></picture>

This one counts text: all of the file, against its summary from `inspect`, with sizes, number of parts, faces by type, largest parts, radii, area and volume. No AI reads all of a large file, it searches: in an [older test](https://github.com/dukesmith0/skimviewer/blob/main/docs/BENCHMARKS.md#answers-for-an-ai-alone-with-a-picture-with-skimviewer), the AI alone read 358,365 tokens (median) for the 1,000 parts, and with SkimViewer 61,545.

## Pick one

| | MCP server | Command line with a skill |
|---|---|---|
| **What it is** | Seven tools: `inspect`, `find`, `measure`, `section`, `check`, `render` and `diff` | The command `skimview`, and a text that teaches the assistant to use it |
| **Good for** | Most people | People who also use the command themselves, or in scripts |
| **May read** | Only the folder you work in, or those you allow | Whatever the assistant's terminal can read |
| **Works in** | Claude Code, Codex, Claude Desktop and others | Claude Code, Codex |

They give the same answers. You do not need both.

Long lists stay short: `fields` over MCP, or `--fields id,radius` on the command line, gives only these fields of each entry.

### MCP server

Claude Code. It may read the folder that Claude Code works in:

```
claude plugin marketplace add dukesmith0/skimviewer-ai
claude plugin install skimviewer-mcp@skimviewer
```

For another folder, add a server of your own beside the plugin's, and repeat `--allow` for more. The assistant then has both: the plugin's tools read the folder you work in, the new ones `C:\Models`.

```
claude mcp add --scope user skimviewer "--" skimview mcp --allow "C:\Models"
```

Codex. It may read the folder that Codex is started in:

```
codex mcp add skimviewer "--" skimview mcp
```

For another folder, add `--allow "C:\Models"` at the end, and repeat it for more. For very large files, also set a longer time limit: add the line `tool_timeout_sec = 600` under `[mcp_servers.skimviewer]` in `%USERPROFILE%\.codex\config.toml`, which the command has written. [`codex/config.toml`](codex/config.toml) shows the whole table. Do not add it a second time. There is no Codex plugin for this one, because Codex starts a plugin's server in the plugin's own folder, where your models are not.

Claude Desktop and most others take this. In Claude Desktop it belongs in `claude_desktop_config.json`, under Settings > Developer > Edit Config:

```json
{
  "mcpServers": {
    "skimviewer": {
      "command": "C:\\Users\\YOU\\AppData\\Local\\Programs\\SkimViewer\\skimview.exe",
      "args": ["mcp", "--allow", "C:\\Models"]
    }
  }
}
```

### Command line with a skill

Claude Code:

```
claude plugin marketplace add dukesmith0/skimviewer-ai
claude plugin install skimviewer-cli@skimviewer
```

Codex:

```
codex plugin marketplace add dukesmith0/skimviewer-ai
codex plugin add skimviewer-cli@skimviewer
```

Or copy the folder [`plugins/cli/skills/skimview`](plugins/cli/skills/skimview) to where your assistant keeps its skills.

## For assistants: how to set this up

1. Run `skimview --version`. If it is not found, try `skimview.exe` in `%LOCALAPPDATA%\Programs\SkimViewer`. If that is missing too, SkimViewer has to be installed first. Ask the person before you install anything
2. Ask which one they want: the MCP server (suggest this one) or the command line with a skill. Install only that one
3. Run the commands above for the program you are
4. Tell the person to start you again, because new tools, skills and commands are only found then
5. After that, try it on one of their files: ask for its size

## If it does not work

- `skimview --version` has to work in a new terminal. If not, switch on the command in SkimViewer under Preferences
- A terminal or an assistant that was open while SkimViewer was installed does not know the command yet. Start it again

**Not tested yet:** a signed-in session of Codex, and Claude Desktop. Codex 0.180 accepts both settings, and its server start is part of the test below.

## Tests

| Command | Does |
|---|---|
| `python tests/connect.py [SKIMVIEW.exe]` | Starts the server with the settings in this repository, as Claude Code and Codex do, and asks it something. Runs the commands of the skill and checks what its table says about them. Seconds |
| `python tests/questions.py SKIMVIEW.exe --nist FOLDER` | The 14 questions, 5 times in 3 ways, each in a fresh Claude Code in auto mode on this PC, with the web. Writes down right answers, seconds, steps, requests to the AI, failed calls and tokens. With two programs it compares them. Uses the Claude plan of whoever is signed in. Needs the repository `skimviewer` beside this one, and [NIST's files](https://www.nist.gov/ctl/smart-connected-systems-division/smart-connected-manufacturing-systems-group/mbe-pmi-0) |
| `python tests/questions.py marks` | Checks how that test marks answers. Asks no AI |

MIT license.
