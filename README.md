# dotfiles

[![Tests](https://github.com/RoryDaly1998/dotfiles/actions/workflows/tests.yml/badge.svg)](https://github.com/RoryDaly1998/dotfiles/actions/workflows/tests.yml)

My setup for Windows, macOS and Arch Linux. It's a shell profile that adds a set of `dot-` commands for setting up a new computer, keeping apps up to date and starting new projects: `profile.ps1` for PowerShell on Windows, and `profile.sh` for bash and zsh on macOS and Linux. Both have the same commands, and both are tested on every push.

```
dot-commit "message"   Pull, stage all, commit and push
dot-venv               Create and activate .venv, install requirements.txt if present
dot-new-python <name>  New uv project with the Python template, ruff, ty, pytest, pytest-mock and pytest-cov
dot-new-shell <name>   New shell project with git and the shared template files
dot-publish-repo       Create a GitHub repo named after this folder and push to it (private, or -public with an MIT licence)
dot-python-check       Run pytest with coverage, ty and ruff in the current project
dot-setup-claude       Install Claude Code agents, skills, hooks, scripts and settings
dot-setup-computer     Install dev apps and set up Claude Code and VS Code
dot-setup-vscode       Install VS Code extensions and replace VS Code settings
dot-upgrade-apps       Upgrade all installed apps, tools and VS Code extensions
dot-view               Open this dotfiles repo in VS Code
dot-help               Show this list
```

## Setup

Fork this repo on GitHub, then clone your fork to `~/dotfiles` and load the profile from your shell. The commands below clone mine, so swap `RoryDaly1998` for your GitHub username.

**Windows (PowerShell):**
```powershell
winget install --id Git.Git --exact   # then open a new terminal
git clone https://github.com/RoryDaly1998/dotfiles.git $HOME\dotfiles
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
New-Item -ItemType Directory -Force (Split-Path $PROFILE)   # Add-Content fails if this folder is missing
Add-Content $PROFILE '. "$HOME\dotfiles\profile.ps1"'
```

`dot-setup-computer` installs PowerShell 7, loads this profile in it and makes it the default in Windows Terminal and the VS Code terminal. It also makes `Ctrl+Alt+T` open Windows Terminal from anywhere.

**macOS:**
```bash
xcode-select --install   # installs git; wait for it to finish
git clone https://github.com/RoryDaly1998/dotfiles.git ~/dotfiles
echo 'source ~/dotfiles/profile.sh' >> ~/.zshrc
```

**Linux (Arch / Omarchy, git is already installed):**
```bash
git clone https://github.com/RoryDaly1998/dotfiles.git ~/dotfiles
echo 'source ~/dotfiles/profile.sh' >> ~/.bashrc
```

Open a new terminal.

## Make it yours

This repo holds my own setup. In your fork, change these to suit you:

- **Apps:** `apps/brew.txt` (macOS), `apps/yay.txt` (Arch Linux) and `apps/winget.txt` (Windows) list the apps `dot-setup-computer` installs, one per line.
- **Other setup steps:** besides the app lists, `dot-setup-computer` sets up Postgres, Rust, Claude Code, uv, CodeGraph and Python everywhere, Docker on Arch Linux, and the C++ build tools, draw.io, the test tools and the `Ctrl+Alt+T` shortcut for Windows Terminal on Windows. `dot-upgrade-apps` upgrades Claude Code, uv, CodeGraph, Rust and Python everywhere, and global npm packages, Pester and PSScriptAnalyzer on Windows. To leave any of these out, delete their steps from both `profile.sh` and `profile.ps1`.
- **Claude Code files:** `claude/` holds my agents, skills, mods, hooks, scripts and settings, and the doc that `test-reviewer` uses to set up a test review history in a repo. `dot-setup-claude` installs them into `~/.claude`, so run it again after you change them. The mods are in `claude/skills` too, because Claude Code loads them from `~/.claude/skills`. Before you rename or remove any of these files, read [Renaming or removing Claude Code files](#renaming-or-removing-claude-code-files).
- **VS Code extensions:** `vscode/extensions.txt`, one per line.
- **VS Code settings:** `vscode/settings.json`. `dot-setup-vscode` replaces your VS Code settings with this file. `dot-setup-computer` runs it too, so run `dot-setup-computer` once, on a new computer.
- **Project templates:** `templates/common` holds the files copied into every new project, and `templates/python` holds the ones added to new Python projects. On macOS and Linux, change `python.defaultInterpreterPath` to `${workspaceFolder}/.venv/bin/python` in `templates/python/files/.vscode/settings.json` and in this repo's own `.vscode/settings.json`, because the path there only works on Windows.
- **Licence:** put your own name in `templates/public/LICENSE`, which `dot-publish-repo -public` adds to new public projects. The year fills itself in.

### Renaming or removing Claude Code files

`dot-setup-claude` only adds and replaces files, so delete the old file from `~/.claude` yourself. Some files need more than that:

- **`claude/hooks/block-env-files.py`:** work in this order, because Claude Code blocks every file read and shell command while its settings name a missing script.
  1. Change `claude/settings.json`, and `dot-setup-claude` in both profiles, to match. The settings aren't merged unless the script that `dot-setup-claude` looks for is in place. If you renamed it, run `dot-setup-claude` now to install the new one.
  2. Delete the old entry from `hooks` in `~/.claude/settings.json`.
  3. Delete the old script from `~/.claude/hooks`.
- **`claude/hooks/wait_for_reviewers.py`:** change the `hooks` section of the `test-reviewer` and `test-sub-reviewer` agents, because they can't finish while they name a missing script. Also change the list of files that `test-reviewer` checks for before it starts.
- **The tests of either hook:** if you remove a hook, delete its tests. If you rename one, rename its test files in `tests/unit/claude/hooks` and `tests/integration/claude/hooks`, and change the script's name everywhere in `tests/`, including `tests/conftest.py`, `tests/profile.Tests.ps1` and `tests/profile.bats`.
- **What the test review agents need:** `test-reviewer` and `test-sub-reviewer` don't work without `claude/scripts/run_breaks.py`, which has its tests in `tests/unit/claude/scripts` and `tests/integration/claude/scripts`. They also need two skills for each language they review: `<language>-test-reviewing` and `<language>-test-writing-and-refactoring`. The languages are Python, shell and JavaScript.
- **`claude/review_history`:** take it out of `dot-setup-claude` in both profiles, because the command stops when it can't copy a folder. Also remove the `test-reviewer` agent's steps that use it, because the agent stops when the doc is missing.
- **A mod, `claude/skills/agents` or `claude/skills/usage`:** delete its folder in `tests/unit/claude/skills` too. If you remove both, also delete the step `Run the mod tests` in `.github/workflows/tests.yml`.
- **Both hooks and `run_breaks.py`:** also delete `pyproject.toml`, `uv.lock`, `.vscode/settings.json` and the steps `Install uv` and `Run pytest` in `.github/workflows/tests.yml`, because pytest fails when it finds no tests. If you remove both mods as well, delete the whole `pytest-and-node` job.
- **CodeGraph:** if you don't use it, delete its steps from `dot-setup-claude` and `dot-setup-computer`, in both profiles.

## What's opinionated

Read these before you run the commands:

- **`dot-commit` doesn't ask first.** It stages every change in the folder (`git add .`), new files included, then commits and pushes straight away.
- **`dot-publish-repo` doesn't ask first.** In a repo with no commits yet, it stages every file in the folder (`git add .`) and commits it, then pushes it to GitHub straight away, publicly with `-public`.
- **`dot-setup-computer` runs installers from the internet.** Claude Code, uv and CodeGraph are installed with their official one-line scripts (`curl ... | sh` on macOS and Linux, `irm ... | iex` on Windows). So are Homebrew and Rust on macOS.
- **`dot-setup-computer` uses `sudo` on Arch Linux** to start Docker and Postgres, set up the Postgres database folder and add you to the `docker` group.
- **`dot-setup-claude` changes your Claude Code setup for every project, without asking.** It overwrites agents, skills, hooks, scripts and review history files in `~/.claude` that have the same name as mine, and adds my settings to `~/.claude/settings.json`. It keeps your other files and settings. `dot-setup-computer` runs it too. These settings then apply in every project:
  - A hook stops Claude Code reading `.env` files. If the hook can't run, for example because it crashes or Python is missing, Claude Code blocks every file read and shell command until you fix it. Claude Code older than 2.1.295 only does this when the hook crashes after it starts.
  - Claude Code can't run git commands that change a repo, such as `commit`, `push`, `checkout` and `reset`.
  - Claude Code runs pytest, ruff, ty and `git diff` without asking. pytest runs the project's own code, so be careful in a repo you don't trust.
  - Two mods add to the space above the prompt. `claude/skills/usage` shows your 5-hour and weekly usage limits, and `claude/skills/agents` lists the running agents and what each one is doing. Mods are still early access, so a Claude Code update can break them.
  - Claude Code uses [CodeGraph](https://github.com/colbymchenry/codegraph), a code search tool, without asking. Setting it up adds an MCP server, a hook that runs on every prompt and a section in `~/.claude/CLAUDE.md`. It only works in projects where you have run `codegraph init`. Its anonymous usage statistics are turned off each time `dot-setup-claude` runs.
- **`dot-setup-vscode` replaces your VS Code settings without asking.** It overwrites them with `vscode/settings.json`. `dot-setup-computer` runs it too.

## Commands

| Command | What it does |
|---|---|
| `dot-commit "message"` | `git pull`, `git add .`, `git commit`, `git push` |
| `dot-venv` | Creates `.venv`, upgrades pip, installs `requirements.txt` if there is one, activates it |
| `dot-new-python <name>` | `uv init <name>`, moves into the new folder, runs `git init`, copies in `templates/common` and `templates/python`, adds the pytest, coverage and ruff settings to `pyproject.toml`, adds ruff, ty, pytest, pytest-mock and pytest-cov as dev dependencies |
| `dot-new-shell <name>` | Creates the folder, moves into it, runs `git init` and copies in `templates/common` |
| `dot-publish-repo [-public]` | Runs `git init`, and if the repo has no commits yet, stages everything and commits it as `Initial commit.`. With `-public`, if the project has no `LICENSE`, it then copies in the MIT licence from `templates/public/LICENSE` with the current year filled in, and commits it. Finally it creates a GitHub repo named after the current folder (private unless `-public`), adds it as `origin` and pushes |
| `dot-python-check` | Runs pytest with coverage, ty and ruff in the current project |
| `dot-setup-claude` | Copies the agents, skills, hooks, scripts and review history doc in `claude/` into `~/.claude`, replacing files with the same name, merges `claude/settings.json` into `~/.claude/settings.json`, turns off CodeGraph's telemetry, and sets up CodeGraph in Claude Code with `codegraph install`. Your other files and settings are kept. If `~/.claude/settings.json` isn't valid JSON, it is left unchanged. The exception is PowerShell, which accepts some invalid JSON and writes it back as valid JSON: PowerShell 7 drops comments, for example. PowerShell 7 also converts dates with a UTC offset, such as `+05:00`, to UTC (checked on PowerShell 7.7.1). Safe to run again. Needs `jq` on macOS and Linux. The hook needs a `python` command, which `dot-setup-computer` installs. Without it, Claude Code blocks every file read and shell command |
| `dot-setup-computer` | Installs the dev apps listed in `apps/brew.txt` (macOS), `apps/yay.txt` (Arch Linux) or `apps/winget.txt` (Windows), runs `dot-setup-claude` and `dot-setup-vscode`, and makes `main` the default branch name for new git repos. Run it once, on a new computer, because `dot-setup-vscode` replaces any VS Code settings already there |
| `dot-setup-vscode` | Installs the VS Code extensions listed in `vscode/extensions.txt` and copies `vscode/settings.json` into VS Code, replacing any settings already there |
| `dot-upgrade-apps` | Upgrades everything winget/brew/yay installed, plus Claude Code, uv, CodeGraph, Rust, uv's Python and VS Code extensions. On Windows it also upgrades global npm packages and the PowerShell modules Pester and PSScriptAnalyzer |
| `dot-view` | Opens `~/dotfiles` in VS Code |
| `dot-help` | Lists these commands with a short description |

Windows uses `profile.ps1`, macOS/Linux use `profile.sh`. Keep the two in sync.
