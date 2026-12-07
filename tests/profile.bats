#!/usr/bin/env bats

mac_apps=(
  git gh claude postman visual-studio-code docker-desktop drawio cloc postgresql@18
  node go slack microsoft-teams protonvpn zoom unity-hub spotify hashicorp/tap/terraform google-chrome
  shellcheck bats-core camunda-modeler
)
arch_apps=(
  github-cli postman-bin visual-studio-code-bin docker docker-compose drawio-desktop
  cloc postgresql rustup base-devel nodejs npm go slack-desktop teams-for-linux-bin
  proton-vpn-gtk-app zoom unityhub spotify-launcher terraform google-chrome
  shellcheck bats camunda-modeler-bin
)
extensions=(
  anthropic.claude-code coderabbit.coderabbit-vscode fastapilabs.fastapi-vscode
  hediet.vscode-drawio ms-python.python ms-toolsai.jupyter charliermarsh.ruff astral-sh.ty
  rust-lang.rust-analyzer golang.go ms-azuretools.vscode-containers github.vscode-pull-request-github
  pustelto.bracketeer ms-vscode.powershell mads-hartmann.bash-ide-vscode mechatroner.rainbow-csv
  github.vscode-github-actions
)
lsfunc_list='commit "message"   Pull, stage all, commit and push
venv               Create and activate .venv, install requirements.txt if present
new-python <name>  New uv project with the Python template, ruff, ty, pytest and pytest-mock
new-shell <name>   New shell project with git and the shell template
publish-repo       Create a GitHub repo named after this folder and push to it (private, or -public)
python-check       Run pytest, ty and ruff in the current project
setup-computer     Install dev apps, VS Code extensions and VS Code settings
upgrade-apps       Upgrade all installed apps, tools and VS Code extensions
view-dotfiles      Open this dotfiles repo in VS Code
lsfunc             Show this list'

make_fake_venv() {
  mkdir -p .venv/bin
  printf '#!/bin/sh\necho "$0 $*" >> "%s"\n' "$calls" > .venv/bin/python
  chmod +x .venv/bin/python
  printf 'echo "sourced .venv/bin/activate" >> "%s"\nVIRTUAL_ENV="%s"\n' "$calls" "$PWD/.venv" > .venv/bin/activate
}

setup() {
  profile="$BATS_TEST_DIRNAME/../profile.sh"
  calls="$BATS_TEST_TMPDIR/calls"
  work="$BATS_TEST_TMPDIR/work"
  export HOME="$BATS_TEST_TMPDIR/home"
  mkdir -p "$HOME/dotfiles" "$HOME/.local/bin" "$work"
  cp -R "$BATS_TEST_DIRNAME/../templates" "$BATS_TEST_DIRNAME/../vscode" "$HOME/dotfiles"
  printf '#!/bin/sh\necho "$0 $*" >> "%s"\n' "$calls" > "$HOME/.local/bin/uv"
  chmod +x "$HOME/.local/bin/uv"
  cd "$work" || return 1
  unset VIRTUAL_ENV

  source "$profile"

  git() { echo "git $*" >> "$calls"; }
  gh() { echo "gh $*" >> "$calls"; }
  uv() {
    echo "uv $*" >> "$calls"
    if [ "$1" = init ]; then
      mkdir "$2" && printf '[project]\nname = "demo"\n' > "$2/pyproject.toml"
    fi
  }
  code() { echo "code $*" >> "$calls"; }
  curl() { echo "curl $*" >> "$calls"; }
  bash() { cat > /dev/null; echo bash "$@" >> "$calls"; }
  sh() { cat > /dev/null; echo sh "$@" >> "$calls"; }
  brew() { echo "brew $*" >> "$calls"; }
  yay() { echo "yay $*" >> "$calls"; }
  sudo() { echo "sudo $*" >> "$calls"; }
  systemctl() { echo "systemctl $*" >> "$calls"; }
  rustup() { echo "rustup $*" >> "$calls"; }
  claude() { echo "claude $*" >> "$calls"; }
  python3() { echo "python3 $*" >> "$calls"; make_fake_venv; }
}

@test "profile.sh: loads in zsh without errors" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1" 2>&1 && echo loaded' _ "$profile"
  [ "$output" = "loaded" ]
}

@test "view-dotfiles: opens the dotfiles repo in VS Code" {
  shopt -s expand_aliases
  eval view-dotfiles
  run cat "$calls"
  [ "$output" = "code $HOME/dotfiles" ]
}

@test "view-dotfiles: is an alias for code ~/dotfiles" {
  run alias view-dotfiles
  [ "$output" = "alias view-dotfiles='code ~/dotfiles'" ]
}

@test "view-dotfiles: is an alias for code ~/dotfiles in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; print -r -- "${aliases[view-dotfiles]}"' _ "$profile"
  [ "$output" = "code ~/dotfiles" ]
}

@test "commit: prints the usage when no message is given" {
  run commit
  [ "$output" = 'Usage: commit "message"' ]
}

@test "commit: returns 1 when no message is given" {
  run commit
  [ "$status" -eq 1 ]
}

@test "commit: runs no git command when no message is given" {
  run commit
  [ ! -e "$calls" ]
}

@test "commit: prints the usage when the message is empty" {
  run commit ""
  [ "$output" = 'Usage: commit "message"' ]
}

@test "commit: returns 1 when the message is empty" {
  run commit ""
  [ "$status" -eq 1 ]
}

@test "commit: runs no git command when the message is empty" {
  run commit ""
  [ ! -e "$calls" ]
}

@test "commit: runs git pull first" {
  run commit "message"
  run head -n 1 "$calls"
  [ "$output" = "git pull" ]
}

@test "commit: prints Git pull failed. Aborting. when git pull fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != pull ]; }
  run commit "message"
  [ "${lines[1]}" = "Git pull failed. Aborting." ]
}

@test "commit: returns 1 when git pull fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != pull ]; }
  run commit "message"
  [ "$status" -eq 1 ]
}

@test "commit: does not stage when git pull fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != pull ]; }
  run commit "message"
  run grep -c "^git add" "$calls"
  [ "$output" = "0" ]
}

@test "commit: does not commit when git pull fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != pull ]; }
  run commit "message"
  run grep -c "^git commit" "$calls"
  [ "$output" = "0" ]
}

@test "commit: does not push when git pull fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != pull ]; }
  run commit "message"
  run grep -c "^git push" "$calls"
  [ "$output" = "0" ]
}

