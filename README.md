# SkimViewer for AI assistants

Lets Claude, Codex and other assistants measure, check, compare and draw STEP and STL files on your computer.

- **Measured, not guessed:** every value comes from the geometry and says how exact it is. What a file does not state, such as a tolerance, is "not available"
- **Stays on your computer:** The MCP server and the `skimview` command never open a network connection. The assistant itself sends what it is told, such as sizes and pictures, to whoever runs it

You need Windows and [SkimViewer](https://github.com/dukesmith0/skimviewer), which does the work. This repository only connects it.

**The easy way:** give this sentence to Claude Code or Codex.

> Set up SkimViewer for me, following github.com/dukesmith0/skimviewer-ai

## What an AI gains from it

Ten questions about CAD files, five times each, to the same AI: alone with its normal tools, with one picture of the model, and with SkimViewer.

**The AI is Claude Haiku 5.5** at medium effort, in Claude Code 2.1.358. No other model was tested, and with another one all three may come out differently.

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/right-dark.svg"><img alt="Right answers and median seconds: 48 of 50 in 5.8 s with SkimViewer, 36 in 24 s alone, 8 in 4.5 s with a picture" src="assets/right-light.svg"></picture>

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/tokens-dark.svg"><img alt="Right answers and median tokens for one answer: 48 of 50 with 34,091 tokens with SkimViewer, 36 with 108,333 alone, 8 with 7,380 with a picture" src="assets/tokens-light.svg"></picture>

[All ten questions with the right answers](https://github.com/dukesmith0/skimviewer/blob/main/docs/BENCHMARK-QUESTIONS.md)

- **Both misses are the same question:** a tolerance that is written in the file. SkimViewer cannot read those yet. The AI then searches the text of the file itself, and found it three times of five
- **No wrong value was given as a fact.** The two misses were "not available". The AI alone gave a wrong value twice
- **The picture is quick, but not an answer.** Mostly it cannot tell, and says so
- **The larger the file, the more it helps.** For the largest of 1,000 parts, the AI alone needed about two and a half minutes and was right three times of five. With SkimViewer it took 11 s, and was right every time

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/learn-dark.svg"><img alt="Tokens to read: 463 to 480 for SkimViewer's summary, 47,665 to 8,640,219 for the whole file" src="assets/learn-light.svg"></picture>

This one is a count of text, not a test of what the AI knows: all of the file, against the summary that `inspect` gives of it. The summary has the sizes, the number of parts, the faces by type, the largest parts, radii, area and volume. For anything else the AI asks again. And no AI reads all of a large file, it searches: for the question about 1,000 parts, the AI alone read 358,365 tokens (median) and with SkimViewer 61,545.

**Limits of this test:** we wrote the questions, before the first run, and it is one AI on one PC on 2026-12-25. Every answer is in [`assets/answers.json`](assets/answers.json), and [Tests](#tests) says how to repeat it.

## Pick one

| | MCP server | Command line with a skill |
|---|---|---|
| **What it is** | Seven tools: `inspect`, `find`, `measure`, `section`, `check`, `render` and `diff` | The command `skimview`, and a text that teaches the assistant to use it |
| **Good for** | Most people | People who also use the command themselves, or in scripts |
| **May read** | Only the folder you work in, or those you allow | Whatever the assistant's terminal can read |
| **Works in** | Claude Code, Codex, Claude Desktop and others | Claude Code, Codex |

They give the same answers. You do not need both.

### MCP server

Claude Code. It may read the folder that Claude Code works in:

```
claude plugin marketplace add dukesmith0/skimviewer-ai
claude plugin install skimviewer-mcp@skimviewer
```

Codex. It may read the folder that Codex is started in:

```
codex mcp add skimviewer -- skimview mcp
```

For another folder, add `--allow "C:\Models"` at the end, and repeat it for more. For very large files, also set the longer time limit in [`codex/config.toml`](codex/config.toml). There is no Codex plugin for this one, because Codex starts a plugin's server in the plugin's own folder, where your models are not.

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
| `python tests/connect.py [SKIMVIEW.exe]` | Starts the server with the settings in this repository, as Claude Code and Codex do, and asks it something. Also checks that every command in the skill exists. Seconds |
| `python tests/questions.py SKIMVIEW.exe --nist FOLDER` | Asks an AI 10 questions about CAD files, 5 times in 3 ways: alone, with a picture and with SkimViewer. Writes down right answers, seconds, steps and tokens. With two programs it compares them. Uses the Claude plan of whoever is signed in. Needs the repository `skimviewer` beside this one, and [NIST's files](https://go.usa.gov/mGVm) |

MIT license.
