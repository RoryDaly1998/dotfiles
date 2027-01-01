# Test cases

Every test case to write for the functions in `profile.ps1` and `profile.sh`, following the shell test-writing skill.

- `profile.ps1` is tested in `tests/profile.Tests.ps1` (Pester 6) against Windows.
- `profile.sh` is tested in `tests/profile.bats` (bats-core) against macOS and Linux (Arch), with the OS faked through `uname`, whatever machine the tests run on.
- Cases outside an `if` block apply to both profiles. Cases inside `if (...) { }` apply only to that operating system.
- Every external command is stubbed. Nothing installs, upgrades, pushes or changes system settings for real, except the Windows `dot-setup-computer` cases, which write the real user PATH and so run only on GitHub Actions' throwaway machines.
- Cases ending "in zsh" go in `tests/profile.bats` too: they start a real zsh with `run zsh -c 'source "$1"; <stubs>; <command>' _ "$profile"` and skip with a message when zsh isn't installed.

## Loading the profile

if (macOS, Linux) {

- `profile.sh` loads in zsh without errors

}

## dot-view

- opens the dotfiles repo in VS Code

if (macOS, Linux) {

- is an alias for `code ~/dotfiles`
- is an alias for `code ~/dotfiles` in zsh

}

## dot-commit

- runs `git pull` first
- runs `git add .` after the pull
- runs `git commit -m "<message>"` after staging
- runs `git push` after the commit
- passes a message containing spaces and quotes to `git commit` unchanged
- prints the four `->` step messages in order, with the message in the commit step
- prints `Git pull failed. Aborting.` when `git pull` fails
- does not stage, commit or push when `git pull` fails
- prints `Git commit failed or nothing to commit. Aborting.` when `git commit` fails
- does not push when `git commit` fails

if (Windows) {

- refuses to run without a message and runs no git command
- refuses to run with an empty message and runs no git command

}

if (macOS, Linux) {

- prints `Usage: dot-commit "message"` when no message is given
- returns 1 when no message is given
- runs no git command when no message is given
- treats an empty message like a missing one
- returns 1 when `git pull` fails
- returns 1 when `git commit` fails
- runs `git pull`, `git add .`, `git commit` and `git push` in order in zsh

}

## dot-help

- prints the expected list, the same text in both profiles
- lists every command defined in the profile
- lists only commands that are defined in the profile

if (macOS, Linux) {

- prints the expected list in zsh

}

## dot-new-python

- runs `uv init <name>`
- does not move, run `git init`, copy or install anything when `uv init` fails
- moves into the new `<name>` folder
- does not run `git init` or copy anything when it can't move into the new folder
- runs `git init` inside the new folder
- copies every file in `templates/common/files`, including hidden files such as `.gitignore` and `.gitattributes`
- copies nested folders from `templates/common/files`
- copies every file in `templates/python/files`, including hidden files and nested folders such as `.vscode/settings.json` and `tests/test_main.py`
- lets a python template file replace a common template file with the same name
- appends `templates/python/pyproject.append.toml` to the end of `pyproject.toml`
- keeps the existing content of `pyproject.toml` when appending
- runs `uv add --dev ruff ty pytest pytest-mock pytest-cov` inside the new folder
- finds the templates when run from any folder
- handles a name containing spaces
- prints the `->` step messages in order

if (Windows) {

- refuses to run without a name and runs no command
- reads the templates from the folder `profile.ps1` was loaded from
- copies files with the Hidden attribute from `templates/common/files` and `templates/python/files`
- stops with an error when it can't move into the new folder

}

if (macOS, Linux) {

- prints `Usage: dot-new-python <name>` when no name is given
- returns 1 when no name is given
- runs no command when no name is given
- returns 1 when `uv init` fails
- returns 1 when it can't move into the new folder
- reads the templates from `~/dotfiles`
- creates the project in zsh: runs `uv init`, `git init`, copies both templates and runs `uv add`

}

## dot-new-shell

- creates the `<name>` folder
- does not run `git init` or copy anything when the folder already exists
- moves into the new folder
- does not run `git init` or copy anything when it can't move into the new folder
- runs `git init` inside the new folder
- copies every file in `templates/common/files`, including hidden files
- copies nested folders from `templates/common/files`
- finds the templates when run from any folder
- handles a name containing spaces
- handles a name containing square brackets
- prints the `->` step messages in order