@test "commit: runs git add . after the pull" {
  run commit "message"
  run head -n 2 "$calls"
  [ "$output" = "$(printf 'git pull\ngit add .')" ]
}

@test "commit: runs git commit -m with the message after staging" {
  run commit "message"
  run sed -n '2,3p' "$calls"
  [ "$output" = "$(printf 'git add .\ngit commit -m message')" ]
}

@test "commit: passes a message containing spaces and quotes to git commit unchanged" {
  git() { if [ "$1" = commit ]; then printf '%s\n' "$3" >> "$calls"; fi; }
  run commit "fix the \"quoted\"  bug's   spacing"
  run cat "$calls"
  [ "$output" = "fix the \"quoted\"  bug's   spacing" ]
}

@test "commit: prints Git commit failed or nothing to commit. Aborting. when git commit fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != commit ]; }
  run commit "message"
  [ "${lines[3]}" = "Git commit failed or nothing to commit. Aborting." ]
}

@test "commit: returns 1 when git commit fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != commit ]; }
  run commit "message"
  [ "$status" -eq 1 ]
}

@test "commit: does not push when git commit fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != commit ]; }
  run commit "message"
  run grep -c "^git push" "$calls"
  [ "$output" = "0" ]
}

@test "commit: runs git push after the commit" {
  run commit "message"
  run sed -n '3,4p' "$calls"
  [ "$output" = "$(printf 'git commit -m message\ngit push')" ]
}

@test "commit: prints the four step messages in order, with the message in the commit step" {
  run commit "my change"
  [ "$output" = "$(printf '%s\n' "-> Pulling latest changes..." "-> Staging all changes..." "-> Committing with message: 'my change'..." "-> Pushing to remote...")" ]
}

@test "commit: runs git pull, git add ., git commit and git push in order in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; git() { echo "git $*" >> "$calls"; }; commit "message"' _ "$profile" "$calls"
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "git pull" "git add ." "git commit -m message" "git push")" ]
}

@test "lsfunc: prints the expected list" {
  run lsfunc
  [ "$output" = "$lsfunc_list" ]
}

@test "lsfunc: prints the same text as profile.ps1" {
  run lsfunc
  [ "$output" = "$(sed -n '/^    Write-Host @"$/,/^"@$/p' "$BATS_TEST_DIRNAME/../profile.ps1" | sed '1d;$d')" ]
}

@test "lsfunc: lists every command defined in the profile" {
  run lsfunc
  missing=0
  while IFS= read -r name; do
    printf '%s\n' "$output" | grep -q "^$name " || missing=$((missing + 1))
  done < <(sed -n -e 's/^\([a-z-]*\)() {$/\1/p' -e 's/^alias \([a-z-]*\)=.*/\1/p' "$profile")
  [ "$missing" -eq 0 ]
}

@test "lsfunc: lists only commands that are defined in the profile" {
  defined="$(sed -n -e 's/^\([a-z-]*\)() {$/\1/p' -e 's/^alias \([a-z-]*\)=.*/\1/p' "$profile")"
  run lsfunc
  extra=0
  while IFS= read -r line; do
    printf '%s\n' "$defined" | grep -qx "${line%% *}" || extra=$((extra + 1))
  done <<< "$output"
  [ "$extra" -eq 0 ]
}

@test "lsfunc: prints the expected list in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; lsfunc' _ "$profile"
  [ "$output" = "$lsfunc_list" ]
}

@test "new-python: prints the usage when no name is given" {
  run new-python
  [ "$output" = "Usage: new-python <name>" ]
}

@test "new-python: returns 1 when no name is given" {
  run new-python
  [ "$status" -eq 1 ]
}

@test "new-python: runs no command when no name is given" {
  run new-python
  [ ! -e "$calls" ]
}

@test "new-python: runs uv init with the name" {
  new-python demo
  run head -n 1 "$calls"
  [ "$output" = "uv init demo" ]
}

@test "new-python: returns 1 when uv init fails" {
  uv() { echo "uv $*" >> "$calls"; mkdir "$2"; return 1; }
  run new-python demo
  [ "$status" -eq 1 ]
}

@test "new-python: does not move into the folder when uv init fails" {
  uv() { echo "uv $*" >> "$calls"; mkdir "$2"; return 1; }
  new-python demo || true
  [ "$PWD" = "$work" ]
}

@test "new-python: does not copy anything when uv init fails" {
  uv() { echo "uv $*" >> "$calls"; mkdir "$2"; return 1; }
  run new-python demo
  [ -z "$(find "$work" -type f)" ]
}

@test "new-python: does not install anything when uv init fails" {
  uv() { echo "uv $*" >> "$calls"; mkdir "$2"; return 1; }
  run new-python demo
  run grep -c "^uv add" "$calls"
  [ "$output" = "0" ]
}

@test "new-python: moves into the new folder" {
  new-python demo
  [ "$PWD" = "$work/demo" ]
}

@test "new-python: copies every file in templates/common/files, including hidden files" {
  new-python demo
  [ -z "$(diff -r "$HOME/dotfiles/templates/common/files" "$work/demo" 2>&1 | grep -v "^Only in $work/demo")" ]
}

@test "new-python: reads the templates from ~/dotfiles" {
  echo "marker" > "$HOME/dotfiles/templates/common/files/marker.txt"
  new-python demo
  [ -f "$work/demo/marker.txt" ]
}

@test "new-python: finds the templates when run from any folder" {
  mkdir -p "$work/some/other/folder"
  cd "$work/some/other/folder"
  new-python demo
  [ -f "$work/some/other/folder/demo/.gitignore" ]
}

@test "new-python: copies every file in templates/python/files, including hidden files and nested folders" {
  new-python demo
  [ -z "$(diff -r "$HOME/dotfiles/templates/python/files" "$work/demo" 2>&1 | grep -v "^Only in $work/demo")" ]
}

@test "new-python: lets a python template file replace a common template file with the same name" {
  echo "python version" > "$HOME/dotfiles/templates/python/files/.gitignore"
  new-python demo
  [ "$(cat "$work/demo/.gitignore")" = "python version" ]
}

@test "new-python: appends templates/python/pyproject.append.toml to the end of pyproject.toml" {
  append="$HOME/dotfiles/templates/python/pyproject.append.toml"
  new-python demo
  [ "$(tail -c "$(($(wc -c < "$append")))" "$work/demo/pyproject.toml")" = "$(cat "$append")" ]
}

