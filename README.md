# dotfiles

My shell aliases, machine setup scripts and project templates, so any new computer feels the same in a few minutes.

## New machine

**Windows (PowerShell):**
```powershell
irm https://raw.githubusercontent.com/<your-username>/dotfiles/main/install.ps1 | iex
# open a new terminal
setup-machine
```

**macOS / Linux:**
```bash
curl -fsSL https://raw.githubusercontent.com/<your-username>/dotfiles/main/install.sh | bash
# open a new terminal
setup-machine
```

The installer clones this repo to `~/dotfiles` and adds one line to your shell profile that loads the shared aliases. Your real profile stays tiny; everything lives here.

## Commands

| Command | What it does |
|---|---|
| `uvnew <name>` | `uv init` + copies `templates/python` in + adds pytest/ruff as dev deps |
| `setup-machine` | Installs git, gh, uv (+ Python), Rust, Docker, VS Code |
| `update-dotfiles` | `git pull` this repo and reload aliases |

`uvnew` options:
- PowerShell: `uvnew my-lib -Kind lib`, `uvnew my-app -Python 3.12`
- bash/zsh: `uvnew my-lib lib`, `uvnew my-app app 3.12`

## Layout

```
powershell/profile.ps1           Windows aliases + functions
shell/aliases.sh                 macOS/Linux aliases + functions (bash & zsh)
setup/windows.ps1                winget package list
setup/setup.sh, setup/Brewfile   macOS (Homebrew) / Linux (apt) package list
templates/python/files/          copied verbatim into every new project
templates/python/pyproject.append.toml   tool config appended to uv's pyproject.toml
templates/python/dev-dependencies.txt    dev deps added with `uv add --dev`
```

## Changing things

- **New alias:** add it to `powershell/profile.ps1` and/or `shell/aliases.sh`, commit, push. On other machines run `update-dotfiles`.
- **New tool for every machine:** add the winget ID to `setup/windows.ps1`, the formula/cask to `setup/Brewfile`, and the apt/curl line to `setup/setup.sh`.
- **Change the Python template:** edit files under `templates/python/`. Only affects projects created afterwards.