if (Windows) {

- refuses to run without a name and creates nothing
- stops with an error when the folder already exists
- reads the templates from the folder `profile.ps1` was loaded from
- copies files with the Hidden attribute from `templates/common/files`
- stops with an error when it can't move into the new folder

}

if (macOS, Linux) {

- prints `Usage: dot-new-shell <name>` when no name is given
- returns 1 when no name is given
- creates nothing when no name is given
- returns 1 when the folder already exists
- returns 1 when it can't move into the new folder
- reads the templates from `~/dotfiles`
- creates the project in zsh: creates the folder, runs `git init` and copies the common template

}

## dot-publish-repo

- names the repo after the current folder
- passes a folder name containing spaces as one argument
- keeps the letter case of the folder name
- creates a private repo by default: `gh repo create <name> --source=. --private --push`
- creates a private repo when given any other argument
- runs `git init` first, in the current folder
- checks for an existing commit with `git rev-parse --verify --quiet HEAD` after `git init`
- does not print the commit hash when the repo already has commits
- does not make an initial commit when the repo already has commits
- runs `git add .` then `git commit -m "Initial commit."` when the repo has no commits, passing the message as one argument
- prints `Git commit failed. Aborting.` when the initial commit fails
- does not add a licence or create the repo when the initial commit fails
- makes the initial commit before adding the licence when public, there is no `LICENSE` and the repo has no commits
- does not add a `LICENSE` when private
- replaces `[year]` with the current year and keeps the rest of the template unchanged
- leaves no `[year]` placeholder in the copied licence
- copies the repo's own MIT licence apart from the copyright line
- does not create a `LICENSE` when the licence template can't be read
- does not stage, commit or create the repo when the licence template can't be read
- runs `git add LICENSE` after the commit check when public and there is no `LICENSE`
- runs `git commit -m "Add MIT licence" -- LICENSE` after staging, passing the message as one argument
- prints `Git commit failed. Aborting.` when `git commit` fails
- does not create the repo when `git commit` fails
- creates a public repo with `-public` after committing the licence: `gh repo create <name> --source=. --public --push`
- leaves an existing `LICENSE` unchanged when public
- only runs `git init`, the commit check and `gh repo create` when public and a `LICENSE` already exists
- prints `-> Running git init...` and `-> Creating private GitHub repo '<name>' and pushing to it...` by default
- prints `-> Running git init...`, `-> Making the initial commit...` and `-> Creating private GitHub repo '<name>' and pushing to it...` in order when the repo has no commits
- prints `-> Running git init...`, `-> Adding the MIT licence...`, `-> Committing the licence...` and `-> Creating public GitHub repo '<name>' and pushing to it...` in order when public and there is no `LICENSE`
- prints `-> Running git init...` and `-> Creating public GitHub repo '<name>' and pushing to it...` when public and a `LICENSE` already exists

if (Windows) {

- copies the licence template from the folder `profile.ps1` was loaded from when public and there is no `LICENSE`
- stops with an error when the licence template can't be read
- creates a public repo with `-public` in any letter case, such as `-Public`

}

if (macOS, Linux) {

- copies the licence template from `~/dotfiles` when public and there is no `LICENSE`
- returns 1 when the licence template can't be read
- returns 1 when `git commit` fails
- returns 1 when the initial commit fails
- runs `git init`, checks for a commit and creates a private repo by default in zsh
- makes the initial commit when the repo has no commits in zsh
- commits the licence and creates a public repo with `-public` in zsh
- copies the licence template and fills in the current year with `-public` in zsh

}

## dot-python-check

- runs `uv run pytest --cov` first
- runs `uv run ty check` second
- runs `uv run ruff check` third
- runs `uv run ruff format --check` fourth
- still runs ty, ruff check and ruff format check when pytest fails
- still runs ruff check and ruff format check when ty fails
- still runs ruff format check when ruff check fails
- prints the four `->` step messages in order

if (macOS, Linux) {

- runs the four checks in order in zsh

}

## dot-setup-claude

The tests point `$HOME` at a test folder, so these cases are safe to run on any computer. In Pester, each test stops before running the command if `$HOME` still points at the real home folder.