@test "new-python: keeps the existing content of pyproject.toml when appending" {
  new-python demo
  [ "$(head -n 2 "$work/demo/pyproject.toml")" = "$(printf '[project]\nname = "demo"')" ]
}

@test "new-python: runs uv add --dev ruff ty pytest pytest-mock inside the new folder" {
  uv() {
    if [ "$1" = init ]; then mkdir "$2" && touch "$2/pyproject.toml"; fi
    if [ "$1" = add ]; then echo "$PWD: uv $*" >> "$calls"; fi
  }
  new-python demo
  run cat "$calls"
  [ "$output" = "$work/demo: uv add --dev ruff ty pytest pytest-mock" ]
}

@test "new-python: handles a name containing spaces" {
  new-python "my project"
  [ -f "$work/my project/.gitignore" ]
}

@test "new-python: prints the step messages in order" {
  run new-python demo
  [ "$output" = "$(printf '%s\n' "-> Running uv init demo (creates the folder and a git repo)..." "-> Moving into demo..." "-> Copying template files..." "-> Adding tool config to pyproject.toml..." "-> Installing dev dependencies...")" ]
}

@test "new-python: runs uv init and uv add in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; uv() { echo "uv $*" >> "$calls"; if [ "$1" = init ]; then mkdir "$2" && touch "$2/pyproject.toml"; fi; }; new-python demo' _ "$profile" "$calls"
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "uv init demo" "uv add --dev ruff ty pytest pytest-mock")" ]
}

@test "new-python: copies templates/common/files in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; uv() { if [ "$1" = init ]; then mkdir "$2" && touch "$2/pyproject.toml"; fi; }; new-python demo' _ "$profile"
  [ -z "$(diff -r "$HOME/dotfiles/templates/common/files" "$work/demo" 2>&1 | grep -v "^Only in $work/demo")" ]
}

@test "new-python: copies templates/python/files in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; uv() { if [ "$1" = init ]; then mkdir "$2" && touch "$2/pyproject.toml"; fi; }; new-python demo' _ "$profile"
  [ -z "$(diff -r "$HOME/dotfiles/templates/python/files" "$work/demo" 2>&1 | grep -v "^Only in $work/demo")" ]
}

@test "new-shell: prints the usage when no name is given" {
  run new-shell
  [ "$output" = "Usage: new-shell <name>" ]
}

@test "new-shell: returns 1 when no name is given" {
  run new-shell
  [ "$status" -eq 1 ]
}

@test "new-shell: creates nothing when no name is given" {
  run new-shell
  [ -z "$(ls -A "$work")" ]
}

@test "new-shell: creates the folder" {
  new-shell demo
  [ -d "$work/demo" ]
}

@test "new-shell: returns 1 when the folder already exists" {
  mkdir demo
  run new-shell demo
  [ "$status" -eq 1 ]
}

@test "new-shell: does not run git init when the folder already exists" {
  mkdir demo
  run new-shell demo
  [ ! -e "$calls" ]
}

@test "new-shell: does not copy anything when the folder already exists" {
  mkdir demo
  run new-shell demo
  [ -z "$(ls -A "$work/demo")" ]
}

@test "new-shell: moves into the new folder" {
  new-shell demo
  [ "$PWD" = "$work/demo" ]
}

@test "new-shell: runs git init inside the new folder" {
  git() { echo "$PWD: git $*" >> "$calls"; }
  new-shell demo
  run cat "$calls"
  [ "$output" = "$work/demo: git init" ]
}

@test "new-shell: copies every file in templates/common/files, including hidden files" {
  new-shell demo
  [ -z "$(diff -r "$HOME/dotfiles/templates/common/files" "$work/demo" 2>&1 | grep -v "^Only in $work/demo")" ]
}

@test "new-shell: reads the templates from ~/dotfiles" {
  echo "marker" > "$HOME/dotfiles/templates/common/files/marker.txt"
  new-shell demo
  [ -f "$work/demo/marker.txt" ]
}

@test "new-shell: finds the templates when run from any folder" {
  mkdir -p "$work/some/other/folder"
  cd "$work/some/other/folder"
  new-shell demo
  [ -f "$work/some/other/folder/demo/.gitignore" ]
}

@test "new-shell: copies every file in templates/shell/files, including .claude and its nested skills" {
  new-shell demo
  [ -z "$(diff -r "$HOME/dotfiles/templates/shell/files" "$work/demo" 2>&1 | grep -v "^Only in $work/demo")" ]
}

@test "new-shell: handles a name containing spaces" {
  new-shell "my project"
  [ -f "$work/my project/.gitignore" ]
}

@test "new-shell: prints the step messages in order" {
  run new-shell demo
  [ "$output" = "$(printf '%s\n' "-> Creating folder demo..." "-> Moving into demo..." "-> Running git init..." "-> Copying template files...")" ]
}

@test "new-shell: creates the folder and runs git init inside it in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; git() { echo "$PWD: git $*" >> "$calls"; }; new-shell demo' _ "$profile" "$calls"
  run cat "$calls"
  [ "$output" = "$work/demo: git init" ]
}

@test "new-shell: copies templates/common/files in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; git() { :; }; new-shell demo' _ "$profile"
  [ -z "$(diff -r "$HOME/dotfiles/templates/common/files" "$work/demo" 2>&1 | grep -v "^Only in $work/demo")" ]
}

@test "new-shell: copies templates/shell/files in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; git() { :; }; new-shell demo' _ "$profile"
  [ -z "$(diff -r "$HOME/dotfiles/templates/shell/files" "$work/demo" 2>&1 | grep -v "^Only in $work/demo")" ]
}

@test "publish-repo: names the repo after the current folder" {
  gh() { echo "$3" >> "$calls"; }
  publish-repo
  run cat "$calls"
  [ "$output" = "work" ]
}

@test "publish-repo: passes a folder name containing spaces as one argument" {
  gh() { echo "$3" >> "$calls"; }
  mkdir "my repo"
  cd "my repo"
  publish-repo
  run cat "$calls"
  [ "$output" = "my repo" ]
}

@test "publish-repo: creates a private repo by default" {
  publish-repo
  run cat "$calls"
  [ "$output" = "gh repo create work --source=. --private --push" ]
}

@test "publish-repo: creates a public repo with -public" {
  publish-repo -public
  run cat "$calls"
  [ "$output" = "gh repo create work --source=. --public --push" ]
}

