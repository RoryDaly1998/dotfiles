# dotfiles

## Setup

Clone this repo to `~/dotfiles`, then load the profile from your shell.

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

## Commands

| Command | What it does |
|---|---|
| `dot-commit "message"` | `git pull`, `git add .`, `git commit`, `git push` |
| `dot-venv` | Creates `.venv`, upgrades pip, installs `requirements.txt` if there is one, activates it |
| `dot-new-python <name>` | `uv init <name>` (creates the folder and a git repo), moves into it, copies in `templates/common` and `templates/python`, adds ruff, ty, pytest and pytest-mock as dev dependencies |
| `dot-new-shell <name>` | Creates the folder, runs `git init`, moves into it and copies in `templates/common` and `templates/shell` |
| `dot-publish-repo [-public]` | Creates a GitHub repo named after the current folder (private unless `-public`), adds it as `origin` and pushes |
| `dot-python-check` | Runs pytest, ty and ruff in the current project |
| `dot-setup-computer` | Installs the dev apps listed in `apps/brew.txt` (macOS), `apps/yay.txt` (Arch Linux) or `apps/winget.txt` (Windows) and the VS Code extensions listed in `vscode/extensions.txt`, copies `vscode/settings.json` into VS Code (replacing any settings already there, so run it once on a new computer), and makes `main` the default branch name for new git repos |
| `dot-upgrade-apps` | Upgrades everything winget/brew/yay installed, plus Claude Code, uv, Rust, uv's Python and VS Code extensions |
| `dot-view` | Opens `~/dotfiles` in VS Code |
| `dot-help` | Lists these commands with a short description |

Windows uses `profile.ps1`, macOS/Linux use `profile.sh`. Keep the two in sync.