The tests write their own short `claude/settings.json`, so editing the real one never breaks a test. On macOS and Linux the merge runs the real `jq`, because the merge is the logic being tested.

- creates `~/.claude/agents`, `~/.claude/skills`, `~/.claude/hooks`, `~/.claude/scripts` and `~/.claude/review_history` when they don't exist
- copies every file in `claude/agents`, `claude/skills`, `claude/hooks`, `claude/scripts` and `claude/review_history`, including nested folders
- overwrites an agent, skill, hook, script or review history file that already exists
- keeps files that aren't in the repo: an agent, a skill in `skills/synced`, a file inside a skill with the same name, a hook, a script, a file in `review_history` and `~/.claude/CLAUDE.md`
- leaves the same files in the same folders when run again
- prints `Copying Claude Code <folder> failed. Aborting.` when `claude/agents`, `claude/skills`, `claude/hooks`, `claude/scripts` or `claude/review_history` can't be copied
- leaves `settings.json` unchanged when `claude/agents`, `claude/skills`, `claude/hooks`, `claude/scripts` or `claude/review_history` can't be copied
- prints that the hook script is missing when it is not in place
- leaves `settings.json` unchanged, and doesn't create it, when the hook script is missing
- creates `settings.json` with the repo's settings when it doesn't exist
- fills in the repo's settings when `settings.json` is an empty object
- prints the merge failed message when `settings.json` holds broken JSON, nothing, two JSON objects, a list, a string, `null`, an `env`, `hooks` or `permissions` setting that isn't an object, or a permission list that isn't a list
- leaves `settings.json` unchanged when it holds any of those
- prints the merge failed message and leaves `settings.json` unchanged when the repo's settings aren't valid JSON
- replaces the value of an `env` key the repo sets and keeps the other `env` keys
- keeps hooks for other events
- keeps other entries for the same event
- replaces an entry that runs the same command, so a changed `matcher` takes effect
- keeps a hook whose command differs from the repo's only in letter case
- keeps another command that shares an entry with the replaced command
- keeps the same command registered for another event
- merges every event, entry and command in the repo's hooks
- keeps a hook that has no command, such as a prompt hook, when the repo adds one too
- adds the repo's permission rules after the existing ones
- does not repeat a permission rule that is already there
- adds a permission rule that differs from an existing one only in letter case
- fills in a permission list that is empty or null
- keeps the existing settings when the repo's settings are an empty object
- keeps every other setting, including deeply nested ones, empty lists and single-item lists
- leaves `settings.json` the same when run again
- keeps characters outside ASCII in `settings.json`
- does not set up CodeGraph when merging fails
- prints that CodeGraph is not installed when it is missing, and still merges the settings
- turns off CodeGraph telemetry with `codegraph telemetry off` before setting it up
- still sets up CodeGraph when turning off its telemetry fails
- sets up CodeGraph in Claude Code with `codegraph install --target claude --location global --yes`, after merging the settings
- prints the `->` step messages in order

if (Windows) {

- reads the files from the folder `profile.ps1` was loaded from
- copies files with the Hidden attribute from `claude/agents`, `claude/skills`, `claude/hooks`, `claude/scripts` and `claude/review_history`
- keeps settings nested 90 levels deep, close to PowerShell's limit of 100
- writes `settings.json` without a byte order mark
- does not run `codegraph` when it is missing

}

if (macOS, Linux) {

- reads the files from `~/dotfiles`
- returns 1 when a folder can't be copied
- returns 1 when the hook script is missing
- prints that `jq` is not installed when it is missing
- returns 1 when `jq` is missing
- leaves `settings.json` unchanged, and doesn't create it, when `jq` is missing
- still copies the hook script when `jq` is missing
- runs CodeGraph as `~/.local/bin/codegraph`, so it works before that folder is on PATH
- returns 1 when CodeGraph is missing
- returns 1 when `settings.json` holds broken JSON, nothing, two JSON objects, a list, a string, `null`, an `env`, `hooks` or `permissions` setting that isn't an object, or a permission list that isn't a list
- returns 1 when the repo's settings aren't valid JSON
- copies every file in `claude/agents`, `claude/skills`, `claude/hooks`, `claude/scripts` and `claude/review_history` in zsh
- merges `settings.json` in zsh
- leaves `settings.json` unchanged when it isn't valid JSON in zsh
- prints the `->` step messages in order in zsh

}