@test "publish-repo: creates a private repo when given any other argument" {
  publish-repo -private
  run cat "$calls"
  [ "$output" = "gh repo create work --source=. --private --push" ]
}

@test "publish-repo: prints the private message by default" {
  run publish-repo
  [ "$output" = "-> Creating private GitHub repo 'work' and pushing to it..." ]
}

@test "publish-repo: prints the public message when public" {
  run publish-repo -public
  [ "$output" = "-> Creating public GitHub repo 'work' and pushing to it..." ]
}

@test "publish-repo: creates a private repo by default in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; gh() { echo "gh $*" >> "$calls"; }; publish-repo' _ "$profile" "$calls"
  run cat "$calls"
  [ "$output" = "gh repo create work --source=. --private --push" ]
}

@test "publish-repo: creates a public repo with -public in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; gh() { echo "gh $*" >> "$calls"; }; publish-repo -public' _ "$profile" "$calls"
  run cat "$calls"
  [ "$output" = "gh repo create work --source=. --public --push" ]
}

@test "python-check: runs uv run pytest first" {
  run python-check
  run sed -n 1p "$calls"
  [ "$output" = "uv run pytest" ]
}

@test "python-check: runs uv run ty check second" {
  run python-check
  run sed -n 2p "$calls"
  [ "$output" = "uv run ty check" ]
}

@test "python-check: runs uv run ruff check third" {
  run python-check
  run sed -n 3p "$calls"
  [ "$output" = "uv run ruff check" ]
}

@test "python-check: runs uv run ruff format --check fourth" {
  run python-check
  run sed -n 4p "$calls"
  [ "$output" = "uv run ruff format --check" ]
}

@test "python-check: still runs ty, ruff check and ruff format check when pytest fails" {
  uv() { echo "uv $*" >> "$calls"; [ "$2" != pytest ]; }
  run python-check
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "uv run pytest" "uv run ty check" "uv run ruff check" "uv run ruff format --check")" ]
}

@test "python-check: still runs ruff check and ruff format check when ty fails" {
  uv() { echo "uv $*" >> "$calls"; [ "$2" != ty ]; }
  run python-check
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "uv run pytest" "uv run ty check" "uv run ruff check" "uv run ruff format --check")" ]
}

@test "python-check: still runs ruff format check when ruff check fails" {
  uv() { echo "uv $*" >> "$calls"; [ "$*" != "run ruff check" ]; }
  run python-check
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "uv run pytest" "uv run ty check" "uv run ruff check" "uv run ruff format --check")" ]
}

@test "python-check: prints the four step messages in order" {
  run python-check
  [ "$output" = "$(printf '%s\n' "-> Running pytest..." "-> Running ty check..." "-> Running ruff check..." "-> Running ruff format check...")" ]
}

@test "python-check: runs the four checks in order in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; uv() { echo "uv $*" >> "$calls"; }; python-check' _ "$profile" "$calls"
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "uv run pytest" "uv run ty check" "uv run ruff check" "uv run ruff format --check")" ]
}

@test "setup-computer: installs Homebrew when brew isn't found on macOS" {
  uname() { echo Darwin; }
  command() { if [ "$*" = "-v brew" ]; then return 1; fi; builtin command "$@"; }
  run setup-computer
  run grep -cFx "curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh" "$calls"
  [ "$output" = "1" ]
}

@test "setup-computer: adds the Homebrew shellenv line to ~/.zprofile when installing Homebrew on macOS" {
  uname() { echo Darwin; }
  command() { if [ "$*" = "-v brew" ]; then return 1; fi; builtin command "$@"; }
  run setup-computer
  [ "$(cat "$HOME/.zprofile")" = 'eval "$(/opt/homebrew/bin/brew shellenv)"' ]
}

@test "setup-computer: does not install Homebrew when brew is found on macOS" {
  uname() { echo Darwin; }
  run setup-computer
  run grep -c "Homebrew/install" "$calls"
  [ "$output" = "0" ]
}

@test "setup-computer: does not change ~/.zprofile when brew is found on macOS" {
  uname() { echo Darwin; }
  echo "existing" > "$HOME/.zprofile"
  run setup-computer
  [ "$(cat "$HOME/.zprofile")" = "existing" ]
}

@test "setup-computer: installs every app in the macOS list with brew install, in order on macOS" {
  uname() { echo Darwin; }
  run setup-computer
  run grep "^brew install " "$calls"
  [ "$output" = "$(printf 'brew install %s\n' "${mac_apps[@]}")" ]
}

@test "setup-computer: keeps installing the remaining apps when one fails on macOS" {
  uname() { echo Darwin; }
  brew() { echo "brew $*" >> "$calls"; [ "$*" != "install git" ]; }
  run setup-computer
  run grep "^brew install " "$calls"
  [ "$output" = "$(printf 'brew install %s\n' "${mac_apps[@]}")" ]
}

@test "setup-computer: runs brew link --force postgresql@18 on macOS" {
  uname() { echo Darwin; }
  run setup-computer
  run grep -cFx "brew link --force postgresql@18" "$calls"
  [ "$output" = "1" ]
}

@test "setup-computer: runs brew services start postgresql@18 on macOS" {
  uname() { echo Darwin; }
  run setup-computer
  run grep -cFx "brew services start postgresql@18" "$calls"
  [ "$output" = "1" ]
}

