# skimviewer-ai

Connects AI assistants to SkimViewer: an MCP plugin and a CLI skill, for Claude Code and Codex. Only text and tests.
The MCP server itself is `skimview mcp` in the repository `skimviewer`, in `crates/cli`. Its tools, texts and folder
guard are changed there, and never copied here. How both repositories fit together is in section 1 of its
`docs/superpowers/specs/DESIGN.md`.

- Nothing here may open a network connection or write into another program's settings
- `.claude-plugin/marketplace.json` is read by Claude Code and by Codex. Both plugins stay independent of each other
- After any change: `python tests/connect.py PATH/TO/skimview.exe` and `claude plugin validate .`. GitHub runs the first one with the newest release, for every pull request, for `main` and every Monday
- Short feature branches into `main` through a pull request, as in `skimviewer`
- After a change to what a tool answers: `python tests/questions.py NEW.exe OLD.exe --nist FOLDER --ways skimviewer`, in the background. It uses the plan of whoever is signed in, so ask first. A change counts as better only if the difference is larger than between runs of the same program, and no answer got worse
- Never use `tests/models` to develop SkimViewer. They would then only show what it was tuned for
- Say only what was tested, and with which program
- A change that needs a newer SkimViewer says so in the README, and gets a new version in both `plugin.json`