## dot-setup-computer

On Windows these cases run only on GitHub Actions, because the PATH step writes the real user PATH.

`dot-setup-claude` and `dot-setup-vscode` are stubbed. The tests write their own short `apps/*.txt`, so editing the real lists never breaks a test.

Each list is read one name per line: blank and whitespace-only lines are skipped, spaces and tabs around a name are trimmed, and Windows (CRLF) line endings are ignored. A missing list file shows the shell's normal file not found error, is skipped, and the rest of setup carries on.

- runs `dot-setup-claude` just before `dot-setup-vscode`
- carries on with the rest of setup when `dot-setup-claude` fails
- runs `dot-setup-vscode` just before the git default branch step
- makes `main` the default branch name for new git repos with `git config --global init.defaultBranch main`
- runs every step in order
- prints the `->` step messages in order

if (Windows) {

- installs every app in `apps/winget.txt` (next to `profile.ps1`) with `winget install --id <id> --exact --accept-package-agreements --accept-source-agreements`, in order
- installs the only app when `apps/winget.txt` has one line
- runs no `winget install` for apps when `apps/winget.txt` is empty
- installs the last app when `apps/winget.txt` doesn't end with a newline
- installs the clean app names when `apps/winget.txt` has Windows line endings
- installs the clean last app when `apps/winget.txt` has Windows line endings and doesn't end with a newline
- trims spaces and tabs before and after each app in `apps/winget.txt`
- installs just the two apps when a blank line separates them in `apps/winget.txt`
- installs just the two apps when a line of only spaces and tabs separates them in `apps/winget.txt`
- prints no `-> Installing` message for blank and whitespace-only lines in `apps/winget.txt`
- prints the trimmed app name in the `-> Installing` message
- shows the shell's normal file not found error when `apps/winget.txt` is missing
- carries on with the rest of setup when `apps/winget.txt` is missing
- keeps installing the remaining apps when one fails
- installs the MSVC C++ build tools with the VCTools workload
- runs the Claude Code installer from `https://claude.ai/install.ps1`
- runs the uv installer from `https://astral.sh/uv/install.ps1`
- runs the CodeGraph installer from `https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.ps1`
- adds the draw.io folder to the user PATH when it isn't there
- does not add the draw.io folder again when it is already on the user PATH
- adds the PostgreSQL 18 `bin` folder to the user PATH when it isn't there
- does not add the PostgreSQL 18 `bin` folder again when it is already on the user PATH
- keeps the existing user PATH entries when adding a folder
- reloads `$env:Path` from the machine and user PATH
- reloads PATH before running `rustup`, `uv` and `npm`
- runs `rustup default stable`
- runs `uv python install --default`
- runs `npm install -g bats`
- installs the NuGet package provider in PowerShell 5.1
- installs the NuGet provider before installing any module
- installs Pester in PowerShell 5.1 and PowerShell 7
- installs PSScriptAnalyzer in PowerShell 5.1 and PowerShell 7
- writes the dotfiles line to PowerShell 7's current user, all hosts profile, `Documents\PowerShell\profile.ps1`
- creates the PowerShell 7 profile with the dotfiles line when it doesn't exist
- creates the PowerShell 7 profile folder when it doesn't exist
- adds the dotfiles line to an existing PowerShell 7 profile that doesn't have it
- keeps the existing content of the PowerShell 7 profile when adding the line
- does not add the dotfiles line twice
- sets Windows Terminal's `defaultProfile` to PowerShell 7 when its settings file exists
- leaves the rest of the Windows Terminal settings unchanged
- prints the yellow "Windows Terminal settings not found" message when its settings file doesn't exist
- does not create a Windows Terminal settings file when it doesn't exist
- creates the `Windows Terminal.lnk` shortcut in the Start menu's `Programs` folder
- makes the shortcut open Windows Terminal, `%LOCALAPPDATA%\Microsoft\WindowsApps\wt.exe`
- gives the shortcut the key `Ctrl+Alt+T`

}