@test "setup-computer: installs Rust with the rustup installer and -y on macOS" {
  uname() { echo Darwin; }
  run setup-computer
  run grep -A1 -Fx "curl --proto =https --tlsv1.2 -sSf https://sh.rustup.rs" "$calls"
  [ "$output" = "$(printf '%s\n' "curl --proto =https --tlsv1.2 -sSf https://sh.rustup.rs" "sh -s -- -y")" ]
}

@test "setup-computer: does not run yay, sudo or systemctl on macOS" {
  uname() { echo Darwin; }
  run setup-computer
  run grep -cE "^(yay|sudo|systemctl) " "$calls"
  [ "$output" = "0" ]
}

@test "setup-computer: installs every package in the Arch list with yay -S --needed --noconfirm, in order on Linux" {
  uname() { echo Linux; }
  run setup-computer
  run grep "^yay " "$calls"
  [ "$output" = "$(printf 'yay -S --needed --noconfirm %s\n' "${arch_apps[@]}")" ]
}

@test "setup-computer: keeps installing the remaining packages when one fails on Linux" {
  uname() { echo Linux; }
  yay() { echo "yay $*" >> "$calls"; [ "$4" != github-cli ]; }
  run setup-computer
  run grep "^yay " "$calls"
  [ "$output" = "$(printf 'yay -S --needed --noconfirm %s\n' "${arch_apps[@]}")" ]
}

@test "setup-computer: enables and starts Docker with systemctl enable --now docker on Linux" {
  uname() { echo Linux; }
  run setup-computer
  run grep -cFx "sudo systemctl enable --now docker" "$calls"
  [ "$output" = "1" ]
}

@test "setup-computer: adds the current user to the docker group on Linux" {
  uname() { echo Linux; }
  USER=tester
  run setup-computer
  run grep -cFx "sudo usermod -aG docker tester" "$calls"
  [ "$output" = "1" ]
}

@test "setup-computer: initialises the Postgres data folder when it doesn't exist on Linux" {
  uname() { echo Linux; }
  sudo() { echo "sudo $*" >> "$calls"; [ "$*" != "test -d /var/lib/postgres/data/base" ]; }
  run setup-computer
  run grep -cFx "sudo -u postgres initdb -D /var/lib/postgres/data" "$calls"
  [ "$output" = "1" ]
}

@test "setup-computer: does not initialise the Postgres data folder when it already exists on Linux" {
  uname() { echo Linux; }
  run setup-computer
  run grep -c "initdb" "$calls"
  [ "$output" = "0" ]
}

@test "setup-computer: enables and starts Postgres with systemctl enable --now postgresql on Linux" {
  uname() { echo Linux; }
  run setup-computer
  run grep -cFx "sudo systemctl enable --now postgresql" "$calls"
  [ "$output" = "1" ]
}

@test "setup-computer: runs rustup default stable on Linux" {
  uname() { echo Linux; }
  run setup-computer
  run grep -cFx "rustup default stable" "$calls"
  [ "$output" = "1" ]
}

@test "setup-computer: does not run brew on Linux" {
  uname() { echo Linux; }
  run setup-computer
  run grep -c "^brew " "$calls"
  [ "$output" = "0" ]
}

@test "setup-computer: runs the Claude Code installer from https://claude.ai/install.sh on macOS" {
  uname() { echo Darwin; }
  run setup-computer
  run grep -A1 -Fx "curl -fsSL https://claude.ai/install.sh" "$calls"
  [ "$output" = "$(printf '%s\n' "curl -fsSL https://claude.ai/install.sh" "bash")" ]
}

@test "setup-computer: runs the Claude Code installer from https://claude.ai/install.sh on Linux" {
  uname() { echo Linux; }
  run setup-computer
  run grep -A1 -Fx "curl -fsSL https://claude.ai/install.sh" "$calls"
  [ "$output" = "$(printf '%s\n' "curl -fsSL https://claude.ai/install.sh" "bash")" ]
}

@test "setup-computer: runs the uv installer from https://astral.sh/uv/install.sh on macOS" {
  uname() { echo Darwin; }
  run setup-computer
  run grep -A1 -Fx "curl -LsSf https://astral.sh/uv/install.sh" "$calls"
  [ "$output" = "$(printf '%s\n' "curl -LsSf https://astral.sh/uv/install.sh" "sh")" ]
}

@test "setup-computer: runs the uv installer from https://astral.sh/uv/install.sh on Linux" {
  uname() { echo Linux; }
  run setup-computer
  run grep -A1 -Fx "curl -LsSf https://astral.sh/uv/install.sh" "$calls"
  [ "$output" = "$(printf '%s\n' "curl -LsSf https://astral.sh/uv/install.sh" "sh")" ]
}

@test "setup-computer: runs uv python install --default with ~/.local/bin/uv on macOS" {
  uname() { echo Darwin; }
  run setup-computer
  run grep -cFx "$HOME/.local/bin/uv python install --default" "$calls"
  [ "$output" = "1" ]
}

@test "setup-computer: runs uv python install --default with ~/.local/bin/uv on Linux" {
  uname() { echo Linux; }
  run setup-computer
  run grep -cFx "$HOME/.local/bin/uv python install --default" "$calls"
  [ "$output" = "1" ]
}

@test "setup-computer: installs every VS Code extension in the list with code --install-extension, in order on macOS" {
  uname() { echo Darwin; }
  run setup-computer
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf 'code --install-extension %s\n' "${extensions[@]}")" ]
}

@test "setup-computer: installs every VS Code extension in the list with code --install-extension, in order on Linux" {
  uname() { echo Linux; }
  run setup-computer
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf 'code --install-extension %s\n' "${extensions[@]}")" ]
}

@test "setup-computer: has the same extension list as profile.ps1 on macOS" {
  uname() { echo Darwin; }
  run setup-computer
  run sed -n "s/^code --install-extension //p" "$calls"
  [ "$output" = "$(sed -n "/^ *\$extensions = @(/,/^ *)/s/^ *'\(.*\)'$/\1/p" "$BATS_TEST_DIRNAME/../profile.ps1")" ]
}

@test "setup-computer: has the same extension list as profile.ps1 on Linux" {
  uname() { echo Linux; }
  run setup-computer
  run sed -n "s/^code --install-extension //p" "$calls"
  [ "$output" = "$(sed -n "/^ *\$extensions = @(/,/^ *)/s/^ *'\(.*\)'$/\1/p" "$BATS_TEST_DIRNAME/../profile.ps1")" ]
}

@test "setup-computer: keeps installing the remaining extensions when one fails on macOS" {
  uname() { echo Darwin; }
  code() { echo "code $*" >> "$calls"; [ "$2" != anthropic.claude-code ]; }
  run setup-computer
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf 'code --install-extension %s\n' "${extensions[@]}")" ]
}

@test "setup-computer: keeps installing the remaining extensions when one fails on Linux" {
  uname() { echo Linux; }
  code() { echo "code $*" >> "$calls"; [ "$2" != anthropic.claude-code ]; }
  run setup-computer
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf 'code --install-extension %s\n' "${extensions[@]}")" ]
}

@test "setup-computer: copies the VS Code settings to ~/Library/Application Support/Code/User/settings.json on macOS" {
  uname() { echo Darwin; }
  run setup-computer
  run cmp "$HOME/dotfiles/vscode/settings.json" "$HOME/Library/Application Support/Code/User/settings.json"
  [ "$status" -eq 0 ]
}

@test "setup-computer: copies the VS Code settings to ~/.config/Code/User/settings.json on Linux" {
  uname() { echo Linux; }
  run setup-computer
  run cmp "$HOME/dotfiles/vscode/settings.json" "$HOME/.config/Code/User/settings.json"
  [ "$status" -eq 0 ]
}

@test "setup-computer: creates the VS Code user settings folder when it doesn't exist on macOS" {
  uname() { echo Darwin; }
  run setup-computer
  [ -d "$HOME/Library/Application Support/Code/User" ]
}

@test "setup-computer: creates the VS Code user settings folder when it doesn't exist on Linux" {
  uname() { echo Linux; }
  run setup-computer
  [ -d "$HOME/.config/Code/User" ]
}

@test "setup-computer: copies vscode/settings.json into the VS Code user settings folder on macOS" {
  uname() { echo Darwin; }
  echo '{"marker": true}' > "$HOME/dotfiles/vscode/settings.json"
  run setup-computer
  [ "$(cat "$HOME/Library/Application Support/Code/User/settings.json")" = '{"marker": true}' ]
}

@test "setup-computer: copies vscode/settings.json into the VS Code user settings folder on Linux" {
  uname() { echo Linux; }
  echo '{"marker": true}' > "$HOME/dotfiles/vscode/settings.json"
  run setup-computer
  [ "$(cat "$HOME/.config/Code/User/settings.json")" = '{"marker": true}' ]
}

@test "setup-computer: replaces an existing VS Code settings.json on macOS" {
  uname() { echo Darwin; }
  mkdir -p "$HOME/Library/Application Support/Code/User"
  echo "old" > "$HOME/Library/Application Support/Code/User/settings.json"
  run setup-computer
  run cmp "$HOME/dotfiles/vscode/settings.json" "$HOME/Library/Application Support/Code/User/settings.json"
  [ "$status" -eq 0 ]
}

@test "setup-computer: replaces an existing VS Code settings.json on Linux" {
  uname() { echo Linux; }
  mkdir -p "$HOME/.config/Code/User"
  echo "old" > "$HOME/.config/Code/User/settings.json"
  run setup-computer
  run cmp "$HOME/dotfiles/vscode/settings.json" "$HOME/.config/Code/User/settings.json"
  [ "$status" -eq 0 ]
}

@test "setup-computer: makes main the default branch name with git config --global init.defaultBranch main on macOS" {
  uname() { echo Darwin; }
  run setup-computer
  grep -qx "git config --global init.defaultBranch main" "$calls"
}

@test "setup-computer: makes main the default branch name with git config --global init.defaultBranch main on Linux" {
  uname() { echo Linux; }
  run setup-computer
  grep -qx "git config --global init.defaultBranch main" "$calls"
}

@test "setup-computer: prints the step messages in order on macOS" {
  uname() { echo Darwin; }
  run setup-computer
  [ "$output" = "$(
    printf -- '-> Installing %s...\n' "${mac_apps[@]}"
    printf '%s\n' "-> Putting Postgres on PATH and starting it..." "-> Installing Rust..." "-> Installing Claude Code CLI..." "-> Installing uv..." "-> Installing Python with uv..."
    printf -- '-> Installing VS Code extension %s...\n' "${extensions[@]}"
    printf '%s\n' "-> Copying VS Code settings..." "-> Making main the default branch name for new git repos..."
  )" ]
}

@test "setup-computer: prints the step messages in order on Linux" {
  uname() { echo Linux; }
  run setup-computer
  [ "$output" = "$(
    printf -- '-> Installing %s...\n' "${arch_apps[@]}"
    printf '%s\n' "-> Starting Docker and letting you use it without sudo..." "-> Setting up and starting Postgres..." "-> Installing the stable Rust toolchain..." "-> Installing Claude Code CLI..." "-> Installing uv..." "-> Installing Python with uv..."
    printf -- '-> Installing VS Code extension %s...\n' "${extensions[@]}"
    printf '%s\n' "-> Copying VS Code settings..." "-> Making main the default branch name for new git repos..."
  )" ]
}

@test "setup-computer: installs every app in the macOS list in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; uname() { echo Darwin; }; brew() { echo "brew $*" >> "$calls"; }; yay() { echo "yay $*" >> "$calls"; }; sudo() { echo "sudo $*" >> "$calls"; }; systemctl() { echo "systemctl $*" >> "$calls"; }; rustup() { echo "rustup $*" >> "$calls"; }; claude() { echo "claude $*" >> "$calls"; }; uv() { echo "uv $*" >> "$calls"; }; code() { echo "code $*" >> "$calls"; }; curl() { echo "curl $*" >> "$calls"; }; bash() { cat > /dev/null; echo bash "$@" >> "$calls"; }; sh() { cat > /dev/null; echo sh "$@" >> "$calls"; }; git() { echo "git $*" >> "$calls"; }; setup-computer' _ "$profile" "$calls"
  run grep "^brew install " "$calls"
  [ "$output" = "$(printf 'brew install %s\n' "${mac_apps[@]}")" ]
}

