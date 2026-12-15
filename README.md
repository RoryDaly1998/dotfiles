# dotfiles

[![Tests](https://github.com/RoryDaly1998/dotfiles/actions/workflows/tests.yml/badge.svg)](https://github.com/RoryDaly1998/dotfiles/actions/workflows/tests.yml)

My setup for Windows, macOS and Arch Linux. It's a shell profile that adds a set of `dot-` commands for setting up a new computer, keeping apps up to date and starting new projects: `profile.ps1` for PowerShell on Windows, and `profile.sh` for bash and zsh on macOS and Linux. Both have the same commands, and both are tested on every push.

```
dot-commit "message"   Pull, stage all, commit and push
dot-venv               Create and activate .venv, install requirements.txt if present
dot-new-python <name>  New uv project with the Python template, ruff, ty, pytest and pytest-mock
dot-new-shell <name>   New shell project with git and the shell template
dot-publish-repo       Create a GitHub repo named after this folder and push to it (private, or -public with an MIT licence)
dot-python-check       Run pytest, ty and ruff in the current project
dot-setup-computer     Install dev apps, VS Code extensions and VS Code settings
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
Add-Content $PROFILE '. "$HOME\dotfiles\profile.ps1"'
```

`dot-setup-computer` installs PowerShell 7, loads this profile in it and makes it the default in Windows Terminal and the VS Code terminal.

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
- **Other setup steps:** besides the app lists, `dot-setup-computer` sets up Postgres, Rust, Claude Code, uv and Python everywhere, Docker on Arch Linux, and the C++ build tools, draw.io and the test tools on Windows. `dot-upgrade-apps` upgrades Claude Code, uv, Rust and Python. To leave any of these out, delete their steps from both `profile.sh` and `profile.ps1`.
- **VS Code extensions:** `vscode/extensions.txt`, one per line.
- **VS Code settings:** `vscode/settings.json`. `dot-setup-vscode` replaces your VS Code settings with this file. `dot-setup-computer` runs it too, so run `dot-setup-computer` once, on a new computer.
- **Project templates:** `templates/common`, `templates/python` and `templates/shell` hold the files copied into new projects, including my Claude Code agents and skills.
- **Licence:** put your own name in `templates/public/LICENSE`, which `dot-publish-repo -public` adds to new public projects. The year fills itself in.

## What's opinionated

Read these before you run the commands:

- **`dot-commit` doesn't ask first.** It stages every change in the folder (`git add .`), new files included, then commits and pushes straight away.
- **`dot-publish-repo` doesn't ask first.** In a repo with no commits yet, it stages every file in the folder (`git add .`) and commits it, then pushes it to GitHub straight away, publicly with `-public`.
- **`dot-setup-computer` runs installers from the internet.** Homebrew, Rust, Claude Code and uv are installed with their official one-line scripts (`curl ... | sh` on macOS and Linux, `irm ... | iex` on Windows).
- **`dot-setup-computer` uses `sudo` on Arch Linux** to start Docker and Postgres, set up the Postgres database folder and add you to the `docker` group.
- **`dot-setup-vscode` replaces your VS Code settings without asking.** It overwrites them with `vscode/settings.json`. `dot-setup-computer` runs it too.

## Commands

| Command | What it does |
|---|---|
| `dot-commit "message"` | `git pull`, `git add .`, `git commit`, `git push` |
| `dot-venv` | Creates `.venv`, upgrades pip, installs `requirements.txt` if there is one, activates it |
| `dot-new-python <name>` | `uv init <name>`, moves into the new folder, runs `git init`, copies in `templates/common` and `templates/python`, adds ruff, ty, pytest and pytest-mock as dev dependencies |
| `dot-new-shell <name>` | Creates the folder, runs `git init`, moves into it and copies in `templates/common` and `templates/shell` |
| `dot-publish-repo [-public]` | Runs `git init`, and if the repo has no commits yet, stages everything and commits it as `Initial commit.`. With `-public`, if the project has no `LICENSE`, it then copies in the MIT licence from `templates/public/LICENSE` with the current year filled in, and commits it. Finally it creates a GitHub repo named after the current folder (private unless `-public`), adds it as `origin` and pushes |
| `dot-python-check` | Runs pytest, ty and ruff in the current project |
| `dot-setup-computer` | Installs the dev apps listed in `apps/brew.txt` (macOS), `apps/yay.txt` (Arch Linux) or `apps/winget.txt` (Windows), runs `dot-setup-vscode`, and makes `main` the default branch name for new git repos. Run it once, on a new computer, because `dot-setup-vscode` replaces any VS Code settings already there |
| `dot-setup-vscode` | Installs the VS Code extensions listed in `vscode/extensions.txt` and copies `vscode/settings.json` into VS Code, replacing any settings already there |
| `dot-upgrade-apps` | Upgrades everything winget/brew/yay installed, plus Claude Code, uv, Rust, uv's Python and VS Code extensions |
| `dot-view` | Opens `~/dotfiles` in VS Code |
| `dot-help` | Lists these commands with a short description |

Windows uses `profile.ps1`, macOS/Linux use `profile.sh`. Keep the two in sync.
