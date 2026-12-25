# SkimViewer for AI assistants

Lets Claude, Codex and other assistants measure, check, compare and draw STEP and STL files on your computer.

- **Measured, not guessed:** every value comes from the geometry and says how exact it is. What a file does not state, such as a tolerance, is "not available"
- **Stays on your computer:** SkimViewer never opens a network connection. The assistant itself sends what it is told, such as sizes and pictures, to whoever runs it

You need Windows and [SkimViewer](https://github.com/dukesmith0/skimviewer), which does the work. This repository only connects it.

**The easy way:** give this sentence to Claude Code or Codex.

> Set up SkimViewer for me, following github.com/dukesmith0/skimviewer-ai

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
| `python tests/questions.py SKIMVIEW.exe --ottogeo FOLDER` | 20 questions with known answers to an AI for each tool, against another MCP server and a picture. 8 minutes, and uses the Claude plan of whoever is signed in. Needs the repository `skimviewer` beside this one |

MIT license.