@test "setup-computer: installs every package in the Arch list in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; uname() { echo Linux; }; brew() { echo "brew $*" >> "$calls"; }; yay() { echo "yay $*" >> "$calls"; }; sudo() { echo "sudo $*" >> "$calls"; }; systemctl() { echo "systemctl $*" >> "$calls"; }; rustup() { echo "rustup $*" >> "$calls"; }; claude() { echo "claude $*" >> "$calls"; }; uv() { echo "uv $*" >> "$calls"; }; code() { echo "code $*" >> "$calls"; }; curl() { echo "curl $*" >> "$calls"; }; bash() { cat > /dev/null; echo bash "$@" >> "$calls"; }; sh() { cat > /dev/null; echo sh "$@" >> "$calls"; }; git() { echo "git $*" >> "$calls"; }; setup-computer' _ "$profile" "$calls"
  run grep "^yay " "$calls"
  [ "$output" = "$(printf 'yay -S --needed --noconfirm %s\n' "${arch_apps[@]}")" ]
}

@test "setup-computer: installs every VS Code extension in the list in zsh on macOS" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; uname() { echo Darwin; }; brew() { echo "brew $*" >> "$calls"; }; yay() { echo "yay $*" >> "$calls"; }; sudo() { echo "sudo $*" >> "$calls"; }; systemctl() { echo "systemctl $*" >> "$calls"; }; rustup() { echo "rustup $*" >> "$calls"; }; claude() { echo "claude $*" >> "$calls"; }; uv() { echo "uv $*" >> "$calls"; }; code() { echo "code $*" >> "$calls"; }; curl() { echo "curl $*" >> "$calls"; }; bash() { cat > /dev/null; echo bash "$@" >> "$calls"; }; sh() { cat > /dev/null; echo sh "$@" >> "$calls"; }; git() { echo "git $*" >> "$calls"; }; setup-computer' _ "$profile" "$calls"
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf 'code --install-extension %s\n' "${extensions[@]}")" ]
}