if (macOS) {

The Homebrew installer runs through `/bin/bash -c` and `/opt/homebrew/bin/brew`, which no stub can replace. Check the Homebrew cases through the `curl` stub instead: with `curl` stubbed, `/bin/bash -c` gets an empty script and does nothing. Set `HOME` to the test folder so `~/.zprofile` is a test file. For the "isn't found" cases, keep the `brew` stub and make only `command -v brew` report it missing. Don't hide `brew` by changing `PATH`: on a Mac with Homebrew, `/opt/homebrew/bin/brew shellenv` puts the real `brew` back on `PATH`, and without the stub every `brew install` would run for real.

- installs Homebrew when `brew` isn't found: `curl` is asked for the Homebrew install script
- prints `-> Installing Homebrew...` first when `brew` isn't found
- adds the Homebrew `shellenv` line to `~/.zprofile` when installing Homebrew
- does not install Homebrew when `brew` is found
- does not change `~/.zprofile` when `brew` is found
- installs every app in `~/dotfiles/apps/brew.txt` with `brew install <app>`, in order
- installs the only app when `apps/brew.txt` has one line
- runs no `brew install` when `apps/brew.txt` is empty
- installs the last app when `apps/brew.txt` doesn't end with a newline
- installs the clean app names when `apps/brew.txt` has Windows line endings
- installs the clean last app when `apps/brew.txt` has Windows line endings and doesn't end with a newline
- trims spaces and tabs before and after each app in `apps/brew.txt`
- installs just the two apps when a blank line separates them in `apps/brew.txt`
- installs just the two apps when a line of only spaces and tabs separates them in `apps/brew.txt`
- prints no `-> Installing` message for blank and whitespace-only lines in `apps/brew.txt`
- prints the trimmed app name in the `-> Installing` message
- shows the shell's normal file not found error when `apps/brew.txt` is missing
- carries on with the rest of setup when `apps/brew.txt` is missing
- installs every app when `brew` reads from stdin
- keeps installing the remaining apps when one fails
- runs `brew link --force postgresql@18`
- runs `brew services start postgresql@18`
- installs Rust with the rustup installer and `-y`
- does not run `yay`, `sudo` or `systemctl`
- installs every app in `apps/brew.txt` in zsh
- installs the clean apps from `apps/brew.txt` with blank lines, spaces, tabs and Windows line endings in zsh
- carries on with the rest of setup when `apps/brew.txt` is missing in zsh

}

if (Linux) {

- installs every package in `~/dotfiles/apps/yay.txt` with `yay -S --needed --noconfirm <package>`, in order
- installs the only package when `apps/yay.txt` has one line
- runs no `yay` when `apps/yay.txt` is empty
- installs the last package when `apps/yay.txt` doesn't end with a newline
- installs the clean package names when `apps/yay.txt` has Windows line endings
- installs the clean last package when `apps/yay.txt` has Windows line endings and doesn't end with a newline
- trims spaces and tabs before and after each package in `apps/yay.txt`
- installs just the two packages when a blank line separates them in `apps/yay.txt`
- installs just the two packages when a line of only spaces and tabs separates them in `apps/yay.txt`
- prints no `-> Installing` message for blank and whitespace-only lines in `apps/yay.txt`
- prints the trimmed package name in the `-> Installing` message
- shows the shell's normal file not found error when `apps/yay.txt` is missing
- carries on with the rest of setup when `apps/yay.txt` is missing
- installs every package when `yay` reads from stdin
- keeps installing the remaining packages when one fails
- enables and starts Docker with `systemctl enable --now docker`
- adds the current user to the `docker` group
- initialises the Postgres data folder when `/var/lib/postgres/data/base` doesn't exist
- does not initialise the Postgres data folder when it already exists
- enables and starts Postgres with `systemctl enable --now postgresql`
- runs `rustup default stable`
- does not run `brew`
- installs every package in `apps/yay.txt` in zsh
- installs the clean packages from `apps/yay.txt` with blank lines, spaces, tabs and Windows line endings in zsh
- carries on with the rest of setup when `apps/yay.txt` is missing in zsh

}

if (macOS, Linux) {

- runs the Claude Code installer from `https://claude.ai/install.sh`
- runs the uv installer from `https://astral.sh/uv/install.sh`
- runs the CodeGraph installer from `https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.sh`
- runs `uv python install --default` with `~/.local/bin/uv`, so it works before uv is on PATH

}