@test "setup-computer: installs every VS Code extension in the list in zsh on Linux" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; uname() { echo Linux; }; brew() { echo "brew $*" >> "$calls"; }; yay() { echo "yay $*" >> "$calls"; }; sudo() { echo "sudo $*" >> "$calls"; }; systemctl() { echo "systemctl $*" >> "$calls"; }; rustup() { echo "rustup $*" >> "$calls"; }; claude() { echo "claude $*" >> "$calls"; }; uv() { echo "uv $*" >> "$calls"; }; code() { echo "code $*" >> "$calls"; }; curl() { echo "curl $*" >> "$calls"; }; bash() { cat > /dev/null; echo bash "$@" >> "$calls"; }; sh() { cat > /dev/null; echo sh "$@" >> "$calls"; }; git() { echo "git $*" >> "$calls"; }; setup-computer' _ "$profile" "$calls"
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf 'code --install-extension %s\n' "${extensions[@]}")" ]
}

@test "upgrade-apps: runs brew update first on macOS" {
  uname() { echo Darwin; }
  run upgrade-apps
  run head -n 1 "$calls"
  [ "$output" = "brew update" ]
}

@test "upgrade-apps: runs brew upgrade after brew update on macOS" {
  uname() { echo Darwin; }
  run upgrade-apps
  run head -n 2 "$calls"
  [ "$output" = "$(printf '%s\n' "brew update" "brew upgrade")" ]
}

@test "upgrade-apps: runs yay -Syu first on Linux" {
  uname() { echo Linux; }
  run upgrade-apps
  run head -n 1 "$calls"
  [ "$output" = "yay -Syu" ]
}

@test "upgrade-apps: does not run yay on macOS" {
  uname() { echo Darwin; }
  run upgrade-apps
  run grep -c "^yay" "$calls"
  [ "$output" = "0" ]
}

@test "upgrade-apps: does not run brew on Linux" {
  uname() { echo Linux; }
  run upgrade-apps
  run grep -c "^brew" "$calls"
  [ "$output" = "0" ]
}

@test "upgrade-apps: runs claude update on macOS" {
  uname() { echo Darwin; }
  run upgrade-apps
  run grep -cFx "claude update" "$calls"
  [ "$output" = "1" ]
}

@test "upgrade-apps: runs claude update on Linux" {
  uname() { echo Linux; }
  run upgrade-apps
  run grep -cFx "claude update" "$calls"
  [ "$output" = "1" ]
}

@test "upgrade-apps: runs uv self update on macOS" {
  uname() { echo Darwin; }
  run upgrade-apps
  run grep -cFx "uv self update" "$calls"
  [ "$output" = "1" ]
}

@test "upgrade-apps: runs uv self update on Linux" {
  uname() { echo Linux; }
  run upgrade-apps
  run grep -cFx "uv self update" "$calls"
  [ "$output" = "1" ]
}

@test "upgrade-apps: runs rustup update on macOS" {
  uname() { echo Darwin; }
  run upgrade-apps
  run grep -cFx "rustup update" "$calls"
  [ "$output" = "1" ]
}

@test "upgrade-apps: runs rustup update on Linux" {
  uname() { echo Linux; }
  run upgrade-apps
  run grep -cFx "rustup update" "$calls"
  [ "$output" = "1" ]
}

@test "upgrade-apps: runs uv python upgrade on macOS" {
  uname() { echo Darwin; }
  run upgrade-apps
  run grep -cFx "uv python upgrade" "$calls"
  [ "$output" = "1" ]
}

@test "upgrade-apps: runs uv python upgrade on Linux" {
  uname() { echo Linux; }
  run upgrade-apps
  run grep -cFx "uv python upgrade" "$calls"
  [ "$output" = "1" ]
}

@test "upgrade-apps: runs code --update-extensions on macOS" {
  uname() { echo Darwin; }
  run upgrade-apps
  run grep -cFx "code --update-extensions" "$calls"
  [ "$output" = "1" ]
}

@test "upgrade-apps: runs code --update-extensions on Linux" {
  uname() { echo Linux; }
  run upgrade-apps
  run grep -cFx "code --update-extensions" "$calls"
  [ "$output" = "1" ]
}

@test "upgrade-apps: runs the steps in order, after the package manager upgrade on macOS" {
  uname() { echo Darwin; }
  run upgrade-apps
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "brew update" "brew upgrade" "claude update" "uv self update" "rustup update" "uv python upgrade" "code --update-extensions")" ]
}

@test "upgrade-apps: runs the steps in order, after the package manager upgrade on Linux" {
  uname() { echo Linux; }
  run upgrade-apps
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "yay -Syu" "claude update" "uv self update" "rustup update" "uv python upgrade" "code --update-extensions")" ]
}

@test "upgrade-apps: keeps going when a step fails on macOS" {
  uname() { echo Darwin; }
  brew() { echo "brew $*" >> "$calls"; return 1; }
  claude() { echo "claude $*" >> "$calls"; return 1; }
  uv() { echo "uv $*" >> "$calls"; return 1; }
  rustup() { echo "rustup $*" >> "$calls"; return 1; }
  code() { echo "code $*" >> "$calls"; return 1; }
  run upgrade-apps
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "brew update" "brew upgrade" "claude update" "uv self update" "rustup update" "uv python upgrade" "code --update-extensions")" ]
}

@test "upgrade-apps: keeps going when a step fails on Linux" {
  uname() { echo Linux; }
  yay() { echo "yay $*" >> "$calls"; return 1; }
  claude() { echo "claude $*" >> "$calls"; return 1; }
  uv() { echo "uv $*" >> "$calls"; return 1; }
  rustup() { echo "rustup $*" >> "$calls"; return 1; }
  code() { echo "code $*" >> "$calls"; return 1; }
  run upgrade-apps
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "yay -Syu" "claude update" "uv self update" "rustup update" "uv python upgrade" "code --update-extensions")" ]
}

@test "upgrade-apps: prints the step messages in order on macOS" {
  uname() { echo Darwin; }
  run upgrade-apps
  [ "$output" = "$(printf '%s\n' "-> Upgrading all Homebrew apps..." "-> Upgrading Claude Code..." "-> Upgrading uv..." "-> Upgrading Rust..." "-> Upgrading Python installed by uv..." "-> Upgrading VS Code extensions...")" ]
}

@test "upgrade-apps: prints the step messages in order on Linux" {
  uname() { echo Linux; }
  run upgrade-apps
  [ "$output" = "$(printf '%s\n' "-> Upgrading all Arch packages..." "-> Upgrading Claude Code..." "-> Upgrading uv..." "-> Upgrading Rust..." "-> Upgrading Python installed by uv..." "-> Upgrading VS Code extensions...")" ]
}

@test "upgrade-apps: runs every upgrade step in order in zsh on macOS" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; uname() { echo Darwin; }; brew() { echo "brew $*" >> "$calls"; }; yay() { echo "yay $*" >> "$calls"; }; sudo() { echo "sudo $*" >> "$calls"; }; systemctl() { echo "systemctl $*" >> "$calls"; }; rustup() { echo "rustup $*" >> "$calls"; }; claude() { echo "claude $*" >> "$calls"; }; uv() { echo "uv $*" >> "$calls"; }; code() { echo "code $*" >> "$calls"; }; curl() { echo "curl $*" >> "$calls"; }; bash() { cat > /dev/null; echo bash "$@" >> "$calls"; }; sh() { cat > /dev/null; echo sh "$@" >> "$calls"; }; upgrade-apps' _ "$profile" "$calls"
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "brew update" "brew upgrade" "claude update" "uv self update" "rustup update" "uv python upgrade" "code --update-extensions")" ]
}

@test "upgrade-apps: runs every upgrade step in order in zsh on Linux" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; uname() { echo Linux; }; brew() { echo "brew $*" >> "$calls"; }; yay() { echo "yay $*" >> "$calls"; }; sudo() { echo "sudo $*" >> "$calls"; }; systemctl() { echo "systemctl $*" >> "$calls"; }; rustup() { echo "rustup $*" >> "$calls"; }; claude() { echo "claude $*" >> "$calls"; }; uv() { echo "uv $*" >> "$calls"; }; code() { echo "code $*" >> "$calls"; }; curl() { echo "curl $*" >> "$calls"; }; bash() { cat > /dev/null; echo bash "$@" >> "$calls"; }; sh() { cat > /dev/null; echo sh "$@" >> "$calls"; }; upgrade-apps' _ "$profile" "$calls"
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "yay -Syu" "claude update" "uv self update" "rustup update" "uv python upgrade" "code --update-extensions")" ]
}

@test "venv: creates .venv in the current folder" {
  python3() { echo "$PWD: python3 $*" >> "$calls"; make_fake_venv; }
  run venv
  run head -n 1 "$calls"
  [ "$output" = "$work: python3 -m venv .venv" ]
}

@test "venv: creates .venv with python3 -m venv .venv" {
  run venv
  run head -n 1 "$calls"
  [ "$output" = "python3 -m venv .venv" ]
}

@test "venv: prints Failed to create virtual environment. when creating it fails" {
  python3() { echo "python3 $*" >> "$calls"; make_fake_venv; return 1; }
  run venv
  [ "${lines[1]}" = "Failed to create virtual environment." ]
}

@test "venv: returns 1 when creating .venv fails" {
  python3() { echo "python3 $*" >> "$calls"; make_fake_venv; return 1; }
  run venv
  [ "$status" -eq 1 ]
}

@test "venv: does not upgrade pip when creating it fails" {
  python3() { echo "python3 $*" >> "$calls"; make_fake_venv; return 1; }
  run venv
  run grep -c "pip install --upgrade pip" "$calls"
  [ "$output" = "0" ]
}

@test "venv: does not install packages when creating it fails" {
  python3() { echo "python3 $*" >> "$calls"; make_fake_venv; return 1; }
  touch requirements.txt
  run venv
  run grep -c "pip install -r" "$calls"
  [ "$output" = "0" ]
}

@test "venv: does not activate when creating it fails" {
  python3() { echo "python3 $*" >> "$calls"; make_fake_venv; return 1; }
  venv || true
  [ -z "${VIRTUAL_ENV:-}" ]
}

@test "venv: uses .venv/bin/python" {
  touch requirements.txt
  run venv
  run grep -c "^\.venv/bin/python -m pip install " "$calls"
  [ "$output" = "2" ]
}

@test "venv: upgrades pip quietly with the .venv Python" {
  run venv
  run grep -cFx ".venv/bin/python -m pip install --upgrade pip --quiet" "$calls"
  [ "$output" = "1" ]
}

@test "venv: installs requirements.txt with the .venv Python when it exists" {
  touch requirements.txt
  run venv
  run grep -cFx ".venv/bin/python -m pip install -r requirements.txt" "$calls"
  [ "$output" = "1" ]
}

@test "venv: prints No requirements.txt found. Skipping package installation. when it doesn't exist" {
  run venv
  [ "${lines[2]}" = "-> No requirements.txt found. Skipping package installation." ]
}

@test "venv: does not install packages when requirements.txt doesn't exist" {
  run venv
  run grep -c "pip install -r" "$calls"
  [ "$output" = "0" ]
}

@test "venv: activates .venv in the calling shell, so it stays active after the function returns" {
  venv
  [ "$VIRTUAL_ENV" = "$work/.venv" ]
}

@test "venv: activates with .venv/bin/activate" {
  run venv
  run tail -n 1 "$calls"
  [ "$output" = "sourced .venv/bin/activate" ]
}

@test "venv: prints the step messages in order" {
  touch requirements.txt
  run venv
  [ "$output" = "$(printf '%s\n' "-> Creating virtual environment (.venv)..." "-> Upgrading pip..." "-> Installing dependencies from requirements.txt..." "-> Activating virtual environment...")" ]
}

@test "venv: creates, sets up and activates .venv in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  make_fake_venv
  run zsh -c 'source "$1"; calls="$2"; python3() { echo "python3 $*" >> "$calls"; }; venv' _ "$profile" "$calls"
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "python3 -m venv .venv" ".venv/bin/python -m pip install --upgrade pip --quiet" "sourced .venv/bin/activate")" ]
}

@test "venv: keeps .venv active after the function returns in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  make_fake_venv
  run zsh -c 'source "$1"; python3() { :; }; venv > /dev/null; print -r -- "$VIRTUAL_ENV"' _ "$profile"
  [ "$output" = "$work/.venv" ]
}