## dot-setup-vscode

On Windows the tests point `%APPDATA%` at a test folder, so these cases are safe to run on any computer.

The tests write their own short `vscode/extensions.txt`, so editing the real list never breaks a test. The list is read the same way as the app lists in `dot-setup-computer`.

- installs every VS Code extension in `vscode/extensions.txt` with `code --install-extension <id>`, in order
- installs the only VS Code extension when `vscode/extensions.txt` has one line
- runs no `code --install-extension` when `vscode/extensions.txt` is empty
- installs the last VS Code extension when `vscode/extensions.txt` doesn't end with a newline
- installs the clean VS Code extension names when `vscode/extensions.txt` has Windows line endings
- installs the clean last VS Code extension when `vscode/extensions.txt` has Windows line endings and doesn't end with a newline
- trims spaces and tabs before and after each VS Code extension in `vscode/extensions.txt`
- installs just the two VS Code extensions when a blank line separates them in `vscode/extensions.txt`
- installs just the two VS Code extensions when a line of only spaces and tabs separates them in `vscode/extensions.txt`
- prints no `-> Installing` message for blank and whitespace-only lines in `vscode/extensions.txt`
- prints the trimmed VS Code extension name in the `-> Installing` message
- shows the shell's normal file not found error when `vscode/extensions.txt` is missing
- still copies the VS Code settings when `vscode/extensions.txt` is missing
- keeps installing the remaining extensions when one fails
- copies `vscode/settings.json` into the VS Code user settings folder
- creates the VS Code user settings folder when it doesn't exist
- replaces an existing VS Code `settings.json`
- prints the `->` step messages in order

if (Windows) {

- copies the VS Code settings to `%APPDATA%\Code\User\settings.json`

}

if (macOS) {

- copies the VS Code settings to `~/Library/Application Support/Code/User/settings.json`

}

if (Linux) {

- copies the VS Code settings to `~/.config/Code/User/settings.json`

}

if (macOS, Linux) {

- installs every VS Code extension when `code` reads from stdin
- installs every VS Code extension in `vscode/extensions.txt` in zsh
- installs the clean VS Code extensions from `vscode/extensions.txt` with blank lines, spaces, tabs and Windows line endings in zsh
- still copies the VS Code settings when `vscode/extensions.txt` is missing in zsh

}

## dot-upgrade-apps

- runs `claude update`
- runs `uv self update`
- runs `codegraph upgrade`
- runs `rustup update`
- runs `uv python upgrade`
- runs `code --update-extensions`
- runs the steps in the order above, after the package manager upgrade
- keeps going when a step fails
- prints the `->` step messages in order

if (Windows) {

- runs `winget upgrade --all --accept-package-agreements --accept-source-agreements` first
- runs `npm update -g`
- updates Pester and PSScriptAnalyzer in PowerShell 5.1
- updates Pester and PSScriptAnalyzer in PowerShell 7

}

if (macOS) {

- runs `brew update` first
- runs `brew upgrade` after `brew update`
- does not run `yay`

}

if (Linux) {

- runs `yay -Syu` first
- does not run `brew`

}

if (macOS, Linux) {

- runs every upgrade step in order in zsh

}

## dot-venv

- creates `.venv` in the current folder
- prints `Failed to create virtual environment.` when creating it fails
- does not upgrade pip, install packages or activate when creating it fails
- upgrades pip quietly with the `.venv` Python
- installs `requirements.txt` with the `.venv` Python when it exists
- prints `No requirements.txt found. Skipping package installation.` when it doesn't exist
- does not install packages when `requirements.txt` doesn't exist
- activates `.venv` in the calling shell, so it stays active after the function returns
- prints the `->` step messages in order

if (Windows) {

- creates `.venv` with `python -m venv .venv`
- uses `.venv\Scripts\python.exe`
- activates with `.venv\Scripts\Activate.ps1`

}

if (macOS, Linux) {

- creates `.venv` with `python3 -m venv .venv`
- uses `.venv/bin/python`
- activates with `.venv/bin/activate`
- returns 1 when creating `.venv` fails
- creates, sets up and activates `.venv` in zsh
- keeps `.venv` active after the function returns in zsh

}

