#!/usr/bin/env bats

mac_apps=(git postgresql@18 hashicorp/tap/terraform)
arch_apps=(github-cli base-devel camunda-modeler-bin)
extensions=(anthropic.claude-code ms-python.python github.vscode-github-actions)
help_list='dot-commit "message"   Pull, stage all, commit and push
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
dot-help               Show this list'

merge_failed="Merging failed, so ~/.claude/settings.json was left unchanged. Check that it and the repo's claude/settings.json hold valid settings, then run dot-setup-claude again."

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
  cp -R "$BATS_TEST_DIRNAME/../templates" "$BATS_TEST_DIRNAME/../vscode" "$BATS_TEST_DIRNAME/../claude" "$HOME/dotfiles"
  mkdir -p "$HOME/dotfiles/apps"
  printf '%s\n' "${mac_apps[@]}" > "$HOME/dotfiles/apps/brew.txt"
  printf '%s\n' "${arch_apps[@]}" > "$HOME/dotfiles/apps/yay.txt"
  printf '%s\n' "${extensions[@]}" > "$HOME/dotfiles/vscode/extensions.txt"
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
  codegraph() { echo "codegraph $*" >> "$calls"; }
  python3() { echo "python3 $*" >> "$calls"; make_fake_venv; }
  case "$BATS_TEST_DESCRIPTION" in
    "dot-setup-claude: "*)
      settings="$HOME/.claude/settings.json"
      printf '#!/bin/sh\necho "$0 $*" >> "%s"\n' "$calls" > "$HOME/.local/bin/codegraph"
      chmod +x "$HOME/.local/bin/codegraph"
      printf '%s\n' '{"env":{"ONE":"1","TWO":"2"},"hooks":{"PreToolUse":[{"matcher":"Read|Bash","hooks":[{"type":"command","command":"repo-hook"}]}]},"permissions":{"allow":["Read","Grep"],"deny":["Write"]}}' > "$HOME/dotfiles/claude/settings.json"
      ;;
    "dot-setup-computer: "*)
      dot-setup-claude() { echo "dot-setup-claude" >> "$calls"; }
      dot-setup-vscode() { echo "dot-setup-vscode" >> "$calls"; }
      ;;
  esac
}

@test "profile.sh: loads in zsh without errors" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1" 2>&1 && echo loaded' _ "$profile"
  [ "$output" = "loaded" ]
}

@test "dot-view: opens the dotfiles repo in VS Code" {
  shopt -s expand_aliases
  eval dot-view
  run cat "$calls"
  [ "$output" = "code $HOME/dotfiles" ]
}

@test "dot-view: is an alias for code ~/dotfiles" {
  run alias dot-view
  [ "$output" = "alias dot-view='code ~/dotfiles'" ]
}

@test "dot-view: is an alias for code ~/dotfiles in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; print -r -- "${aliases[dot-view]}"' _ "$profile"
  [ "$output" = "code ~/dotfiles" ]
}

@test "dot-commit: prints the usage when no message is given" {
  run dot-commit
  [ "$output" = 'Usage: dot-commit "message"' ]
}

@test "dot-commit: returns 1 when no message is given" {
  run dot-commit
  [ "$status" -eq 1 ]
}

@test "dot-commit: runs no git command when no message is given" {
  run dot-commit
  [ ! -e "$calls" ]
}

@test "dot-commit: prints the usage when the message is empty" {
  run dot-commit ""
  [ "$output" = 'Usage: dot-commit "message"' ]
}

@test "dot-commit: returns 1 when the message is empty" {
  run dot-commit ""
  [ "$status" -eq 1 ]
}

@test "dot-commit: runs no git command when the message is empty" {
  run dot-commit ""
  [ ! -e "$calls" ]
}

@test "dot-commit: runs git pull first" {
  run dot-commit "message"
  run head -n 1 "$calls"
  [ "$output" = "git pull" ]
}

@test "dot-commit: prints Git pull failed. Aborting. when git pull fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != pull ]; }
  run dot-commit "message"
  [ "${lines[1]}" = "Git pull failed. Aborting." ]
}

@test "dot-commit: returns 1 when git pull fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != pull ]; }
  run dot-commit "message"
  [ "$status" -eq 1 ]
}

@test "dot-commit: does not stage when git pull fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != pull ]; }
  run dot-commit "message"
  run grep -c "^git add" "$calls"
  [ "$output" = "0" ]
}

@test "dot-commit: does not commit when git pull fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != pull ]; }
  run dot-commit "message"
  run grep -c "^git commit" "$calls"
  [ "$output" = "0" ]
}

@test "dot-commit: does not push when git pull fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != pull ]; }
  run dot-commit "message"
  run grep -c "^git push" "$calls"
  [ "$output" = "0" ]
}

@test "dot-commit: runs git add . after the pull" {
  run dot-commit "message"
  run head -n 2 "$calls"
  [ "$output" = "$(printf 'git pull\ngit add .')" ]
}

@test "dot-commit: runs git commit -m with the message after staging" {
  run dot-commit "message"
  run sed -n '2,3p' "$calls"
  [ "$output" = "$(printf 'git add .\ngit commit -m message')" ]
}

@test "dot-commit: passes a message containing spaces and quotes to git commit unchanged" {
  git() { if [ "$1" = commit ]; then printf '%s\n' "$3" >> "$calls"; fi; }
  run dot-commit "fix the \"quoted\"  bug's   spacing"
  run cat "$calls"
  [ "$output" = "fix the \"quoted\"  bug's   spacing" ]
}

@test "dot-commit: prints Git commit failed or nothing to commit. Aborting. when git commit fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != commit ]; }
  run dot-commit "message"
  [ "${lines[3]}" = "Git commit failed or nothing to commit. Aborting." ]
}

@test "dot-commit: returns 1 when git commit fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != commit ]; }
  run dot-commit "message"
  [ "$status" -eq 1 ]
}

@test "dot-commit: does not push when git commit fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != commit ]; }
  run dot-commit "message"
  run grep -c "^git push" "$calls"
  [ "$output" = "0" ]
}

@test "dot-commit: runs git push after the commit" {
  run dot-commit "message"
  run sed -n '3,4p' "$calls"
  [ "$output" = "$(printf 'git commit -m message\ngit push')" ]
}

@test "dot-commit: prints the four step messages in order, with the message in the commit step" {
  run dot-commit "my change"
  [ "$output" = "$(printf '%s\n' "-> Pulling latest changes..." "-> Staging all changes..." "-> Committing with message: 'my change'..." "-> Pushing to remote...")" ]
}

@test "dot-commit: runs git pull, git add ., git commit and git push in order in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; git() { echo "git $*" >> "$calls"; }; dot-commit "message"' _ "$profile" "$calls"
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "git pull" "git add ." "git commit -m message" "git push")" ]
}

@test "dot-help: prints the expected list" {
  run dot-help
  [ "$output" = "$help_list" ]
}

@test "dot-help: prints the same text as profile.ps1" {
  run dot-help
  [ "$output" = "$(sed -n '/^    Write-Host @"$/,/^"@$/p' "$BATS_TEST_DIRNAME/../profile.ps1" | sed '1d;$d')" ]
}

@test "dot-help: lists every command defined in the profile" {
  run dot-help
  missing=0
  while IFS= read -r name; do
    printf '%s\n' "$output" | grep -q "^$name " || missing=$((missing + 1))
  done < <(sed -n -e 's/^\([a-z-]*\)() {$/\1/p' -e 's/^alias \([a-z-]*\)=.*/\1/p' "$profile")
  [ "$missing" -eq 0 ]
}

@test "dot-help: lists only commands that are defined in the profile" {
  defined="$(sed -n -e 's/^\([a-z-]*\)() {$/\1/p' -e 's/^alias \([a-z-]*\)=.*/\1/p' "$profile")"
  run dot-help
  extra=0
  while IFS= read -r line; do
    printf '%s\n' "$defined" | grep -qx "${line%% *}" || extra=$((extra + 1))
  done <<< "$output"
  [ "$extra" -eq 0 ]
}

@test "dot-help: prints the expected list in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; dot-help' _ "$profile"
  [ "$output" = "$help_list" ]
}

@test "dot-new-python: prints the usage when no name is given" {
  run dot-new-python
  [ "$output" = "Usage: dot-new-python <name>" ]
}

@test "dot-new-python: returns 1 when no name is given" {
  run dot-new-python
  [ "$status" -eq 1 ]
}

@test "dot-new-python: runs no command when no name is given" {
  run dot-new-python
  [ ! -e "$calls" ]
}

@test "dot-new-python: runs uv init with the name" {
  dot-new-python demo
  run head -n 1 "$calls"
  [ "$output" = "uv init demo" ]
}

@test "dot-new-python: returns 1 when uv init fails" {
  uv() { echo "uv $*" >> "$calls"; mkdir "$2"; return 1; }
  run dot-new-python demo
  [ "$status" -eq 1 ]
}

@test "dot-new-python: does not move into the folder when uv init fails" {
  uv() { echo "uv $*" >> "$calls"; mkdir "$2"; return 1; }
  dot-new-python demo || true
  [ "$PWD" = "$work" ]
}

@test "dot-new-python: does not run git init when uv init fails" {
  uv() { echo "uv $*" >> "$calls"; mkdir "$2"; return 1; }
  run dot-new-python demo
  run grep -c "^git" "$calls"
  [ "$output" = "0" ]
}

@test "dot-new-python: does not copy anything when uv init fails" {
  uv() { echo "uv $*" >> "$calls"; mkdir "$2"; return 1; }
  run dot-new-python demo
  [ -z "$(find "$work" -type f)" ]
}

@test "dot-new-python: does not install anything when uv init fails" {
  uv() { echo "uv $*" >> "$calls"; mkdir "$2"; return 1; }
  run dot-new-python demo
  run grep -c "^uv add" "$calls"
  [ "$output" = "0" ]
}

@test "dot-new-python: moves into the new folder" {
  dot-new-python demo
  [ "$PWD" = "$work/demo" ]
}

@test "dot-new-python: returns 1 when it can't move into the new folder" {
  uv() { echo "uv $*" >> "$calls"; }
  run dot-new-python demo
  [ "$status" -eq 1 ]
}

@test "dot-new-python: does not run git init when it can't move into the new folder" {
  uv() { echo "uv $*" >> "$calls"; }
  run dot-new-python demo
  run grep -c "^git" "$calls"
  [ "$output" = "0" ]
}

@test "dot-new-python: does not copy anything when it can't move into the new folder" {
  uv() { echo "uv $*" >> "$calls"; }
  run dot-new-python demo
  [ -z "$(ls -A "$work")" ]
}

@test "dot-new-python: runs git init inside the new folder" {
  git() { echo "$PWD: git $*" >> "$calls"; }
  dot-new-python demo
  run sed -n 2p "$calls"
  [ "$output" = "$work/demo: git init" ]
}

@test "dot-new-python: copies every file in templates/common/files, including hidden files" {
  dot-new-python demo
  [ -z "$(diff -r "$HOME/dotfiles/templates/common/files" "$work/demo" 2>&1 | grep -v "^Only in $work/demo")" ]
}

@test "dot-new-python: copies nested folders from templates/common/files" {
  mkdir -p "$HOME/dotfiles/templates/common/files/some/folder"
  echo "marker" > "$HOME/dotfiles/templates/common/files/some/folder/marker.txt"
  dot-new-python demo
  [ -f "$work/demo/some/folder/marker.txt" ]
}

@test "dot-new-python: reads the templates from ~/dotfiles" {
  echo "marker" > "$HOME/dotfiles/templates/common/files/marker.txt"
  dot-new-python demo
  [ -f "$work/demo/marker.txt" ]
}

@test "dot-new-python: finds the templates when run from any folder" {
  mkdir -p "$work/some/other/folder"
  cd "$work/some/other/folder"
  dot-new-python demo
  [ -f "$work/some/other/folder/demo/.gitignore" ]
}

@test "dot-new-python: copies every file in templates/python/files, including hidden files and nested folders" {
  dot-new-python demo
  [ -z "$(diff -r "$HOME/dotfiles/templates/python/files" "$work/demo" 2>&1 | grep -v "^Only in $work/demo")" ]
}

@test "dot-new-python: lets a python template file replace a common template file with the same name" {
  echo "python version" > "$HOME/dotfiles/templates/python/files/.gitignore"
  dot-new-python demo
  [ "$(cat "$work/demo/.gitignore")" = "python version" ]
}

@test "dot-new-python: appends templates/python/pyproject.append.toml to the end of pyproject.toml" {
  append="$HOME/dotfiles/templates/python/pyproject.append.toml"
  dot-new-python demo
  [ "$(tail -c "$(($(wc -c < "$append")))" "$work/demo/pyproject.toml")" = "$(cat "$append")" ]
}

@test "dot-new-python: keeps the existing content of pyproject.toml when appending" {
  dot-new-python demo
  [ "$(head -n 2 "$work/demo/pyproject.toml")" = "$(printf '[project]\nname = "demo"')" ]
}

@test "dot-new-python: runs uv add --dev ruff ty pytest pytest-mock pytest-cov inside the new folder" {
  uv() {
    if [ "$1" = init ]; then mkdir "$2" && touch "$2/pyproject.toml"; fi
    if [ "$1" = add ]; then echo "$PWD: uv $*" >> "$calls"; fi
  }
  git() { :; }
  dot-new-python demo
  run cat "$calls"
  [ "$output" = "$work/demo: uv add --dev ruff ty pytest pytest-mock pytest-cov" ]
}

@test "dot-new-python: handles a name containing spaces" {
  dot-new-python "my project"
  [ -f "$work/my project/.gitignore" ]
}

@test "dot-new-python: prints the step messages in order" {
  run dot-new-python demo
  [ "$output" = "$(printf '%s\n' "-> Running uv init demo..." "-> Moving into demo..." "-> Running git init..." "-> Copying template files..." "-> Adding tool config to pyproject.toml..." "-> Installing dev dependencies...")" ]
}

@test "dot-new-python: runs uv init, git init and uv add in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; uv() { echo "uv $*" >> "$calls"; if [ "$1" = init ]; then mkdir "$2" && touch "$2/pyproject.toml"; fi; }; git() { echo "git $*" >> "$calls"; }; dot-new-python demo' _ "$profile" "$calls"
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "uv init demo" "git init" "uv add --dev ruff ty pytest pytest-mock pytest-cov")" ]
}

@test "dot-new-python: copies templates/common/files in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; uv() { if [ "$1" = init ]; then mkdir "$2" && touch "$2/pyproject.toml"; fi; }; git() { :; }; dot-new-python demo' _ "$profile"
  [ -z "$(diff -r "$HOME/dotfiles/templates/common/files" "$work/demo" 2>&1 | grep -v "^Only in $work/demo")" ]
}

@test "dot-new-python: copies templates/python/files in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; uv() { if [ "$1" = init ]; then mkdir "$2" && touch "$2/pyproject.toml"; fi; }; git() { :; }; dot-new-python demo' _ "$profile"
  [ -z "$(diff -r "$HOME/dotfiles/templates/python/files" "$work/demo" 2>&1 | grep -v "^Only in $work/demo")" ]
}

@test "dot-new-shell: prints the usage when no name is given" {
  run dot-new-shell
  [ "$output" = "Usage: dot-new-shell <name>" ]
}

@test "dot-new-shell: returns 1 when no name is given" {
  run dot-new-shell
  [ "$status" -eq 1 ]
}

@test "dot-new-shell: creates nothing when no name is given" {
  run dot-new-shell
  [ -z "$(ls -A "$work")" ]
}

@test "dot-new-shell: creates the folder" {
  dot-new-shell demo
  [ -d "$work/demo" ]
}

@test "dot-new-shell: returns 1 when the folder already exists" {
  mkdir demo
  run dot-new-shell demo
  [ "$status" -eq 1 ]
}

@test "dot-new-shell: does not run git init when the folder already exists" {
  mkdir demo
  run dot-new-shell demo
  [ ! -e "$calls" ]
}

@test "dot-new-shell: does not copy anything when the folder already exists" {
  mkdir demo
  run dot-new-shell demo
  [ -z "$(ls -A "$work/demo")" ]
}

@test "dot-new-shell: moves into the new folder" {
  dot-new-shell demo
  [ "$PWD" = "$work/demo" ]
}

@test "dot-new-shell: returns 1 when it can't move into the new folder" {
  mkdir() { :; }
  run dot-new-shell demo
  [ "$status" -eq 1 ]
}

@test "dot-new-shell: does not run git init when it can't move into the new folder" {
  mkdir() { :; }
  run dot-new-shell demo
  [ ! -e "$calls" ]
}

@test "dot-new-shell: does not copy anything when it can't move into the new folder" {
  mkdir() { :; }
  run dot-new-shell demo
  [ -z "$(ls -A "$work")" ]
}

@test "dot-new-shell: runs git init inside the new folder" {
  git() { echo "$PWD: git $*" >> "$calls"; }
  dot-new-shell demo
  run cat "$calls"
  [ "$output" = "$work/demo: git init" ]
}

@test "dot-new-shell: copies every file in templates/common/files, including hidden files" {
  dot-new-shell demo
  [ -z "$(diff -r "$HOME/dotfiles/templates/common/files" "$work/demo" 2>&1 | grep -v "^Only in $work/demo")" ]
}

@test "dot-new-shell: copies nested folders from templates/common/files" {
  mkdir -p "$HOME/dotfiles/templates/common/files/some/folder"
  echo "marker" > "$HOME/dotfiles/templates/common/files/some/folder/marker.txt"
  dot-new-shell demo
  [ -f "$work/demo/some/folder/marker.txt" ]
}

@test "dot-new-shell: reads the templates from ~/dotfiles" {
  echo "marker" > "$HOME/dotfiles/templates/common/files/marker.txt"
  dot-new-shell demo
  [ -f "$work/demo/marker.txt" ]
}

@test "dot-new-shell: finds the templates when run from any folder" {
  mkdir -p "$work/some/other/folder"
  cd "$work/some/other/folder"
  dot-new-shell demo
  [ -f "$work/some/other/folder/demo/.gitignore" ]
}

@test "dot-new-shell: handles a name containing spaces" {
  dot-new-shell "my project"
  [ -f "$work/my project/.gitignore" ]
}

@test "dot-new-shell: handles a name containing square brackets" {
  dot-new-shell "[demo]"
  [ -f "$work/[demo]/.gitignore" ]
}

@test "dot-new-shell: prints the step messages in order" {
  run dot-new-shell demo
  [ "$output" = "$(printf '%s\n' "-> Creating folder demo..." "-> Moving into demo..." "-> Running git init..." "-> Copying template files...")" ]
}

@test "dot-new-shell: creates the folder and runs git init inside it in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; git() { echo "$PWD: git $*" >> "$calls"; }; dot-new-shell demo' _ "$profile" "$calls"
  run cat "$calls"
  [ "$output" = "$work/demo: git init" ]
}

@test "dot-new-shell: copies templates/common/files in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; git() { :; }; dot-new-shell demo' _ "$profile"
  [ -z "$(diff -r "$HOME/dotfiles/templates/common/files" "$work/demo" 2>&1 | grep -v "^Only in $work/demo")" ]
}

@test "dot-publish-repo: names the repo after the current folder" {
  git() { :; }
  gh() { echo "$3" >> "$calls"; }
  dot-publish-repo
  run cat "$calls"
  [ "$output" = "work" ]
}

@test "dot-publish-repo: passes a folder name containing spaces as one argument" {
  git() { :; }
  gh() { echo "$3" >> "$calls"; }
  mkdir "my repo"
  cd "my repo"
  dot-publish-repo
  run cat "$calls"
  [ "$output" = "my repo" ]
}

@test "dot-publish-repo: keeps the letter case of the folder name" {
  git() { :; }
  gh() { echo "$3" >> "$calls"; }
  mkdir "MyRepo"
  cd "MyRepo"
  dot-publish-repo
  run cat "$calls"
  [ "$output" = "MyRepo" ]
}

@test "dot-publish-repo: creates a private repo by default" {
  git() { :; }
  dot-publish-repo
  run cat "$calls"
  [ "$output" = "gh repo create work --source=. --private --push" ]
}

@test "dot-publish-repo: creates a private repo when given any other argument" {
  git() { :; }
  dot-publish-repo -private
  run cat "$calls"
  [ "$output" = "gh repo create work --source=. --private --push" ]
}

@test "dot-publish-repo: runs git init first, in the current folder" {
  git() { echo "$PWD: git $*" >> "$calls"; }
  dot-publish-repo
  run head -n 1 "$calls"
  [ "$output" = "$work: git init" ]
}

@test "dot-publish-repo: checks for an existing commit with git rev-parse --verify --quiet HEAD after git init" {
  dot-publish-repo
  run sed -n '1,2p' "$calls"
  [ "$output" = "$(printf 'git init\ngit rev-parse --verify --quiet HEAD')" ]
}

@test "dot-publish-repo: does not print the commit hash when the repo already has commits" {
  git() { if [ "$1" = rev-parse ]; then echo abc123; fi; }
  run dot-publish-repo
  run grep -c "abc123" <<< "$output"
  [ "$output" = "0" ]
}

@test "dot-publish-repo: does not make an initial commit when the repo already has commits" {
  dot-publish-repo
  run grep -c "^git \(add\|commit\)" "$calls"
  [ "$output" = "0" ]
}

@test "dot-publish-repo: runs git add . then git commit -m \"Initial commit.\" when the repo has no commits" {
  git() { echo "git $*" >> "$calls"; [ "$1" != rev-parse ]; }
  dot-publish-repo
  run sed -n '3,4p' "$calls"
  [ "$output" = "$(printf 'git add .\ngit commit -m Initial commit.')" ]
}

@test "dot-publish-repo: passes Initial commit. to git commit as one argument" {
  git() { if [ "$1" = commit ]; then printf '%s\n' "$3" >> "$calls"; fi; [ "$1" != rev-parse ]; }
  dot-publish-repo
  run head -n 1 "$calls"
  [ "$output" = "Initial commit." ]
}

@test "dot-publish-repo: prints Git commit failed. Aborting. when the initial commit fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != rev-parse ] && [ "$1" != commit ]; }
  run dot-publish-repo
  [ "${lines[2]}" = "Git commit failed. Aborting." ]
}

@test "dot-publish-repo: returns 1 when the initial commit fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != rev-parse ] && [ "$1" != commit ]; }
  run dot-publish-repo
  [ "$status" -eq 1 ]
}

@test "dot-publish-repo: does not add a LICENSE when the initial commit fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != rev-parse ] && [ "$1" != commit ]; }
  run dot-publish-repo -public
  [ ! -e "$work/LICENSE" ]
}

@test "dot-publish-repo: does not create the repo when the initial commit fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != rev-parse ] && [ "$1" != commit ]; }
  run dot-publish-repo
  run grep -c "^gh" "$calls"
  [ "$output" = "0" ]
}

@test "dot-publish-repo: makes the initial commit before adding the licence when public, there is no LICENSE and the repo has no commits" {
  git() { echo "git $*" >> "$calls"; [ "$1" != rev-parse ]; }
  dot-publish-repo -public
  run sed -n '4,5p' "$calls"
  [ "$output" = "$(printf 'git commit -m Initial commit.\ngit add LICENSE')" ]
}

@test "dot-publish-repo: does not add a LICENSE when private" {
  dot-publish-repo
  [ ! -e "$work/LICENSE" ]
}

@test "dot-publish-repo: copies the licence template from ~/dotfiles when public and there is no LICENSE" {
  echo "marker" > "$HOME/dotfiles/templates/public/LICENSE"
  dot-publish-repo -public
  [ "$(cat "$work/LICENSE")" = "marker" ]
}

@test "dot-publish-repo: replaces [year] with the current year and keeps the rest of the template unchanged" {
  printf 'MIT License\n\nCopyright (c) [year] Someone\n\nLast line\n' > "$HOME/dotfiles/templates/public/LICENSE"
  date() { if [ "$*" = "+%Y" ]; then echo 2031; else command date "$@"; fi; }
  dot-publish-repo -public
  printf 'MIT License\n\nCopyright (c) 2031 Someone\n\nLast line\n' > "$BATS_TEST_TMPDIR/expected"
  run cmp "$BATS_TEST_TMPDIR/expected" "$work/LICENSE"
  [ "$status" -eq 0 ]
}

@test "dot-publish-repo: leaves no [year] placeholder in the copied licence" {
  dot-publish-repo -public
  run grep -c '\[year\]' "$work/LICENSE"
  [ "$output" = "0" ]
}

@test "dot-publish-repo: copies the repo's own MIT licence apart from the copyright line" {
  dot-publish-repo -public
  [ -z "$(diff <(grep -v '^Copyright' "$BATS_TEST_DIRNAME/../LICENSE") <(grep -v '^Copyright' "$work/LICENSE"))" ]
}

@test "dot-publish-repo: returns 1 when the licence template can't be read" {
  rm "$HOME/dotfiles/templates/public/LICENSE"
  run dot-publish-repo -public
  [ "$status" -eq 1 ]
}

@test "dot-publish-repo: does not create a LICENSE when the licence template can't be read" {
  rm "$HOME/dotfiles/templates/public/LICENSE"
  run dot-publish-repo -public
  [ ! -e "$work/LICENSE" ]
}

@test "dot-publish-repo: does not stage, commit or create the repo when the licence template can't be read" {
  rm "$HOME/dotfiles/templates/public/LICENSE"
  run dot-publish-repo -public
  run cat "$calls"
  [ "$output" = "$(printf 'git init\ngit rev-parse --verify --quiet HEAD')" ]
}

@test "dot-publish-repo: runs git add LICENSE after the commit check when public and there is no LICENSE" {
  dot-publish-repo -public
  run sed -n '2,3p' "$calls"
  [ "$output" = "$(printf 'git rev-parse --verify --quiet HEAD\ngit add LICENSE')" ]
}

@test "dot-publish-repo: runs git commit -m \"Add MIT licence\" -- LICENSE after staging" {
  dot-publish-repo -public
  run sed -n '3,4p' "$calls"
  [ "$output" = "$(printf 'git add LICENSE\ngit commit -m Add MIT licence -- LICENSE')" ]
}

@test "dot-publish-repo: passes Add MIT licence to git commit as one argument" {
  git() { if [ "$1" = commit ]; then printf '%s\n' "$3" >> "$calls"; fi; }
  dot-publish-repo -public
  run head -n 1 "$calls"
  [ "$output" = "Add MIT licence" ]
}

@test "dot-publish-repo: prints Git commit failed. Aborting. when git commit fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != commit ]; }
  run dot-publish-repo -public
  [ "${lines[3]}" = "Git commit failed. Aborting." ]
}

@test "dot-publish-repo: returns 1 when git commit fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != commit ]; }
  run dot-publish-repo -public
  [ "$status" -eq 1 ]
}

@test "dot-publish-repo: does not create the repo when git commit fails" {
  git() { echo "git $*" >> "$calls"; [ "$1" != commit ]; }
  run dot-publish-repo -public
  run grep -c "^gh" "$calls"
  [ "$output" = "0" ]
}

@test "dot-publish-repo: creates a public repo with -public after committing the licence" {
  dot-publish-repo -public
  run sed -n '4,5p' "$calls"
  [ "$output" = "$(printf 'git commit -m Add MIT licence -- LICENSE\ngh repo create work --source=. --public --push')" ]
}

@test "dot-publish-repo: leaves an existing LICENSE unchanged when public" {
  echo "my own licence" > LICENSE
  dot-publish-repo -public
  [ "$(cat "$work/LICENSE")" = "my own licence" ]
}

@test "dot-publish-repo: only runs git init, the commit check and gh repo create when public and a LICENSE already exists" {
  echo "my own licence" > LICENSE
  dot-publish-repo -public
  run cat "$calls"
  [ "$output" = "$(printf 'git init\ngit rev-parse --verify --quiet HEAD\ngh repo create work --source=. --public --push')" ]
}

@test "dot-publish-repo: prints the git init and private messages by default" {
  run dot-publish-repo
  [ "$output" = "$(printf '%s\n' "-> Running git init..." "-> Creating private GitHub repo 'work' and pushing to it...")" ]
}

@test "dot-publish-repo: prints the git init, initial commit and private messages in order when the repo has no commits" {
  git() { echo "git $*" >> "$calls"; [ "$1" != rev-parse ]; }
  run dot-publish-repo
  [ "$output" = "$(printf '%s\n' "-> Running git init..." "-> Making the initial commit..." "-> Creating private GitHub repo 'work' and pushing to it...")" ]
}

@test "dot-publish-repo: prints the git init, licence, commit and public messages in order when public and there is no LICENSE" {
  run dot-publish-repo -public
  [ "$output" = "$(printf '%s\n' "-> Running git init..." "-> Adding the MIT licence..." "-> Committing the licence..." "-> Creating public GitHub repo 'work' and pushing to it...")" ]
}

@test "dot-publish-repo: prints the git init and public messages when a LICENSE already exists" {
  echo "my own licence" > LICENSE
  run dot-publish-repo -public
  [ "$output" = "$(printf '%s\n' "-> Running git init..." "-> Creating public GitHub repo 'work' and pushing to it...")" ]
}

@test "dot-publish-repo: runs git init, checks for a commit and creates a private repo by default in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; git() { echo "git $*" >> "$calls"; }; gh() { echo "gh $*" >> "$calls"; }; dot-publish-repo' _ "$profile" "$calls"
  run cat "$calls"
  [ "$output" = "$(printf 'git init\ngit rev-parse --verify --quiet HEAD\ngh repo create work --source=. --private --push')" ]
}

@test "dot-publish-repo: makes the initial commit when the repo has no commits in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; git() { echo "git $*" >> "$calls"; [ "$1" != rev-parse ]; }; gh() { echo "gh $*" >> "$calls"; }; dot-publish-repo' _ "$profile" "$calls"
  run cat "$calls"
  [ "$output" = "$(printf 'git init\ngit rev-parse --verify --quiet HEAD\ngit add .\ngit commit -m Initial commit.\ngh repo create work --source=. --private --push')" ]
}

@test "dot-publish-repo: commits the licence and creates a public repo with -public in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; git() { echo "git $*" >> "$calls"; }; gh() { echo "gh $*" >> "$calls"; }; dot-publish-repo -public' _ "$profile" "$calls"
  run cat "$calls"
  [ "$output" = "$(printf 'git init\ngit rev-parse --verify --quiet HEAD\ngit add LICENSE\ngit commit -m Add MIT licence -- LICENSE\ngh repo create work --source=. --public --push')" ]
}

@test "dot-publish-repo: copies the licence template and fills in the current year with -public in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  printf 'MIT License\n\nCopyright (c) [year] Someone\n\nLast line\n' > "$HOME/dotfiles/templates/public/LICENSE"
  run zsh -c 'source "$1"; git() { :; }; gh() { :; }; dot-publish-repo -public' _ "$profile"
  printf 'MIT License\n\nCopyright (c) %s Someone\n\nLast line\n' "$(date +%Y)" > "$BATS_TEST_TMPDIR/expected"
  run cmp "$BATS_TEST_TMPDIR/expected" "$work/LICENSE"
  [ "$status" -eq 0 ]
}

@test "dot-python-check: runs uv run pytest --cov first" {
  run dot-python-check
  run sed -n 1p "$calls"
  [ "$output" = "uv run pytest --cov" ]
}

@test "dot-python-check: runs uv run ty check second" {
  run dot-python-check
  run sed -n 2p "$calls"
  [ "$output" = "uv run ty check" ]
}

@test "dot-python-check: runs uv run ruff check third" {
  run dot-python-check
  run sed -n 3p "$calls"
  [ "$output" = "uv run ruff check" ]
}

@test "dot-python-check: runs uv run ruff format --check fourth" {
  run dot-python-check
  run sed -n 4p "$calls"
  [ "$output" = "uv run ruff format --check" ]
}

@test "dot-python-check: still runs ty, ruff check and ruff format check when pytest fails" {
  uv() { echo "uv $*" >> "$calls"; [ "$2" != pytest ]; }
  run dot-python-check
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "uv run pytest --cov" "uv run ty check" "uv run ruff check" "uv run ruff format --check")" ]
}

@test "dot-python-check: still runs ruff check and ruff format check when ty fails" {
  uv() { echo "uv $*" >> "$calls"; [ "$2" != ty ]; }
  run dot-python-check
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "uv run pytest --cov" "uv run ty check" "uv run ruff check" "uv run ruff format --check")" ]
}

@test "dot-python-check: still runs ruff format check when ruff check fails" {
  uv() { echo "uv $*" >> "$calls"; [ "$*" != "run ruff check" ]; }
  run dot-python-check
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "uv run pytest --cov" "uv run ty check" "uv run ruff check" "uv run ruff format --check")" ]
}

@test "dot-python-check: prints the four step messages in order" {
  run dot-python-check
  [ "$output" = "$(printf '%s\n' "-> Running pytest with coverage..." "-> Running ty check..." "-> Running ruff check..." "-> Running ruff format check...")" ]
}

@test "dot-python-check: runs the four checks in order in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; uv() { echo "uv $*" >> "$calls"; }; dot-python-check' _ "$profile" "$calls"
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "uv run pytest --cov" "uv run ty check" "uv run ruff check" "uv run ruff format --check")" ]
}

@test "dot-setup-claude: creates ~/.claude/agents when it doesn't exist" {
  dot-setup-claude
  [ -d "$HOME/.claude/agents" ]
}

@test "dot-setup-claude: creates ~/.claude/skills when it doesn't exist" {
  dot-setup-claude
  [ -d "$HOME/.claude/skills" ]
}

@test "dot-setup-claude: creates ~/.claude/hooks when it doesn't exist" {
  dot-setup-claude
  [ -d "$HOME/.claude/hooks" ]
}

@test "dot-setup-claude: creates ~/.claude/scripts when it doesn't exist" {
  dot-setup-claude
  [ -d "$HOME/.claude/scripts" ]
}

@test "dot-setup-claude: creates ~/.claude/review_history when it doesn't exist" {
  dot-setup-claude
  [ -d "$HOME/.claude/review_history" ]
}

@test "dot-setup-claude: copies every file in claude/agents, including nested folders" {
  dot-setup-claude
  [ -z "$(diff -r "$BATS_TEST_DIRNAME/../claude/agents" "$HOME/.claude/agents" 2>&1)" ]
}

@test "dot-setup-claude: copies every file in claude/skills, including nested folders" {
  dot-setup-claude
  [ -z "$(diff -r "$BATS_TEST_DIRNAME/../claude/skills" "$HOME/.claude/skills" 2>&1)" ]
}

@test "dot-setup-claude: copies every file in claude/hooks, including nested folders" {
  dot-setup-claude
  [ -z "$(diff -r "$BATS_TEST_DIRNAME/../claude/hooks" "$HOME/.claude/hooks" 2>&1)" ]
}

@test "dot-setup-claude: copies every file in claude/scripts, including nested folders" {
  dot-setup-claude
  [ -z "$(diff -r "$BATS_TEST_DIRNAME/../claude/scripts" "$HOME/.claude/scripts" 2>&1)" ]
}

@test "dot-setup-claude: copies every file in claude/review_history, including nested folders" {
  dot-setup-claude
  [ -z "$(diff -r "$BATS_TEST_DIRNAME/../claude/review_history" "$HOME/.claude/review_history" 2>&1)" ]
}

@test "dot-setup-claude: reads the files from ~/dotfiles" {
  echo "marker" > "$HOME/dotfiles/claude/agents/marker.md"
  dot-setup-claude
  [ -f "$HOME/.claude/agents/marker.md" ]
}

@test "dot-setup-claude: overwrites agents/developer.md when it already exists" {
  mkdir -p "$(dirname "$HOME/.claude/agents/developer.md")"
  echo "old" > "$HOME/.claude/agents/developer.md"
  dot-setup-claude
  run cmp "$BATS_TEST_DIRNAME/../claude/agents/developer.md" "$HOME/.claude/agents/developer.md"
  [ "$status" -eq 0 ]
}

@test "dot-setup-claude: overwrites skills/documentation-writing/SKILL.md when it already exists" {
  mkdir -p "$(dirname "$HOME/.claude/skills/documentation-writing/SKILL.md")"
  echo "old" > "$HOME/.claude/skills/documentation-writing/SKILL.md"
  dot-setup-claude
  run cmp "$BATS_TEST_DIRNAME/../claude/skills/documentation-writing/SKILL.md" "$HOME/.claude/skills/documentation-writing/SKILL.md"
  [ "$status" -eq 0 ]
}

@test "dot-setup-claude: overwrites hooks/block-env-files.py when it already exists" {
  mkdir -p "$(dirname "$HOME/.claude/hooks/block-env-files.py")"
  echo "old" > "$HOME/.claude/hooks/block-env-files.py"
  dot-setup-claude
  run cmp "$BATS_TEST_DIRNAME/../claude/hooks/block-env-files.py" "$HOME/.claude/hooks/block-env-files.py"
  [ "$status" -eq 0 ]
}

@test "dot-setup-claude: overwrites scripts/run_breaks.py when it already exists" {
  mkdir -p "$(dirname "$HOME/.claude/scripts/run_breaks.py")"
  echo "old" > "$HOME/.claude/scripts/run_breaks.py"
  dot-setup-claude
  run cmp "$BATS_TEST_DIRNAME/../claude/scripts/run_breaks.py" "$HOME/.claude/scripts/run_breaks.py"
  [ "$status" -eq 0 ]
}

@test "dot-setup-claude: overwrites review_history/review_doc.md when it already exists" {
  mkdir -p "$(dirname "$HOME/.claude/review_history/review_doc.md")"
  echo "old" > "$HOME/.claude/review_history/review_doc.md"
  dot-setup-claude
  run cmp "$BATS_TEST_DIRNAME/../claude/review_history/review_doc.md" "$HOME/.claude/review_history/review_doc.md"
  [ "$status" -eq 0 ]
}

@test "dot-setup-claude: keeps agents/mine.md, which is not in the repo" {
  mkdir -p "$(dirname "$HOME/.claude/agents/mine.md")"
  echo "mine" > "$HOME/.claude/agents/mine.md"
  dot-setup-claude
  [ "$(cat "$HOME/.claude/agents/mine.md")" = "mine" ]
}

@test "dot-setup-claude: keeps skills/synced/mine/SKILL.md, which is not in the repo" {
  mkdir -p "$(dirname "$HOME/.claude/skills/synced/mine/SKILL.md")"
  echo "mine" > "$HOME/.claude/skills/synced/mine/SKILL.md"
  dot-setup-claude
  [ "$(cat "$HOME/.claude/skills/synced/mine/SKILL.md")" = "mine" ]
}

@test "dot-setup-claude: keeps skills/documentation-writing/mine.md, which is not in the repo" {
  mkdir -p "$(dirname "$HOME/.claude/skills/documentation-writing/mine.md")"
  echo "mine" > "$HOME/.claude/skills/documentation-writing/mine.md"
  dot-setup-claude
  [ "$(cat "$HOME/.claude/skills/documentation-writing/mine.md")" = "mine" ]
}

@test "dot-setup-claude: keeps hooks/mine.py, which is not in the repo" {
  mkdir -p "$(dirname "$HOME/.claude/hooks/mine.py")"
  echo "mine" > "$HOME/.claude/hooks/mine.py"
  dot-setup-claude
  [ "$(cat "$HOME/.claude/hooks/mine.py")" = "mine" ]
}

@test "dot-setup-claude: keeps scripts/mine.py, which is not in the repo" {
  mkdir -p "$(dirname "$HOME/.claude/scripts/mine.py")"
  echo "mine" > "$HOME/.claude/scripts/mine.py"
  dot-setup-claude
  [ "$(cat "$HOME/.claude/scripts/mine.py")" = "mine" ]
}

@test "dot-setup-claude: keeps review_history/mine.md, which is not in the repo" {
  mkdir -p "$(dirname "$HOME/.claude/review_history/mine.md")"
  echo "mine" > "$HOME/.claude/review_history/mine.md"
  dot-setup-claude
  [ "$(cat "$HOME/.claude/review_history/mine.md")" = "mine" ]
}

@test "dot-setup-claude: keeps CLAUDE.md, which is not in the repo" {
  mkdir -p "$(dirname "$HOME/.claude/CLAUDE.md")"
  echo "mine" > "$HOME/.claude/CLAUDE.md"
  dot-setup-claude
  [ "$(cat "$HOME/.claude/CLAUDE.md")" = "mine" ]
}

@test "dot-setup-claude: leaves the same files in the same folders when run again" {
  dot-setup-claude
  first="$(find "$HOME/.claude" -type f | sort)"
  dot-setup-claude
  [ "$(find "$HOME/.claude" -type f | sort)" = "$first" ]
}

@test "dot-setup-claude: prints Copying Claude Code agents failed. Aborting. when claude/agents can't be copied" {
  rm -r "$HOME/dotfiles/claude/agents"
  run dot-setup-claude
  [ "${lines[${#lines[@]}-1]}" = "Copying Claude Code agents failed. Aborting." ]
}

@test "dot-setup-claude: prints Copying Claude Code skills failed. Aborting. when claude/skills can't be copied" {
  rm -r "$HOME/dotfiles/claude/skills"
  run dot-setup-claude
  [ "${lines[${#lines[@]}-1]}" = "Copying Claude Code skills failed. Aborting." ]
}

@test "dot-setup-claude: prints Copying Claude Code hooks failed. Aborting. when claude/hooks can't be copied" {
  rm -r "$HOME/dotfiles/claude/hooks"
  run dot-setup-claude
  [ "${lines[${#lines[@]}-1]}" = "Copying Claude Code hooks failed. Aborting." ]
}

@test "dot-setup-claude: prints Copying Claude Code scripts failed. Aborting. when claude/scripts can't be copied" {
  rm -r "$HOME/dotfiles/claude/scripts"
  run dot-setup-claude
  [ "${lines[${#lines[@]}-1]}" = "Copying Claude Code scripts failed. Aborting." ]
}

@test "dot-setup-claude: prints Copying Claude Code review_history failed. Aborting. when claude/review_history can't be copied" {
  rm -r "$HOME/dotfiles/claude/review_history"
  run dot-setup-claude
  [ "${lines[${#lines[@]}-1]}" = "Copying Claude Code review_history failed. Aborting." ]
}

@test "dot-setup-claude: returns 1 when claude/agents can't be copied" {
  rm -r "$HOME/dotfiles/claude/agents"
  run dot-setup-claude
  [ "$status" -eq 1 ]
}

@test "dot-setup-claude: returns 1 when claude/skills can't be copied" {
  rm -r "$HOME/dotfiles/claude/skills"
  run dot-setup-claude
  [ "$status" -eq 1 ]
}

@test "dot-setup-claude: returns 1 when claude/hooks can't be copied" {
  rm -r "$HOME/dotfiles/claude/hooks"
  run dot-setup-claude
  [ "$status" -eq 1 ]
}

@test "dot-setup-claude: returns 1 when claude/scripts can't be copied" {
  rm -r "$HOME/dotfiles/claude/scripts"
  run dot-setup-claude
  [ "$status" -eq 1 ]
}

@test "dot-setup-claude: returns 1 when claude/review_history can't be copied" {
  rm -r "$HOME/dotfiles/claude/review_history"
  run dot-setup-claude
  [ "$status" -eq 1 ]
}

@test "dot-setup-claude: leaves settings.json unchanged when claude/agents can't be copied" {
  rm -r "$HOME/dotfiles/claude/agents"
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"model":"mine"}' > "$settings"
  run dot-setup-claude
  [ "$(cat "$settings")" = '{"model":"mine"}' ]
}

@test "dot-setup-claude: leaves settings.json unchanged when claude/skills can't be copied" {
  rm -r "$HOME/dotfiles/claude/skills"
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"model":"mine"}' > "$settings"
  run dot-setup-claude
  [ "$(cat "$settings")" = '{"model":"mine"}' ]
}

@test "dot-setup-claude: leaves settings.json unchanged when claude/hooks can't be copied" {
  rm -r "$HOME/dotfiles/claude/hooks"
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"model":"mine"}' > "$settings"
  run dot-setup-claude
  [ "$(cat "$settings")" = '{"model":"mine"}' ]
}

@test "dot-setup-claude: leaves settings.json unchanged when claude/scripts can't be copied" {
  rm -r "$HOME/dotfiles/claude/scripts"
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"model":"mine"}' > "$settings"
  run dot-setup-claude
  [ "$(cat "$settings")" = '{"model":"mine"}' ]
}

@test "dot-setup-claude: leaves settings.json unchanged when claude/review_history can't be copied" {
  rm -r "$HOME/dotfiles/claude/review_history"
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"model":"mine"}' > "$settings"
  run dot-setup-claude
  [ "$(cat "$settings")" = '{"model":"mine"}' ]
}

@test "dot-setup-claude: prints that the hook script is missing when it is not in place" {
  rm "$HOME/dotfiles/claude/hooks/block-env-files.py"
  run dot-setup-claude
  [ "${lines[${#lines[@]}-1]}" = "The hook script block-env-files.py is missing, so the Claude Code settings were left unchanged. Aborting." ]
}

@test "dot-setup-claude: returns 1 when the hook script is missing" {
  rm "$HOME/dotfiles/claude/hooks/block-env-files.py"
  run dot-setup-claude
  [ "$status" -eq 1 ]
}

@test "dot-setup-claude: leaves settings.json unchanged when the hook script is missing" {
  rm "$HOME/dotfiles/claude/hooks/block-env-files.py"
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"model":"mine"}' > "$settings"
  run dot-setup-claude
  [ "$(cat "$settings")" = '{"model":"mine"}' ]
}

@test "dot-setup-claude: does not create settings.json when the hook script is missing" {
  rm "$HOME/dotfiles/claude/hooks/block-env-files.py"
  run dot-setup-claude
  [ ! -e "$settings" ]
}

@test "dot-setup-claude: prints that jq is not installed when it is missing" {
  command() { if [ "$*" = "-v jq" ]; then return 1; fi; builtin command "$@"; }
  run dot-setup-claude
  [ "${lines[${#lines[@]}-1]}" = "jq is not installed, so the Claude Code settings were left unchanged. Install it, then run dot-setup-claude again." ]
}

@test "dot-setup-claude: returns 1 when jq is missing" {
  command() { if [ "$*" = "-v jq" ]; then return 1; fi; builtin command "$@"; }
  run dot-setup-claude
  [ "$status" -eq 1 ]
}

@test "dot-setup-claude: leaves settings.json unchanged when jq is missing" {
  command() { if [ "$*" = "-v jq" ]; then return 1; fi; builtin command "$@"; }
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"model":"mine"}' > "$settings"
  run dot-setup-claude
  [ "$(cat "$settings")" = '{"model":"mine"}' ]
}

@test "dot-setup-claude: does not create settings.json when jq is missing" {
  command() { if [ "$*" = "-v jq" ]; then return 1; fi; builtin command "$@"; }
  run dot-setup-claude
  [ ! -e "$settings" ]
}

@test "dot-setup-claude: still copies the hook script when jq is missing" {
  command() { if [ "$*" = "-v jq" ]; then return 1; fi; builtin command "$@"; }
  run dot-setup-claude
  [ -f "$HOME/.claude/hooks/block-env-files.py" ]
}

@test "dot-setup-claude: creates settings.json with the repo's settings when it doesn't exist" {
  cp "$BATS_TEST_DIRNAME/../claude/settings.json" "$HOME/dotfiles/claude/settings.json"
  dot-setup-claude
  [ "$(jq -c . "$settings")" = "$(jq -c . "$BATS_TEST_DIRNAME/../claude/settings.json")" ]
}

@test "dot-setup-claude: fills in the repo's settings when settings.json is an empty object" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{}' > "$settings"
  dot-setup-claude
  [ "$(jq -c . "$settings")" = '{"env":{"ONE":"1","TWO":"2"},"hooks":{"PreToolUse":[{"matcher":"Read|Bash","hooks":[{"type":"command","command":"repo-hook"}]}]},"permissions":{"allow":["Read","Grep"],"deny":["Write"]}}' ]
}

@test "dot-setup-claude: prints the merge failed message when settings.json holds broken JSON" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"model":' > "$settings"
  run dot-setup-claude
  [ "${lines[${#lines[@]}-1]}" = "$merge_failed" ]
}

@test "dot-setup-claude: prints the merge failed message when settings.json holds nothing" {
  mkdir -p "$HOME/.claude"
  : > "$settings"
  run dot-setup-claude
  [ "${lines[${#lines[@]}-1]}" = "$merge_failed" ]
}

@test "dot-setup-claude: prints the merge failed message when settings.json holds two JSON objects" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"a":1} {"b":2}' > "$settings"
  run dot-setup-claude
  [ "${lines[${#lines[@]}-1]}" = "$merge_failed" ]
}

@test "dot-setup-claude: prints the merge failed message when settings.json holds a list" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '["mine"]' > "$settings"
  run dot-setup-claude
  [ "${lines[${#lines[@]}-1]}" = "$merge_failed" ]
}

@test "dot-setup-claude: prints the merge failed message when settings.json holds a string" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '"mine"' > "$settings"
  run dot-setup-claude
  [ "${lines[${#lines[@]}-1]}" = "$merge_failed" ]
}

@test "dot-setup-claude: prints the merge failed message when settings.json holds null" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' 'null' > "$settings"
  run dot-setup-claude
  [ "${lines[${#lines[@]}-1]}" = "$merge_failed" ]
}

@test "dot-setup-claude: prints the merge failed message when settings.json holds an env setting that isn't an object" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"env":["mine"]}' > "$settings"
  run dot-setup-claude
  [ "${lines[${#lines[@]}-1]}" = "$merge_failed" ]
}

@test "dot-setup-claude: prints the merge failed message when settings.json holds a hooks setting that isn't an object" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"hooks":["mine"]}' > "$settings"
  run dot-setup-claude
  [ "${lines[${#lines[@]}-1]}" = "$merge_failed" ]
}

@test "dot-setup-claude: prints the merge failed message when settings.json holds a permissions setting that isn't an object" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"permissions":["mine"]}' > "$settings"
  run dot-setup-claude
  [ "${lines[${#lines[@]}-1]}" = "$merge_failed" ]
}

@test "dot-setup-claude: prints the merge failed message when settings.json holds a permission list that isn't a list" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"permissions":{"allow":"mine"}}' > "$settings"
  run dot-setup-claude
  [ "${lines[${#lines[@]}-1]}" = "$merge_failed" ]
}

@test "dot-setup-claude: returns 1 when settings.json holds broken JSON" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"model":' > "$settings"
  run dot-setup-claude
  [ "$status" -eq 1 ]
}

@test "dot-setup-claude: returns 1 when settings.json holds nothing" {
  mkdir -p "$HOME/.claude"
  : > "$settings"
  run dot-setup-claude
  [ "$status" -eq 1 ]
}

@test "dot-setup-claude: returns 1 when settings.json holds two JSON objects" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"a":1} {"b":2}' > "$settings"
  run dot-setup-claude
  [ "$status" -eq 1 ]
}

@test "dot-setup-claude: returns 1 when settings.json holds a list" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '["mine"]' > "$settings"
  run dot-setup-claude
  [ "$status" -eq 1 ]
}

@test "dot-setup-claude: returns 1 when settings.json holds a string" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '"mine"' > "$settings"
  run dot-setup-claude
  [ "$status" -eq 1 ]
}

@test "dot-setup-claude: returns 1 when settings.json holds null" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' 'null' > "$settings"
  run dot-setup-claude
  [ "$status" -eq 1 ]
}

@test "dot-setup-claude: returns 1 when settings.json holds an env setting that isn't an object" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"env":["mine"]}' > "$settings"
  run dot-setup-claude
  [ "$status" -eq 1 ]
}

@test "dot-setup-claude: returns 1 when settings.json holds a hooks setting that isn't an object" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"hooks":["mine"]}' > "$settings"
  run dot-setup-claude
  [ "$status" -eq 1 ]
}

@test "dot-setup-claude: returns 1 when settings.json holds a permissions setting that isn't an object" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"permissions":["mine"]}' > "$settings"
  run dot-setup-claude
  [ "$status" -eq 1 ]
}

@test "dot-setup-claude: returns 1 when settings.json holds a permission list that isn't a list" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"permissions":{"allow":"mine"}}' > "$settings"
  run dot-setup-claude
  [ "$status" -eq 1 ]
}

@test "dot-setup-claude: leaves settings.json unchanged when it holds broken JSON" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"model":' > "$settings"
  run dot-setup-claude
  [ "$(cat "$settings")" = '{"model":' ]
}

@test "dot-setup-claude: leaves settings.json unchanged when it holds nothing" {
  mkdir -p "$HOME/.claude"
  : > "$settings"
  run dot-setup-claude
  [ ! -s "$settings" ]
}

@test "dot-setup-claude: leaves settings.json unchanged when it holds two JSON objects" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"a":1} {"b":2}' > "$settings"
  run dot-setup-claude
  [ "$(cat "$settings")" = '{"a":1} {"b":2}' ]
}

@test "dot-setup-claude: leaves settings.json unchanged when it holds a list" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '["mine"]' > "$settings"
  run dot-setup-claude
  [ "$(cat "$settings")" = '["mine"]' ]
}

@test "dot-setup-claude: leaves settings.json unchanged when it holds a string" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '"mine"' > "$settings"
  run dot-setup-claude
  [ "$(cat "$settings")" = '"mine"' ]
}

@test "dot-setup-claude: leaves settings.json unchanged when it holds null" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' 'null' > "$settings"
  run dot-setup-claude
  [ "$(cat "$settings")" = 'null' ]
}

@test "dot-setup-claude: leaves settings.json unchanged when it holds an env setting that isn't an object" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"env":["mine"]}' > "$settings"
  run dot-setup-claude
  [ "$(cat "$settings")" = '{"env":["mine"]}' ]
}

@test "dot-setup-claude: leaves settings.json unchanged when it holds a hooks setting that isn't an object" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"hooks":["mine"]}' > "$settings"
  run dot-setup-claude
  [ "$(cat "$settings")" = '{"hooks":["mine"]}' ]
}

@test "dot-setup-claude: leaves settings.json unchanged when it holds a permissions setting that isn't an object" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"permissions":["mine"]}' > "$settings"
  run dot-setup-claude
  [ "$(cat "$settings")" = '{"permissions":["mine"]}' ]
}

@test "dot-setup-claude: leaves settings.json unchanged when it holds a permission list that isn't a list" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"permissions":{"allow":"mine"}}' > "$settings"
  run dot-setup-claude
  [ "$(cat "$settings")" = '{"permissions":{"allow":"mine"}}' ]
}

@test "dot-setup-claude: prints the merge failed message when the repo's settings aren't valid JSON" {
  printf '%s\n' '{"env":' > "$HOME/dotfiles/claude/settings.json"
  run dot-setup-claude
  [ "${lines[${#lines[@]}-1]}" = "$merge_failed" ]
}

@test "dot-setup-claude: returns 1 when the repo's settings aren't valid JSON" {
  printf '%s\n' '{"env":' > "$HOME/dotfiles/claude/settings.json"
  run dot-setup-claude
  [ "$status" -eq 1 ]
}

@test "dot-setup-claude: leaves settings.json unchanged when the repo's settings aren't valid JSON" {
  printf '%s\n' '{"env":' > "$HOME/dotfiles/claude/settings.json"
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"model":"mine"}' > "$settings"
  run dot-setup-claude
  [ "$(cat "$settings")" = '{"model":"mine"}' ]
}

@test "dot-setup-claude: replaces the value of an env key the repo sets and keeps the other env keys" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"env":{"MINE":"mine","ONE":"old"}}' > "$settings"
  dot-setup-claude
  [ "$(jq -c .env "$settings")" = '{"MINE":"mine","ONE":"1","TWO":"2"}' ]
}

@test "dot-setup-claude: keeps hooks for other events" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"hooks":{"UserPromptSubmit":[{"hooks":[{"type":"command","command":"mine"}]}]}}' > "$settings"
  dot-setup-claude
  [ "$(jq -c .hooks "$settings")" = '{"UserPromptSubmit":[{"hooks":[{"type":"command","command":"mine"}]}],"PreToolUse":[{"matcher":"Read|Bash","hooks":[{"type":"command","command":"repo-hook"}]}]}' ]
}

@test "dot-setup-claude: keeps other entries for the same event" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"hooks":{"PreToolUse":[{"matcher":"Edit","hooks":[{"type":"command","command":"mine"}]},{"matcher":"Write","hooks":[{"type":"prompt","prompt":"mine"}]}]}}' > "$settings"
  dot-setup-claude
  [ "$(jq -c .hooks "$settings")" = '{"PreToolUse":[{"matcher":"Edit","hooks":[{"type":"command","command":"mine"}]},{"matcher":"Write","hooks":[{"type":"prompt","prompt":"mine"}]},{"matcher":"Read|Bash","hooks":[{"type":"command","command":"repo-hook"}]}]}' ]
}

@test "dot-setup-claude: replaces an entry that runs the same command, so a changed matcher takes effect" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"hooks":{"PreToolUse":[{"matcher":"Old","hooks":[{"type":"command","command":"repo-hook"}]}]}}' > "$settings"
  dot-setup-claude
  [ "$(jq -c .hooks "$settings")" = '{"PreToolUse":[{"matcher":"Read|Bash","hooks":[{"type":"command","command":"repo-hook"}]}]}' ]
}

@test "dot-setup-claude: keeps a hook whose command differs from the repo's only in letter case" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"hooks":{"PreToolUse":[{"matcher":"Edit","hooks":[{"type":"command","command":"Repo-Hook"}]}]}}' > "$settings"
  dot-setup-claude
  [ "$(jq -c .hooks "$settings")" = '{"PreToolUse":[{"matcher":"Edit","hooks":[{"type":"command","command":"Repo-Hook"}]},{"matcher":"Read|Bash","hooks":[{"type":"command","command":"repo-hook"}]}]}' ]
}

@test "dot-setup-claude: keeps another command that shares an entry with the replaced command" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"hooks":{"PreToolUse":[{"matcher":"Old","hooks":[{"type":"command","command":"repo-hook"},{"type":"command","command":"mine"}]}]}}' > "$settings"
  dot-setup-claude
  [ "$(jq -c .hooks "$settings")" = '{"PreToolUse":[{"matcher":"Old","hooks":[{"type":"command","command":"mine"}]},{"matcher":"Read|Bash","hooks":[{"type":"command","command":"repo-hook"}]}]}' ]
}

@test "dot-setup-claude: keeps the same command registered for another event" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"hooks":{"PostToolUse":[{"hooks":[{"type":"command","command":"repo-hook"}]}]}}' > "$settings"
  dot-setup-claude
  [ "$(jq -c .hooks "$settings")" = '{"PostToolUse":[{"hooks":[{"type":"command","command":"repo-hook"}]}],"PreToolUse":[{"matcher":"Read|Bash","hooks":[{"type":"command","command":"repo-hook"}]}]}' ]
}

@test "dot-setup-claude: merges every event, entry and command in the repo's hooks" {
  printf '%s\n' '{"hooks":{"PreToolUse":[{"matcher":"A","hooks":[{"type":"command","command":"one"},{"type":"command","command":"two"}]},{"matcher":"B","hooks":[{"type":"command","command":"three"}]}],"Stop":[{"hooks":[{"type":"command","command":"four"}]}]}}' > "$HOME/dotfiles/claude/settings.json"
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"hooks":{"PreToolUse":[{"matcher":"Old","hooks":[{"type":"command","command":"two"}]},{"matcher":"Old","hooks":[{"type":"command","command":"three"}]}],"Stop":[{"hooks":[{"type":"command","command":"mine"}]}]}}' > "$settings"
  dot-setup-claude
  [ "$(jq -c .hooks "$settings")" = '{"PreToolUse":[{"matcher":"A","hooks":[{"type":"command","command":"one"},{"type":"command","command":"two"}]},{"matcher":"B","hooks":[{"type":"command","command":"three"}]}],"Stop":[{"hooks":[{"type":"command","command":"mine"}]},{"hooks":[{"type":"command","command":"four"}]}]}' ]
}

@test "dot-setup-claude: keeps a hook that has no command when the repo adds one too" {
  printf '%s\n' '{"hooks":{"PreToolUse":[{"hooks":[{"type":"prompt","prompt":"repo"}]}]}}' > "$HOME/dotfiles/claude/settings.json"
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"hooks":{"PreToolUse":[{"hooks":[{"type":"prompt","prompt":"mine"}]}]}}' > "$settings"
  dot-setup-claude
  [ "$(jq -c .hooks "$settings")" = '{"PreToolUse":[{"hooks":[{"type":"prompt","prompt":"mine"}]},{"hooks":[{"type":"prompt","prompt":"repo"}]}]}' ]
}

@test "dot-setup-claude: adds the repo's permission rules after the existing ones" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"permissions":{"allow":["mine"],"deny":["mine"]}}' > "$settings"
  dot-setup-claude
  [ "$(jq -c .permissions "$settings")" = '{"allow":["mine","Read","Grep"],"deny":["mine","Write"]}' ]
}

@test "dot-setup-claude: does not repeat a permission rule that is already there" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"permissions":{"allow":["Grep","mine"],"deny":["Write"]}}' > "$settings"
  dot-setup-claude
  [ "$(jq -c .permissions "$settings")" = '{"allow":["Grep","mine","Read"],"deny":["Write"]}' ]
}

@test "dot-setup-claude: adds a permission rule that differs from an existing one only in letter case" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"permissions":{"allow":["read","Grep"],"deny":["Write"]}}' > "$settings"
  dot-setup-claude
  [ "$(jq -c .permissions "$settings")" = '{"allow":["read","Grep","Read"],"deny":["Write"]}' ]
}

@test "dot-setup-claude: fills in a permission list that is empty or null" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"permissions":{"allow":[],"deny":null}}' > "$settings"
  dot-setup-claude
  [ "$(jq -c .permissions "$settings")" = '{"allow":["Read","Grep"],"deny":["Write"]}' ]
}

@test "dot-setup-claude: keeps the existing settings when the repo's settings are an empty object" {
  printf '%s\n' '{}' > "$HOME/dotfiles/claude/settings.json"
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"model":"mine"}' > "$settings"
  dot-setup-claude
  [ "$(jq -c . "$settings")" = '{"model":"mine","env":{},"hooks":{},"permissions":{}}' ]
}

@test "dot-setup-claude: keeps every other setting, including deeply nested ones, empty lists and single-item lists" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"model":"mine","permissions":{"ask":[],"additionalDirectories":["mine"],"allow":["Read","Grep"],"deny":["Write"]},"deep":{"a":{"b":{"c":{"d":{"e":[["f"]]}}}}},"on":true,"none":null,"env":{"ONE":"1","TWO":"2"},"hooks":{}}' > "$settings"
  dot-setup-claude
  [ "$(jq -c . "$settings")" = '{"model":"mine","permissions":{"ask":[],"additionalDirectories":["mine"],"allow":["Read","Grep"],"deny":["Write"]},"deep":{"a":{"b":{"c":{"d":{"e":[["f"]]}}}}},"on":true,"none":null,"env":{"ONE":"1","TWO":"2"},"hooks":{"PreToolUse":[{"matcher":"Read|Bash","hooks":[{"type":"command","command":"repo-hook"}]}]}}' ]
}

@test "dot-setup-claude: leaves settings.json the same when run again" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"model":"mine","hooks":{"PreToolUse":[{"matcher":"Edit","hooks":[{"type":"command","command":"mine"}]}]}}' > "$settings"
  dot-setup-claude
  first="$(cat "$settings")"
  dot-setup-claude
  [ "$(cat "$settings")" = "$first" ]
}

@test "dot-setup-claude: keeps characters outside ASCII in settings.json" {
  mkdir -p "$HOME/.claude"
  printf '{"model":"caf\303\251"}\n' > "$settings"
  dot-setup-claude
  [ "$(jq -r .model "$settings")" = "$(printf 'caf\303\251')" ]
}

@test "dot-setup-claude: does not set up CodeGraph when merging fails" {
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"model":' > "$settings"
  run dot-setup-claude
  [ ! -e "$calls" ]
}

@test "dot-setup-claude: prints that CodeGraph is not installed when it is missing" {
  rm "$HOME/.local/bin/codegraph"
  run dot-setup-claude
  [ "${lines[${#lines[@]}-1]}" = "CodeGraph is not installed, so it was not set up in Claude Code. Install it, then run dot-setup-claude again." ]
}

@test "dot-setup-claude: returns 1 when CodeGraph is missing" {
  rm "$HOME/.local/bin/codegraph"
  run dot-setup-claude
  [ "$status" -eq 1 ]
}

@test "dot-setup-claude: still merges the settings when CodeGraph is missing" {
  rm "$HOME/.local/bin/codegraph"
  run dot-setup-claude
  [ "$(jq -c .permissions "$settings")" = '{"allow":["Read","Grep"],"deny":["Write"]}' ]
}

@test "dot-setup-claude: turns off CodeGraph telemetry before setting it up" {
  run dot-setup-claude
  [ "$(cat "$calls")" = "$(printf '%s\n' "$HOME/.local/bin/codegraph telemetry off" "$HOME/.local/bin/codegraph install --target claude --location global --yes")" ]
}

@test "dot-setup-claude: still sets up CodeGraph when turning off its telemetry fails" {
  printf '#!/bin/sh\necho "$0 $*" >> "%s"\n[ "$1" != telemetry ]\n' "$calls" > "$HOME/.local/bin/codegraph"
  run dot-setup-claude
  [ "$(tail -n 1 "$calls")" = "$HOME/.local/bin/codegraph install --target claude --location global --yes" ]
}

@test "dot-setup-claude: sets up CodeGraph in Claude Code with ~/.local/bin/codegraph install --target claude --location global --yes" {
  run dot-setup-claude
  [ "$(tail -n 1 "$calls")" = "$HOME/.local/bin/codegraph install --target claude --location global --yes" ]
}

@test "dot-setup-claude: sets up CodeGraph after merging the settings" {
  printf '#!/bin/sh\n[ -e "%s" ] && echo merged > "%s"\n' "$settings" "$calls" > "$HOME/.local/bin/codegraph"
  run dot-setup-claude
  [ "$(cat "$calls")" = "merged" ]
}

@test "dot-setup-claude: prints the step messages in order" {
  run dot-setup-claude
  [ "$output" = "$(printf '%s\n' "-> Copying Claude Code agents..." "-> Copying Claude Code skills..." "-> Copying Claude Code hooks..." "-> Copying Claude Code scripts..." "-> Copying Claude Code review_history..." "-> Merging Claude Code settings..." "-> Turning off CodeGraph telemetry..." "-> Setting up CodeGraph in Claude Code...")" ]
}

@test "dot-setup-claude: copies every file in claude/agents in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; dot-setup-claude' _ "$profile"
  [ -z "$(diff -r "$BATS_TEST_DIRNAME/../claude/agents" "$HOME/.claude/agents" 2>&1)" ]
}

@test "dot-setup-claude: copies every file in claude/skills in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; dot-setup-claude' _ "$profile"
  [ -z "$(diff -r "$BATS_TEST_DIRNAME/../claude/skills" "$HOME/.claude/skills" 2>&1)" ]
}

@test "dot-setup-claude: copies every file in claude/hooks in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; dot-setup-claude' _ "$profile"
  [ -z "$(diff -r "$BATS_TEST_DIRNAME/../claude/hooks" "$HOME/.claude/hooks" 2>&1)" ]
}

@test "dot-setup-claude: copies every file in claude/scripts in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; dot-setup-claude' _ "$profile"
  [ -z "$(diff -r "$BATS_TEST_DIRNAME/../claude/scripts" "$HOME/.claude/scripts" 2>&1)" ]
}

@test "dot-setup-claude: copies every file in claude/review_history in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; dot-setup-claude' _ "$profile"
  [ -z "$(diff -r "$BATS_TEST_DIRNAME/../claude/review_history" "$HOME/.claude/review_history" 2>&1)" ]
}

@test "dot-setup-claude: merges settings.json in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"model":"mine","env":{"ONE":"old"},"hooks":{"PreToolUse":[{"matcher":"Old","hooks":[{"type":"command","command":"repo-hook"}]}]}}' > "$settings"
  run zsh -c 'source "$1"; dot-setup-claude' _ "$profile"
  [ "$(jq -c . "$settings")" = '{"model":"mine","env":{"ONE":"1","TWO":"2"},"hooks":{"PreToolUse":[{"matcher":"Read|Bash","hooks":[{"type":"command","command":"repo-hook"}]}]},"permissions":{"allow":["Read","Grep"],"deny":["Write"]}}' ]
}

@test "dot-setup-claude: leaves settings.json unchanged when it isn't valid JSON in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  mkdir -p "$HOME/.claude"
  printf '%s\n' '{"model":' > "$settings"
  run zsh -c 'source "$1"; dot-setup-claude' _ "$profile"
  [ "$(cat "$settings")" = '{"model":' ]
}

@test "dot-setup-claude: prints the step messages in order in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; dot-setup-claude' _ "$profile"
  [ "$output" = "$(printf '%s\n' "-> Copying Claude Code agents..." "-> Copying Claude Code skills..." "-> Copying Claude Code hooks..." "-> Copying Claude Code scripts..." "-> Copying Claude Code review_history..." "-> Merging Claude Code settings..." "-> Turning off CodeGraph telemetry..." "-> Setting up CodeGraph in Claude Code...")" ]
}

@test "dot-setup-computer: installs Homebrew when brew isn't found on macOS" {
  uname() { echo Darwin; }
  command() { if [ "$*" = "-v brew" ]; then return 1; fi; builtin command "$@"; }
  run dot-setup-computer
  run grep -cFx "curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh" "$calls"
  [ "$output" = "1" ]
}

@test "dot-setup-computer: prints Installing Homebrew first when brew isn't found on macOS" {
  uname() { echo Darwin; }
  command() { if [ "$*" = "-v brew" ]; then return 1; fi; builtin command "$@"; }
  run dot-setup-computer
  [ "${lines[0]}" = "-> Installing Homebrew..." ]
}

@test "dot-setup-computer: adds the Homebrew shellenv line to ~/.zprofile when installing Homebrew on macOS" {
  uname() { echo Darwin; }
  command() { if [ "$*" = "-v brew" ]; then return 1; fi; builtin command "$@"; }
  run dot-setup-computer
  [ "$(cat "$HOME/.zprofile")" = 'eval "$(/opt/homebrew/bin/brew shellenv)"' ]
}

@test "dot-setup-computer: does not install Homebrew when brew is found on macOS" {
  uname() { echo Darwin; }
  run dot-setup-computer
  run grep -c "Homebrew/install" "$calls"
  [ "$output" = "0" ]
}

@test "dot-setup-computer: does not change ~/.zprofile when brew is found on macOS" {
  uname() { echo Darwin; }
  echo "existing" > "$HOME/.zprofile"
  run dot-setup-computer
  [ "$(cat "$HOME/.zprofile")" = "existing" ]
}

@test "dot-setup-computer: installs every app in ~/dotfiles/apps/brew.txt with brew install, in order on macOS" {
  uname() { echo Darwin; }
  run dot-setup-computer
  run grep "^brew install " "$calls"
  [ "$output" = "$(printf 'brew install %s\n' "${mac_apps[@]}")" ]
}

@test "dot-setup-computer: installs the only app when apps/brew.txt has one line on macOS" {
  uname() { echo Darwin; }
  echo git > "$HOME/dotfiles/apps/brew.txt"
  run dot-setup-computer
  run grep "^brew install " "$calls"
  [ "$output" = "brew install git" ]
}

@test "dot-setup-computer: runs no brew install when apps/brew.txt is empty on macOS" {
  uname() { echo Darwin; }
  : > "$HOME/dotfiles/apps/brew.txt"
  run dot-setup-computer
  run grep -c "^brew install " "$calls"
  [ "$output" = "0" ]
}

@test "dot-setup-computer: installs the last app when apps/brew.txt doesn't end with a newline on macOS" {
  uname() { echo Darwin; }
  printf 'git\ngh' > "$HOME/dotfiles/apps/brew.txt"
  run dot-setup-computer
  run grep "^brew install " "$calls"
  [ "$output" = "$(printf '%s\n' "brew install git" "brew install gh")" ]
}

@test "dot-setup-computer: trims spaces and tabs before and after each app in apps/brew.txt on macOS" {
  uname() { echo Darwin; }
  printf ' \tgit\t \n  gh  \n' > "$HOME/dotfiles/apps/brew.txt"
  run dot-setup-computer
  run grep "^brew install " "$calls"
  [ "$output" = "$(printf '%s\n' "brew install git" "brew install gh")" ]
}

@test "dot-setup-computer: installs just the two apps when a blank line separates them in apps/brew.txt on macOS" {
  uname() { echo Darwin; }
  printf 'git\n\ngh\n' > "$HOME/dotfiles/apps/brew.txt"
  run dot-setup-computer
  run grep "^brew install " "$calls"
  [ "$output" = "$(printf '%s\n' "brew install git" "brew install gh")" ]
}

@test "dot-setup-computer: installs just the two apps when a line of only spaces and tabs separates them in apps/brew.txt on macOS" {
  uname() { echo Darwin; }
  printf 'git\n \t \ngh\n' > "$HOME/dotfiles/apps/brew.txt"
  run dot-setup-computer
  run grep "^brew install " "$calls"
  [ "$output" = "$(printf '%s\n' "brew install git" "brew install gh")" ]
}

@test "dot-setup-computer: prints no Installing message for blank and whitespace-only lines in apps/brew.txt on macOS" {
  uname() { echo Darwin; }
  printf 'git\n\n \t \ngh\n' > "$HOME/dotfiles/apps/brew.txt"
  run dot-setup-computer
  run grep -c "^-> Installing [[:space:]]*\.\.\.$" <<< "$output"
  [ "$output" = "0" ]
}

@test "dot-setup-computer: prints the trimmed app name in the Installing message on macOS" {
  uname() { echo Darwin; }
  printf ' \tgit\t \n' > "$HOME/dotfiles/apps/brew.txt"
  run dot-setup-computer
  [ "${lines[0]}" = "-> Installing git..." ]
}

@test "dot-setup-computer: installs every app when brew reads from stdin on macOS" {
  uname() { echo Darwin; }
  brew() { echo "brew $*" >> "$calls"; cat > /dev/null; }
  run dot-setup-computer < /dev/null
  run grep "^brew install " "$calls"
  [ "$output" = "$(printf 'brew install %s\n' "${mac_apps[@]}")" ]
}

@test "dot-setup-computer: keeps installing the remaining apps when one fails on macOS" {
  uname() { echo Darwin; }
  brew() { echo "brew $*" >> "$calls"; [ "$*" != "install git" ]; }
  run dot-setup-computer
  run grep "^brew install " "$calls"
  [ "$output" = "$(printf 'brew install %s\n' "${mac_apps[@]}")" ]
}

@test "dot-setup-computer: installs the clean app names when apps/brew.txt has Windows line endings on macOS" {
  uname() { echo Darwin; }
  printf 'git\r\ngh\r\n' > "$HOME/dotfiles/apps/brew.txt"
  run dot-setup-computer
  run grep "^brew install " "$calls"
  [ "$output" = "$(printf '%s\n' "brew install git" "brew install gh")" ]
}

@test "dot-setup-computer: installs the clean last app when apps/brew.txt has Windows line endings and doesn't end with a newline on macOS" {
  uname() { echo Darwin; }
  printf 'git\r\ngh' > "$HOME/dotfiles/apps/brew.txt"
  run dot-setup-computer
  run grep "^brew install " "$calls"
  [ "$output" = "$(printf '%s\n' "brew install git" "brew install gh")" ]
}

@test "dot-setup-computer: shows the shell's normal file not found error when apps/brew.txt is missing on macOS" {
  uname() { echo Darwin; }
  rm "$HOME/dotfiles/apps/brew.txt"
  run dot-setup-computer
  run grep -c "apps/brew.txt: No such file or directory$" <<< "$output"
  [ "$output" = "1" ]
}

@test "dot-setup-computer: carries on with the rest of setup when apps/brew.txt is missing on macOS" {
  uname() { echo Darwin; }
  rm "$HOME/dotfiles/apps/brew.txt"
  run dot-setup-computer
  run grep -cFx "git config --global init.defaultBranch main" "$calls"
  [ "$output" = "1" ]
}

@test "dot-setup-computer: runs brew link --force postgresql@18 on macOS" {
  uname() { echo Darwin; }
  run dot-setup-computer
  run grep -cFx "brew link --force postgresql@18" "$calls"
  [ "$output" = "1" ]
}

@test "dot-setup-computer: runs brew services start postgresql@18 on macOS" {
  uname() { echo Darwin; }
  run dot-setup-computer
  run grep -cFx "brew services start postgresql@18" "$calls"
  [ "$output" = "1" ]
}

@test "dot-setup-computer: installs Rust with the rustup installer and -y on macOS" {
  uname() { echo Darwin; }
  run dot-setup-computer
  run grep -A1 -Fx "curl --proto =https --tlsv1.2 -sSf https://sh.rustup.rs" "$calls"
  [ "$output" = "$(printf '%s\n' "curl --proto =https --tlsv1.2 -sSf https://sh.rustup.rs" "sh -s -- -y")" ]
}

@test "dot-setup-computer: does not run yay, sudo or systemctl on macOS" {
  uname() { echo Darwin; }
  run dot-setup-computer
  run grep -cE "^(yay|sudo|systemctl) " "$calls"
  [ "$output" = "0" ]
}

@test "dot-setup-computer: installs every package in ~/dotfiles/apps/yay.txt with yay -S --needed --noconfirm, in order on Linux" {
  uname() { echo Linux; }
  run dot-setup-computer
  run grep "^yay " "$calls"
  [ "$output" = "$(printf 'yay -S --needed --noconfirm %s\n' "${arch_apps[@]}")" ]
}

@test "dot-setup-computer: installs the only package when apps/yay.txt has one line on Linux" {
  uname() { echo Linux; }
  echo github-cli > "$HOME/dotfiles/apps/yay.txt"
  run dot-setup-computer
  run grep "^yay " "$calls"
  [ "$output" = "yay -S --needed --noconfirm github-cli" ]
}

@test "dot-setup-computer: runs no yay when apps/yay.txt is empty on Linux" {
  uname() { echo Linux; }
  : > "$HOME/dotfiles/apps/yay.txt"
  run dot-setup-computer
  run grep -c "^yay " "$calls"
  [ "$output" = "0" ]
}

@test "dot-setup-computer: installs the last package when apps/yay.txt doesn't end with a newline on Linux" {
  uname() { echo Linux; }
  printf 'github-cli\nbase-devel' > "$HOME/dotfiles/apps/yay.txt"
  run dot-setup-computer
  run grep "^yay " "$calls"
  [ "$output" = "$(printf '%s\n' "yay -S --needed --noconfirm github-cli" "yay -S --needed --noconfirm base-devel")" ]
}

@test "dot-setup-computer: trims spaces and tabs before and after each package in apps/yay.txt on Linux" {
  uname() { echo Linux; }
  printf ' \tgithub-cli\t \n  base-devel  \n' > "$HOME/dotfiles/apps/yay.txt"
  run dot-setup-computer
  run grep "^yay -S --needed --noconfirm " "$calls"
  [ "$output" = "$(printf '%s\n' "yay -S --needed --noconfirm github-cli" "yay -S --needed --noconfirm base-devel")" ]
}

@test "dot-setup-computer: installs just the two packages when a blank line separates them in apps/yay.txt on Linux" {
  uname() { echo Linux; }
  printf 'github-cli\n\nbase-devel\n' > "$HOME/dotfiles/apps/yay.txt"
  run dot-setup-computer
  run grep "^yay -S --needed --noconfirm " "$calls"
  [ "$output" = "$(printf '%s\n' "yay -S --needed --noconfirm github-cli" "yay -S --needed --noconfirm base-devel")" ]
}

@test "dot-setup-computer: installs just the two packages when a line of only spaces and tabs separates them in apps/yay.txt on Linux" {
  uname() { echo Linux; }
  printf 'github-cli\n \t \nbase-devel\n' > "$HOME/dotfiles/apps/yay.txt"
  run dot-setup-computer
  run grep "^yay -S --needed --noconfirm " "$calls"
  [ "$output" = "$(printf '%s\n' "yay -S --needed --noconfirm github-cli" "yay -S --needed --noconfirm base-devel")" ]
}

@test "dot-setup-computer: prints no Installing message for blank and whitespace-only lines in apps/yay.txt on Linux" {
  uname() { echo Linux; }
  printf 'github-cli\n\n \t \nbase-devel\n' > "$HOME/dotfiles/apps/yay.txt"
  run dot-setup-computer
  run grep -c "^-> Installing [[:space:]]*\.\.\.$" <<< "$output"
  [ "$output" = "0" ]
}

@test "dot-setup-computer: prints the trimmed package name in the Installing message on Linux" {
  uname() { echo Linux; }
  printf ' \tgithub-cli\t \n' > "$HOME/dotfiles/apps/yay.txt"
  run dot-setup-computer
  [ "${lines[0]}" = "-> Installing github-cli..." ]
}

@test "dot-setup-computer: installs every package when yay reads from stdin on Linux" {
  uname() { echo Linux; }
  yay() { echo "yay $*" >> "$calls"; cat > /dev/null; }
  run dot-setup-computer < /dev/null
  run grep "^yay " "$calls"
  [ "$output" = "$(printf 'yay -S --needed --noconfirm %s\n' "${arch_apps[@]}")" ]
}

@test "dot-setup-computer: keeps installing the remaining packages when one fails on Linux" {
  uname() { echo Linux; }
  yay() { echo "yay $*" >> "$calls"; [ "$4" != github-cli ]; }
  run dot-setup-computer
  run grep "^yay " "$calls"
  [ "$output" = "$(printf 'yay -S --needed --noconfirm %s\n' "${arch_apps[@]}")" ]
}

@test "dot-setup-computer: installs the clean package names when apps/yay.txt has Windows line endings on Linux" {
  uname() { echo Linux; }
  printf 'github-cli\r\nbase-devel\r\n' > "$HOME/dotfiles/apps/yay.txt"
  run dot-setup-computer
  run grep "^yay -S --needed --noconfirm " "$calls"
  [ "$output" = "$(printf '%s\n' "yay -S --needed --noconfirm github-cli" "yay -S --needed --noconfirm base-devel")" ]
}

@test "dot-setup-computer: installs the clean last package when apps/yay.txt has Windows line endings and doesn't end with a newline on Linux" {
  uname() { echo Linux; }
  printf 'github-cli\r\nbase-devel' > "$HOME/dotfiles/apps/yay.txt"
  run dot-setup-computer
  run grep "^yay -S --needed --noconfirm " "$calls"
  [ "$output" = "$(printf '%s\n' "yay -S --needed --noconfirm github-cli" "yay -S --needed --noconfirm base-devel")" ]
}

@test "dot-setup-computer: shows the shell's normal file not found error when apps/yay.txt is missing on Linux" {
  uname() { echo Linux; }
  rm "$HOME/dotfiles/apps/yay.txt"
  run dot-setup-computer
  run grep -c "apps/yay.txt: No such file or directory$" <<< "$output"
  [ "$output" = "1" ]
}

@test "dot-setup-computer: carries on with the rest of setup when apps/yay.txt is missing on Linux" {
  uname() { echo Linux; }
  rm "$HOME/dotfiles/apps/yay.txt"
  run dot-setup-computer
  run grep -cFx "git config --global init.defaultBranch main" "$calls"
  [ "$output" = "1" ]
}

@test "dot-setup-computer: enables and starts Docker with systemctl enable --now docker on Linux" {
  uname() { echo Linux; }
  run dot-setup-computer
  run grep -cFx "sudo systemctl enable --now docker" "$calls"
  [ "$output" = "1" ]
}

@test "dot-setup-computer: adds the current user to the docker group on Linux" {
  uname() { echo Linux; }
  USER=tester
  run dot-setup-computer
  run grep -cFx "sudo usermod -aG docker tester" "$calls"
  [ "$output" = "1" ]
}

@test "dot-setup-computer: initialises the Postgres data folder when it doesn't exist on Linux" {
  uname() { echo Linux; }
  sudo() { echo "sudo $*" >> "$calls"; [ "$*" != "test -d /var/lib/postgres/data/base" ]; }
  run dot-setup-computer
  run grep -cFx "sudo -u postgres initdb -D /var/lib/postgres/data" "$calls"
  [ "$output" = "1" ]
}

@test "dot-setup-computer: does not initialise the Postgres data folder when it already exists on Linux" {
  uname() { echo Linux; }
  run dot-setup-computer
  run grep -c "initdb" "$calls"
  [ "$output" = "0" ]
}

@test "dot-setup-computer: enables and starts Postgres with systemctl enable --now postgresql on Linux" {
  uname() { echo Linux; }
  run dot-setup-computer
  run grep -cFx "sudo systemctl enable --now postgresql" "$calls"
  [ "$output" = "1" ]
}

@test "dot-setup-computer: runs rustup default stable on Linux" {
  uname() { echo Linux; }
  run dot-setup-computer
  run grep -cFx "rustup default stable" "$calls"
  [ "$output" = "1" ]
}

@test "dot-setup-computer: does not run brew on Linux" {
  uname() { echo Linux; }
  run dot-setup-computer
  run grep -c "^brew " "$calls"
  [ "$output" = "0" ]
}

@test "dot-setup-computer: runs the Claude Code installer from https://claude.ai/install.sh on macOS" {
  uname() { echo Darwin; }
  run dot-setup-computer
  run grep -A1 -Fx "curl -fsSL https://claude.ai/install.sh" "$calls"
  [ "$output" = "$(printf '%s\n' "curl -fsSL https://claude.ai/install.sh" "bash")" ]
}

@test "dot-setup-computer: runs the Claude Code installer from https://claude.ai/install.sh on Linux" {
  uname() { echo Linux; }
  run dot-setup-computer
  run grep -A1 -Fx "curl -fsSL https://claude.ai/install.sh" "$calls"
  [ "$output" = "$(printf '%s\n' "curl -fsSL https://claude.ai/install.sh" "bash")" ]
}

@test "dot-setup-computer: runs the uv installer from https://astral.sh/uv/install.sh on macOS" {
  uname() { echo Darwin; }
  run dot-setup-computer
  run grep -A1 -Fx "curl -LsSf https://astral.sh/uv/install.sh" "$calls"
  [ "$output" = "$(printf '%s\n' "curl -LsSf https://astral.sh/uv/install.sh" "sh")" ]
}

@test "dot-setup-computer: runs the uv installer from https://astral.sh/uv/install.sh on Linux" {
  uname() { echo Linux; }
  run dot-setup-computer
  run grep -A1 -Fx "curl -LsSf https://astral.sh/uv/install.sh" "$calls"
  [ "$output" = "$(printf '%s\n' "curl -LsSf https://astral.sh/uv/install.sh" "sh")" ]
}

@test "dot-setup-computer: runs the CodeGraph installer from https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.sh on macOS" {
  uname() { echo Darwin; }
  run dot-setup-computer
  run grep -A1 -Fx "curl -fsSL https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.sh" "$calls"
  [ "$output" = "$(printf '%s\n' "curl -fsSL https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.sh" "sh")" ]
}

@test "dot-setup-computer: runs the CodeGraph installer from https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.sh on Linux" {
  uname() { echo Linux; }
  run dot-setup-computer
  run grep -A1 -Fx "curl -fsSL https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.sh" "$calls"
  [ "$output" = "$(printf '%s\n' "curl -fsSL https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.sh" "sh")" ]
}

@test "dot-setup-computer: runs uv python install --default with ~/.local/bin/uv on macOS" {
  uname() { echo Darwin; }
  run dot-setup-computer
  run grep -cFx "$HOME/.local/bin/uv python install --default" "$calls"
  [ "$output" = "1" ]
}

@test "dot-setup-computer: runs uv python install --default with ~/.local/bin/uv on Linux" {
  uname() { echo Linux; }
  run dot-setup-computer
  run grep -cFx "$HOME/.local/bin/uv python install --default" "$calls"
  [ "$output" = "1" ]
}

@test "dot-setup-computer: runs dot-setup-claude just before dot-setup-vscode on macOS" {
  uname() { echo Darwin; }
  run dot-setup-computer
  run grep -B1 -Fx "dot-setup-vscode" "$calls"
  [ "$output" = "$(printf '%s\n' "dot-setup-claude" "dot-setup-vscode")" ]
}

@test "dot-setup-computer: runs dot-setup-claude just before dot-setup-vscode on Linux" {
  uname() { echo Linux; }
  run dot-setup-computer
  run grep -B1 -Fx "dot-setup-vscode" "$calls"
  [ "$output" = "$(printf '%s\n' "dot-setup-claude" "dot-setup-vscode")" ]
}

@test "dot-setup-computer: carries on with the rest of setup when dot-setup-claude fails on macOS" {
  uname() { echo Darwin; }
  dot-setup-claude() { return 1; }
  run dot-setup-computer
  run tail -n 2 "$calls"
  [ "$output" = "$(printf '%s\n' "dot-setup-vscode" "git config --global init.defaultBranch main")" ]
}

@test "dot-setup-computer: carries on with the rest of setup when dot-setup-claude fails on Linux" {
  uname() { echo Linux; }
  dot-setup-claude() { return 1; }
  run dot-setup-computer
  run tail -n 2 "$calls"
  [ "$output" = "$(printf '%s\n' "dot-setup-vscode" "git config --global init.defaultBranch main")" ]
}

@test "dot-setup-computer: runs dot-setup-vscode just before the git default branch step on macOS" {
  uname() { echo Darwin; }
  run dot-setup-computer
  run grep -B1 -Fx "git config --global init.defaultBranch main" "$calls"
  [ "$output" = "$(printf '%s\n' "dot-setup-vscode" "git config --global init.defaultBranch main")" ]
}

@test "dot-setup-computer: runs dot-setup-vscode just before the git default branch step on Linux" {
  uname() { echo Linux; }
  run dot-setup-computer
  run grep -B1 -Fx "git config --global init.defaultBranch main" "$calls"
  [ "$output" = "$(printf '%s\n' "dot-setup-vscode" "git config --global init.defaultBranch main")" ]
}

@test "dot-setup-computer: makes main the default branch name with git config --global init.defaultBranch main on macOS" {
  uname() { echo Darwin; }
  run dot-setup-computer
  run grep -cFx "git config --global init.defaultBranch main" "$calls"
  [ "$output" = "1" ]
}

@test "dot-setup-computer: makes main the default branch name with git config --global init.defaultBranch main on Linux" {
  uname() { echo Linux; }
  run dot-setup-computer
  run grep -cFx "git config --global init.defaultBranch main" "$calls"
  [ "$output" = "1" ]
}

@test "dot-setup-computer: runs every step in order on macOS" {
  uname() { echo Darwin; }
  run dot-setup-computer
  [ "$(cat "$calls")" = "$(
    printf 'brew install %s\n' "${mac_apps[@]}"
    printf '%s\n' "brew link --force postgresql@18" "brew services start postgresql@18" "curl --proto =https --tlsv1.2 -sSf https://sh.rustup.rs" "sh -s -- -y"
    printf '%s\n' "curl -fsSL https://claude.ai/install.sh" "bash" "curl -LsSf https://astral.sh/uv/install.sh" "sh" "curl -fsSL https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.sh" "sh" "$HOME/.local/bin/uv python install --default" "dot-setup-claude" "dot-setup-vscode" "git config --global init.defaultBranch main"
  )" ]
}

@test "dot-setup-computer: runs every step in order on Linux" {
  uname() { echo Linux; }
  USER=tester
  sudo() { echo "sudo $*" >> "$calls"; [ "$1" != test ]; }
  run dot-setup-computer
  [ "$(cat "$calls")" = "$(
    printf 'yay -S --needed --noconfirm %s\n' "${arch_apps[@]}"
    printf '%s\n' "sudo systemctl enable --now docker" "sudo usermod -aG docker tester" "sudo test -d /var/lib/postgres/data/base" "sudo -u postgres initdb -D /var/lib/postgres/data" "sudo systemctl enable --now postgresql" "rustup default stable"
    printf '%s\n' "curl -fsSL https://claude.ai/install.sh" "bash" "curl -LsSf https://astral.sh/uv/install.sh" "sh" "curl -fsSL https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.sh" "sh" "$HOME/.local/bin/uv python install --default" "dot-setup-claude" "dot-setup-vscode" "git config --global init.defaultBranch main"
  )" ]
}

@test "dot-setup-computer: prints the step messages in order on macOS" {
  uname() { echo Darwin; }
  run dot-setup-computer
  [ "$output" = "$(
    printf -- '-> Installing %s...\n' "${mac_apps[@]}"
    printf '%s\n' "-> Putting Postgres on PATH and starting it..." "-> Installing Rust..." "-> Installing Claude Code CLI..." "-> Installing uv..." "-> Installing CodeGraph..." "-> Installing Python with uv..." "-> Making main the default branch name for new git repos..."
  )" ]
}

@test "dot-setup-computer: prints the step messages in order on Linux" {
  uname() { echo Linux; }
  run dot-setup-computer
  [ "$output" = "$(
    printf -- '-> Installing %s...\n' "${arch_apps[@]}"
    printf '%s\n' "-> Starting Docker and letting you use it without sudo..." "-> Setting up and starting Postgres..." "-> Installing the stable Rust toolchain..." "-> Installing Claude Code CLI..." "-> Installing uv..." "-> Installing CodeGraph..." "-> Installing Python with uv..." "-> Making main the default branch name for new git repos..."
  )" ]
}

@test "dot-setup-computer: installs every app in apps/brew.txt in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; uname() { echo Darwin; }; brew() { echo "brew $*" >> "$calls"; }; yay() { echo "yay $*" >> "$calls"; }; sudo() { echo "sudo $*" >> "$calls"; }; systemctl() { echo "systemctl $*" >> "$calls"; }; rustup() { echo "rustup $*" >> "$calls"; }; claude() { echo "claude $*" >> "$calls"; }; uv() { echo "uv $*" >> "$calls"; }; dot-setup-claude() { echo "dot-setup-claude" >> "$calls"; }; dot-setup-vscode() { echo "dot-setup-vscode" >> "$calls"; }; curl() { echo "curl $*" >> "$calls"; }; bash() { cat > /dev/null; echo bash "$@" >> "$calls"; }; sh() { cat > /dev/null; echo sh "$@" >> "$calls"; }; git() { echo "git $*" >> "$calls"; }; dot-setup-computer' _ "$profile" "$calls"
  run grep "^brew install " "$calls"
  [ "$output" = "$(printf 'brew install %s\n' "${mac_apps[@]}")" ]
}

@test "dot-setup-computer: installs the clean apps from apps/brew.txt with blank lines, spaces, tabs and Windows line endings in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  printf 'git\r\n\r\n \t \r\n \tgh\t \r\nterraform' > "$HOME/dotfiles/apps/brew.txt"
  run zsh -c 'source "$1"; calls="$2"; uname() { echo Darwin; }; brew() { echo "brew $*" >> "$calls"; }; yay() { echo "yay $*" >> "$calls"; }; sudo() { echo "sudo $*" >> "$calls"; }; systemctl() { echo "systemctl $*" >> "$calls"; }; rustup() { echo "rustup $*" >> "$calls"; }; claude() { echo "claude $*" >> "$calls"; }; uv() { echo "uv $*" >> "$calls"; }; dot-setup-claude() { echo "dot-setup-claude" >> "$calls"; }; dot-setup-vscode() { echo "dot-setup-vscode" >> "$calls"; }; curl() { echo "curl $*" >> "$calls"; }; bash() { cat > /dev/null; echo bash "$@" >> "$calls"; }; sh() { cat > /dev/null; echo sh "$@" >> "$calls"; }; git() { echo "git $*" >> "$calls"; }; dot-setup-computer' _ "$profile" "$calls"
  run grep "^brew install " "$calls"
  [ "$output" = "$(printf '%s\n' "brew install git" "brew install gh" "brew install terraform")" ]
}

@test "dot-setup-computer: carries on with the rest of setup when apps/brew.txt is missing in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  rm "$HOME/dotfiles/apps/brew.txt"
  run zsh -c 'source "$1"; calls="$2"; uname() { echo Darwin; }; brew() { echo "brew $*" >> "$calls"; }; yay() { echo "yay $*" >> "$calls"; }; sudo() { echo "sudo $*" >> "$calls"; }; systemctl() { echo "systemctl $*" >> "$calls"; }; rustup() { echo "rustup $*" >> "$calls"; }; claude() { echo "claude $*" >> "$calls"; }; uv() { echo "uv $*" >> "$calls"; }; dot-setup-claude() { echo "dot-setup-claude" >> "$calls"; }; dot-setup-vscode() { echo "dot-setup-vscode" >> "$calls"; }; curl() { echo "curl $*" >> "$calls"; }; bash() { cat > /dev/null; echo bash "$@" >> "$calls"; }; sh() { cat > /dev/null; echo sh "$@" >> "$calls"; }; git() { echo "git $*" >> "$calls"; }; dot-setup-computer' _ "$profile" "$calls"
  run grep -cFx "git config --global init.defaultBranch main" "$calls"
  [ "$output" = "1" ]
}

@test "dot-setup-computer: installs every package in apps/yay.txt in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; uname() { echo Linux; }; brew() { echo "brew $*" >> "$calls"; }; yay() { echo "yay $*" >> "$calls"; }; sudo() { echo "sudo $*" >> "$calls"; }; systemctl() { echo "systemctl $*" >> "$calls"; }; rustup() { echo "rustup $*" >> "$calls"; }; claude() { echo "claude $*" >> "$calls"; }; uv() { echo "uv $*" >> "$calls"; }; dot-setup-claude() { echo "dot-setup-claude" >> "$calls"; }; dot-setup-vscode() { echo "dot-setup-vscode" >> "$calls"; }; curl() { echo "curl $*" >> "$calls"; }; bash() { cat > /dev/null; echo bash "$@" >> "$calls"; }; sh() { cat > /dev/null; echo sh "$@" >> "$calls"; }; git() { echo "git $*" >> "$calls"; }; dot-setup-computer' _ "$profile" "$calls"
  run grep "^yay " "$calls"
  [ "$output" = "$(printf 'yay -S --needed --noconfirm %s\n' "${arch_apps[@]}")" ]
}

@test "dot-setup-computer: installs the clean packages from apps/yay.txt with blank lines, spaces, tabs and Windows line endings in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  printf 'github-cli\r\n\r\n \t \r\n \tbase-devel\t \r\ndocker' > "$HOME/dotfiles/apps/yay.txt"
  run zsh -c 'source "$1"; calls="$2"; uname() { echo Linux; }; brew() { echo "brew $*" >> "$calls"; }; yay() { echo "yay $*" >> "$calls"; }; sudo() { echo "sudo $*" >> "$calls"; }; systemctl() { echo "systemctl $*" >> "$calls"; }; rustup() { echo "rustup $*" >> "$calls"; }; claude() { echo "claude $*" >> "$calls"; }; uv() { echo "uv $*" >> "$calls"; }; dot-setup-claude() { echo "dot-setup-claude" >> "$calls"; }; dot-setup-vscode() { echo "dot-setup-vscode" >> "$calls"; }; curl() { echo "curl $*" >> "$calls"; }; bash() { cat > /dev/null; echo bash "$@" >> "$calls"; }; sh() { cat > /dev/null; echo sh "$@" >> "$calls"; }; git() { echo "git $*" >> "$calls"; }; dot-setup-computer' _ "$profile" "$calls"
  run grep "^yay -S --needed --noconfirm " "$calls"
  [ "$output" = "$(printf '%s\n' "yay -S --needed --noconfirm github-cli" "yay -S --needed --noconfirm base-devel" "yay -S --needed --noconfirm docker")" ]
}

@test "dot-setup-computer: carries on with the rest of setup when apps/yay.txt is missing in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  rm "$HOME/dotfiles/apps/yay.txt"
  run zsh -c 'source "$1"; calls="$2"; uname() { echo Linux; }; brew() { echo "brew $*" >> "$calls"; }; yay() { echo "yay $*" >> "$calls"; }; sudo() { echo "sudo $*" >> "$calls"; }; systemctl() { echo "systemctl $*" >> "$calls"; }; rustup() { echo "rustup $*" >> "$calls"; }; claude() { echo "claude $*" >> "$calls"; }; uv() { echo "uv $*" >> "$calls"; }; dot-setup-claude() { echo "dot-setup-claude" >> "$calls"; }; dot-setup-vscode() { echo "dot-setup-vscode" >> "$calls"; }; curl() { echo "curl $*" >> "$calls"; }; bash() { cat > /dev/null; echo bash "$@" >> "$calls"; }; sh() { cat > /dev/null; echo sh "$@" >> "$calls"; }; git() { echo "git $*" >> "$calls"; }; dot-setup-computer' _ "$profile" "$calls"
  run grep -cFx "git config --global init.defaultBranch main" "$calls"
  [ "$output" = "1" ]
}

@test "dot-setup-vscode: installs every VS Code extension in ~/dotfiles/vscode/extensions.txt with code --install-extension, in order on macOS" {
  uname() { echo Darwin; }
  run dot-setup-vscode
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf 'code --install-extension %s\n' "${extensions[@]}")" ]
}

@test "dot-setup-vscode: installs every VS Code extension in ~/dotfiles/vscode/extensions.txt with code --install-extension, in order on Linux" {
  uname() { echo Linux; }
  run dot-setup-vscode
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf 'code --install-extension %s\n' "${extensions[@]}")" ]
}

@test "dot-setup-vscode: installs the only VS Code extension when vscode/extensions.txt has one line on macOS" {
  uname() { echo Darwin; }
  echo ms-python.python > "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  run grep "^code --install-extension " "$calls"
  [ "$output" = "code --install-extension ms-python.python" ]
}

@test "dot-setup-vscode: installs the only VS Code extension when vscode/extensions.txt has one line on Linux" {
  uname() { echo Linux; }
  echo ms-python.python > "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  run grep "^code --install-extension " "$calls"
  [ "$output" = "code --install-extension ms-python.python" ]
}

@test "dot-setup-vscode: runs no code --install-extension when vscode/extensions.txt is empty on macOS" {
  uname() { echo Darwin; }
  : > "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  [ ! -e "$calls" ]
}

@test "dot-setup-vscode: runs no code --install-extension when vscode/extensions.txt is empty on Linux" {
  uname() { echo Linux; }
  : > "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  [ ! -e "$calls" ]
}

@test "dot-setup-vscode: installs the last VS Code extension when vscode/extensions.txt doesn't end with a newline on macOS" {
  uname() { echo Darwin; }
  printf 'ms-python.python\ngolang.go' > "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf '%s\n' "code --install-extension ms-python.python" "code --install-extension golang.go")" ]
}

@test "dot-setup-vscode: installs the last VS Code extension when vscode/extensions.txt doesn't end with a newline on Linux" {
  uname() { echo Linux; }
  printf 'ms-python.python\ngolang.go' > "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf '%s\n' "code --install-extension ms-python.python" "code --install-extension golang.go")" ]
}

@test "dot-setup-vscode: trims spaces and tabs before and after each VS Code extension in vscode/extensions.txt on macOS" {
  uname() { echo Darwin; }
  printf ' \tms-python.python\t \n  golang.go  \n' > "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf '%s\n' "code --install-extension ms-python.python" "code --install-extension golang.go")" ]
}

@test "dot-setup-vscode: trims spaces and tabs before and after each VS Code extension in vscode/extensions.txt on Linux" {
  uname() { echo Linux; }
  printf ' \tms-python.python\t \n  golang.go  \n' > "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf '%s\n' "code --install-extension ms-python.python" "code --install-extension golang.go")" ]
}

@test "dot-setup-vscode: installs just the two VS Code extensions when a blank line separates them in vscode/extensions.txt on macOS" {
  uname() { echo Darwin; }
  printf 'ms-python.python\n\ngolang.go\n' > "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf '%s\n' "code --install-extension ms-python.python" "code --install-extension golang.go")" ]
}

@test "dot-setup-vscode: installs just the two VS Code extensions when a blank line separates them in vscode/extensions.txt on Linux" {
  uname() { echo Linux; }
  printf 'ms-python.python\n\ngolang.go\n' > "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf '%s\n' "code --install-extension ms-python.python" "code --install-extension golang.go")" ]
}

@test "dot-setup-vscode: installs just the two VS Code extensions when a line of only spaces and tabs separates them in vscode/extensions.txt on macOS" {
  uname() { echo Darwin; }
  printf 'ms-python.python\n \t \ngolang.go\n' > "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf '%s\n' "code --install-extension ms-python.python" "code --install-extension golang.go")" ]
}

@test "dot-setup-vscode: installs just the two VS Code extensions when a line of only spaces and tabs separates them in vscode/extensions.txt on Linux" {
  uname() { echo Linux; }
  printf 'ms-python.python\n \t \ngolang.go\n' > "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf '%s\n' "code --install-extension ms-python.python" "code --install-extension golang.go")" ]
}

@test "dot-setup-vscode: prints no Installing message for blank and whitespace-only lines in vscode/extensions.txt on macOS" {
  uname() { echo Darwin; }
  printf 'ms-python.python\n\n \t \ngolang.go\n' > "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  run grep -c "^-> Installing VS Code extension [[:space:]]*\.\.\.$" <<< "$output"
  [ "$output" = "0" ]
}

@test "dot-setup-vscode: prints no Installing message for blank and whitespace-only lines in vscode/extensions.txt on Linux" {
  uname() { echo Linux; }
  printf 'ms-python.python\n\n \t \ngolang.go\n' > "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  run grep -c "^-> Installing VS Code extension [[:space:]]*\.\.\.$" <<< "$output"
  [ "$output" = "0" ]
}

@test "dot-setup-vscode: prints the trimmed VS Code extension name in the Installing message on macOS" {
  uname() { echo Darwin; }
  printf ' \tms-python.python\t \n' > "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  run grep "^-> Installing VS Code extension " <<< "$output"
  [ "$output" = "-> Installing VS Code extension ms-python.python..." ]
}

@test "dot-setup-vscode: prints the trimmed VS Code extension name in the Installing message on Linux" {
  uname() { echo Linux; }
  printf ' \tms-python.python\t \n' > "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  run grep "^-> Installing VS Code extension " <<< "$output"
  [ "$output" = "-> Installing VS Code extension ms-python.python..." ]
}

@test "dot-setup-vscode: installs every VS Code extension when code reads from stdin on macOS" {
  uname() { echo Darwin; }
  code() { echo "code $*" >> "$calls"; cat > /dev/null; }
  run dot-setup-vscode < /dev/null
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf 'code --install-extension %s\n' "${extensions[@]}")" ]
}

@test "dot-setup-vscode: installs every VS Code extension when code reads from stdin on Linux" {
  uname() { echo Linux; }
  code() { echo "code $*" >> "$calls"; cat > /dev/null; }
  run dot-setup-vscode < /dev/null
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf 'code --install-extension %s\n' "${extensions[@]}")" ]
}

@test "dot-setup-vscode: keeps installing the remaining extensions when one fails on macOS" {
  uname() { echo Darwin; }
  code() { echo "code $*" >> "$calls"; [ "$2" != anthropic.claude-code ]; }
  run dot-setup-vscode
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf 'code --install-extension %s\n' "${extensions[@]}")" ]
}

@test "dot-setup-vscode: keeps installing the remaining extensions when one fails on Linux" {
  uname() { echo Linux; }
  code() { echo "code $*" >> "$calls"; [ "$2" != anthropic.claude-code ]; }
  run dot-setup-vscode
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf 'code --install-extension %s\n' "${extensions[@]}")" ]
}

@test "dot-setup-vscode: installs the clean VS Code extension names when vscode/extensions.txt has Windows line endings on macOS" {
  uname() { echo Darwin; }
  printf 'ms-python.python\r\ngolang.go\r\n' > "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf '%s\n' "code --install-extension ms-python.python" "code --install-extension golang.go")" ]
}

@test "dot-setup-vscode: installs the clean VS Code extension names when vscode/extensions.txt has Windows line endings on Linux" {
  uname() { echo Linux; }
  printf 'ms-python.python\r\ngolang.go\r\n' > "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf '%s\n' "code --install-extension ms-python.python" "code --install-extension golang.go")" ]
}

@test "dot-setup-vscode: installs the clean last VS Code extension when vscode/extensions.txt has Windows line endings and doesn't end with a newline on macOS" {
  uname() { echo Darwin; }
  printf 'ms-python.python\r\ngolang.go' > "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf '%s\n' "code --install-extension ms-python.python" "code --install-extension golang.go")" ]
}

@test "dot-setup-vscode: installs the clean last VS Code extension when vscode/extensions.txt has Windows line endings and doesn't end with a newline on Linux" {
  uname() { echo Linux; }
  printf 'ms-python.python\r\ngolang.go' > "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf '%s\n' "code --install-extension ms-python.python" "code --install-extension golang.go")" ]
}

@test "dot-setup-vscode: shows the shell's normal file not found error when vscode/extensions.txt is missing on macOS" {
  uname() { echo Darwin; }
  rm "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  run grep -c "vscode/extensions.txt: No such file or directory$" <<< "$output"
  [ "$output" = "1" ]
}

@test "dot-setup-vscode: shows the shell's normal file not found error when vscode/extensions.txt is missing on Linux" {
  uname() { echo Linux; }
  rm "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  run grep -c "vscode/extensions.txt: No such file or directory$" <<< "$output"
  [ "$output" = "1" ]
}

@test "dot-setup-vscode: still copies the VS Code settings when vscode/extensions.txt is missing on macOS" {
  uname() { echo Darwin; }
  rm "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  run cmp "$HOME/dotfiles/vscode/settings.json" "$HOME/Library/Application Support/Code/User/settings.json"
  [ "$status" -eq 0 ]
}

@test "dot-setup-vscode: still copies the VS Code settings when vscode/extensions.txt is missing on Linux" {
  uname() { echo Linux; }
  rm "$HOME/dotfiles/vscode/extensions.txt"
  run dot-setup-vscode
  run cmp "$HOME/dotfiles/vscode/settings.json" "$HOME/.config/Code/User/settings.json"
  [ "$status" -eq 0 ]
}

@test "dot-setup-vscode: copies the VS Code settings to ~/Library/Application Support/Code/User/settings.json on macOS" {
  uname() { echo Darwin; }
  run dot-setup-vscode
  run cmp "$HOME/dotfiles/vscode/settings.json" "$HOME/Library/Application Support/Code/User/settings.json"
  [ "$status" -eq 0 ]
}

@test "dot-setup-vscode: copies the VS Code settings to ~/.config/Code/User/settings.json on Linux" {
  uname() { echo Linux; }
  run dot-setup-vscode
  run cmp "$HOME/dotfiles/vscode/settings.json" "$HOME/.config/Code/User/settings.json"
  [ "$status" -eq 0 ]
}

@test "dot-setup-vscode: creates the VS Code user settings folder when it doesn't exist on macOS" {
  uname() { echo Darwin; }
  run dot-setup-vscode
  [ -d "$HOME/Library/Application Support/Code/User" ]
}

@test "dot-setup-vscode: creates the VS Code user settings folder when it doesn't exist on Linux" {
  uname() { echo Linux; }
  run dot-setup-vscode
  [ -d "$HOME/.config/Code/User" ]
}

@test "dot-setup-vscode: copies vscode/settings.json into the VS Code user settings folder on macOS" {
  uname() { echo Darwin; }
  echo '{"marker": true}' > "$HOME/dotfiles/vscode/settings.json"
  run dot-setup-vscode
  [ "$(cat "$HOME/Library/Application Support/Code/User/settings.json")" = '{"marker": true}' ]
}

@test "dot-setup-vscode: copies vscode/settings.json into the VS Code user settings folder on Linux" {
  uname() { echo Linux; }
  echo '{"marker": true}' > "$HOME/dotfiles/vscode/settings.json"
  run dot-setup-vscode
  [ "$(cat "$HOME/.config/Code/User/settings.json")" = '{"marker": true}' ]
}

@test "dot-setup-vscode: replaces an existing VS Code settings.json on macOS" {
  uname() { echo Darwin; }
  mkdir -p "$HOME/Library/Application Support/Code/User"
  echo "old" > "$HOME/Library/Application Support/Code/User/settings.json"
  run dot-setup-vscode
  run cmp "$HOME/dotfiles/vscode/settings.json" "$HOME/Library/Application Support/Code/User/settings.json"
  [ "$status" -eq 0 ]
}

@test "dot-setup-vscode: replaces an existing VS Code settings.json on Linux" {
  uname() { echo Linux; }
  mkdir -p "$HOME/.config/Code/User"
  echo "old" > "$HOME/.config/Code/User/settings.json"
  run dot-setup-vscode
  run cmp "$HOME/dotfiles/vscode/settings.json" "$HOME/.config/Code/User/settings.json"
  [ "$status" -eq 0 ]
}

@test "dot-setup-vscode: prints the step messages in order on macOS" {
  uname() { echo Darwin; }
  run dot-setup-vscode
  [ "$output" = "$(
    printf -- '-> Installing VS Code extension %s...\n' "${extensions[@]}"
    echo "-> Copying VS Code settings..."
  )" ]
}

@test "dot-setup-vscode: prints the step messages in order on Linux" {
  uname() { echo Linux; }
  run dot-setup-vscode
  [ "$output" = "$(
    printf -- '-> Installing VS Code extension %s...\n' "${extensions[@]}"
    echo "-> Copying VS Code settings..."
  )" ]
}

@test "dot-setup-vscode: installs every VS Code extension in vscode/extensions.txt in zsh on macOS" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; uname() { echo Darwin; }; code() { echo "code $*" >> "$calls"; }; dot-setup-vscode' _ "$profile" "$calls"
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf 'code --install-extension %s\n' "${extensions[@]}")" ]
}

@test "dot-setup-vscode: installs the clean VS Code extensions from vscode/extensions.txt with blank lines, spaces, tabs and Windows line endings in zsh on macOS" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  printf 'ms-python.python\r\n\r\n \t \r\n \tgolang.go\t \r\nanthropic.claude-code' > "$HOME/dotfiles/vscode/extensions.txt"
  run zsh -c 'source "$1"; calls="$2"; uname() { echo Darwin; }; code() { echo "code $*" >> "$calls"; }; dot-setup-vscode' _ "$profile" "$calls"
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf '%s\n' "code --install-extension ms-python.python" "code --install-extension golang.go" "code --install-extension anthropic.claude-code")" ]
}

@test "dot-setup-vscode: still copies the VS Code settings when vscode/extensions.txt is missing in zsh on macOS" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  rm "$HOME/dotfiles/vscode/extensions.txt"
  run zsh -c 'source "$1"; calls="$2"; uname() { echo Darwin; }; code() { echo "code $*" >> "$calls"; }; dot-setup-vscode' _ "$profile" "$calls"
  run cmp "$HOME/dotfiles/vscode/settings.json" "$HOME/Library/Application Support/Code/User/settings.json"
  [ "$status" -eq 0 ]
}

@test "dot-setup-vscode: installs every VS Code extension in vscode/extensions.txt in zsh on Linux" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; uname() { echo Linux; }; code() { echo "code $*" >> "$calls"; }; dot-setup-vscode' _ "$profile" "$calls"
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf 'code --install-extension %s\n' "${extensions[@]}")" ]
}

@test "dot-setup-vscode: installs the clean VS Code extensions from vscode/extensions.txt with blank lines, spaces, tabs and Windows line endings in zsh on Linux" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  printf 'ms-python.python\r\n\r\n \t \r\n \tgolang.go\t \r\nanthropic.claude-code' > "$HOME/dotfiles/vscode/extensions.txt"
  run zsh -c 'source "$1"; calls="$2"; uname() { echo Linux; }; code() { echo "code $*" >> "$calls"; }; dot-setup-vscode' _ "$profile" "$calls"
  run grep "^code --install-extension " "$calls"
  [ "$output" = "$(printf '%s\n' "code --install-extension ms-python.python" "code --install-extension golang.go" "code --install-extension anthropic.claude-code")" ]
}

@test "dot-setup-vscode: still copies the VS Code settings when vscode/extensions.txt is missing in zsh on Linux" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  rm "$HOME/dotfiles/vscode/extensions.txt"
  run zsh -c 'source "$1"; calls="$2"; uname() { echo Linux; }; code() { echo "code $*" >> "$calls"; }; dot-setup-vscode' _ "$profile" "$calls"
  run cmp "$HOME/dotfiles/vscode/settings.json" "$HOME/.config/Code/User/settings.json"
  [ "$status" -eq 0 ]
}

@test "dot-upgrade-apps: runs brew update first on macOS" {
  uname() { echo Darwin; }
  run dot-upgrade-apps
  run head -n 1 "$calls"
  [ "$output" = "brew update" ]
}

@test "dot-upgrade-apps: runs brew upgrade after brew update on macOS" {
  uname() { echo Darwin; }
  run dot-upgrade-apps
  run head -n 2 "$calls"
  [ "$output" = "$(printf '%s\n' "brew update" "brew upgrade")" ]
}

@test "dot-upgrade-apps: runs yay -Syu first on Linux" {
  uname() { echo Linux; }
  run dot-upgrade-apps
  run head -n 1 "$calls"
  [ "$output" = "yay -Syu" ]
}

@test "dot-upgrade-apps: does not run yay on macOS" {
  uname() { echo Darwin; }
  run dot-upgrade-apps
  run grep -c "^yay" "$calls"
  [ "$output" = "0" ]
}

@test "dot-upgrade-apps: does not run brew on Linux" {
  uname() { echo Linux; }
  run dot-upgrade-apps
  run grep -c "^brew" "$calls"
  [ "$output" = "0" ]
}

@test "dot-upgrade-apps: runs claude update on macOS" {
  uname() { echo Darwin; }
  run dot-upgrade-apps
  run grep -cFx "claude update" "$calls"
  [ "$output" = "1" ]
}

@test "dot-upgrade-apps: runs claude update on Linux" {
  uname() { echo Linux; }
  run dot-upgrade-apps
  run grep -cFx "claude update" "$calls"
  [ "$output" = "1" ]
}

@test "dot-upgrade-apps: runs uv self update on macOS" {
  uname() { echo Darwin; }
  run dot-upgrade-apps
  run grep -cFx "uv self update" "$calls"
  [ "$output" = "1" ]
}

@test "dot-upgrade-apps: runs uv self update on Linux" {
  uname() { echo Linux; }
  run dot-upgrade-apps
  run grep -cFx "uv self update" "$calls"
  [ "$output" = "1" ]
}

@test "dot-upgrade-apps: runs codegraph upgrade on macOS" {
  uname() { echo Darwin; }
  run dot-upgrade-apps
  run grep -cFx "codegraph upgrade" "$calls"
  [ "$output" = "1" ]
}

@test "dot-upgrade-apps: runs codegraph upgrade on Linux" {
  uname() { echo Linux; }
  run dot-upgrade-apps
  run grep -cFx "codegraph upgrade" "$calls"
  [ "$output" = "1" ]
}

@test "dot-upgrade-apps: runs rustup update on macOS" {
  uname() { echo Darwin; }
  run dot-upgrade-apps
  run grep -cFx "rustup update" "$calls"
  [ "$output" = "1" ]
}

@test "dot-upgrade-apps: runs rustup update on Linux" {
  uname() { echo Linux; }
  run dot-upgrade-apps
  run grep -cFx "rustup update" "$calls"
  [ "$output" = "1" ]
}

@test "dot-upgrade-apps: runs uv python upgrade on macOS" {
  uname() { echo Darwin; }
  run dot-upgrade-apps
  run grep -cFx "uv python upgrade" "$calls"
  [ "$output" = "1" ]
}

@test "dot-upgrade-apps: runs uv python upgrade on Linux" {
  uname() { echo Linux; }
  run dot-upgrade-apps
  run grep -cFx "uv python upgrade" "$calls"
  [ "$output" = "1" ]
}

@test "dot-upgrade-apps: runs code --update-extensions on macOS" {
  uname() { echo Darwin; }
  run dot-upgrade-apps
  run grep -cFx "code --update-extensions" "$calls"
  [ "$output" = "1" ]
}

@test "dot-upgrade-apps: runs code --update-extensions on Linux" {
  uname() { echo Linux; }
  run dot-upgrade-apps
  run grep -cFx "code --update-extensions" "$calls"
  [ "$output" = "1" ]
}

@test "dot-upgrade-apps: runs the steps in order, after the package manager upgrade on macOS" {
  uname() { echo Darwin; }
  run dot-upgrade-apps
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "brew update" "brew upgrade" "claude update" "uv self update" "codegraph upgrade" "rustup update" "uv python upgrade" "code --update-extensions")" ]
}

@test "dot-upgrade-apps: runs the steps in order, after the package manager upgrade on Linux" {
  uname() { echo Linux; }
  run dot-upgrade-apps
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "yay -Syu" "claude update" "uv self update" "codegraph upgrade" "rustup update" "uv python upgrade" "code --update-extensions")" ]
}

@test "dot-upgrade-apps: keeps going when a step fails on macOS" {
  uname() { echo Darwin; }
  brew() { echo "brew $*" >> "$calls"; return 1; }
  claude() { echo "claude $*" >> "$calls"; return 1; }
  uv() { echo "uv $*" >> "$calls"; return 1; }
  codegraph() { echo "codegraph $*" >> "$calls"; return 1; }
  rustup() { echo "rustup $*" >> "$calls"; return 1; }
  code() { echo "code $*" >> "$calls"; return 1; }
  run dot-upgrade-apps
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "brew update" "brew upgrade" "claude update" "uv self update" "codegraph upgrade" "rustup update" "uv python upgrade" "code --update-extensions")" ]
}

@test "dot-upgrade-apps: keeps going when a step fails on Linux" {
  uname() { echo Linux; }
  yay() { echo "yay $*" >> "$calls"; return 1; }
  claude() { echo "claude $*" >> "$calls"; return 1; }
  uv() { echo "uv $*" >> "$calls"; return 1; }
  codegraph() { echo "codegraph $*" >> "$calls"; return 1; }
  rustup() { echo "rustup $*" >> "$calls"; return 1; }
  code() { echo "code $*" >> "$calls"; return 1; }
  run dot-upgrade-apps
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "yay -Syu" "claude update" "uv self update" "codegraph upgrade" "rustup update" "uv python upgrade" "code --update-extensions")" ]
}

@test "dot-upgrade-apps: prints the step messages in order on macOS" {
  uname() { echo Darwin; }
  run dot-upgrade-apps
  [ "$output" = "$(printf '%s\n' "-> Upgrading all Homebrew apps..." "-> Upgrading Claude Code..." "-> Upgrading uv..." "-> Upgrading CodeGraph..." "-> Upgrading Rust..." "-> Upgrading Python installed by uv..." "-> Upgrading VS Code extensions...")" ]
}

@test "dot-upgrade-apps: prints the step messages in order on Linux" {
  uname() { echo Linux; }
  run dot-upgrade-apps
  [ "$output" = "$(printf '%s\n' "-> Upgrading all Arch packages..." "-> Upgrading Claude Code..." "-> Upgrading uv..." "-> Upgrading CodeGraph..." "-> Upgrading Rust..." "-> Upgrading Python installed by uv..." "-> Upgrading VS Code extensions...")" ]
}

@test "dot-upgrade-apps: runs every upgrade step in order in zsh on macOS" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; uname() { echo Darwin; }; brew() { echo "brew $*" >> "$calls"; }; yay() { echo "yay $*" >> "$calls"; }; sudo() { echo "sudo $*" >> "$calls"; }; systemctl() { echo "systemctl $*" >> "$calls"; }; rustup() { echo "rustup $*" >> "$calls"; }; claude() { echo "claude $*" >> "$calls"; }; uv() { echo "uv $*" >> "$calls"; }; codegraph() { echo "codegraph $*" >> "$calls"; }; code() { echo "code $*" >> "$calls"; }; curl() { echo "curl $*" >> "$calls"; }; bash() { cat > /dev/null; echo bash "$@" >> "$calls"; }; sh() { cat > /dev/null; echo sh "$@" >> "$calls"; }; dot-upgrade-apps' _ "$profile" "$calls"
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "brew update" "brew upgrade" "claude update" "uv self update" "codegraph upgrade" "rustup update" "uv python upgrade" "code --update-extensions")" ]
}

@test "dot-upgrade-apps: runs every upgrade step in order in zsh on Linux" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  run zsh -c 'source "$1"; calls="$2"; uname() { echo Linux; }; brew() { echo "brew $*" >> "$calls"; }; yay() { echo "yay $*" >> "$calls"; }; sudo() { echo "sudo $*" >> "$calls"; }; systemctl() { echo "systemctl $*" >> "$calls"; }; rustup() { echo "rustup $*" >> "$calls"; }; claude() { echo "claude $*" >> "$calls"; }; uv() { echo "uv $*" >> "$calls"; }; codegraph() { echo "codegraph $*" >> "$calls"; }; code() { echo "code $*" >> "$calls"; }; curl() { echo "curl $*" >> "$calls"; }; bash() { cat > /dev/null; echo bash "$@" >> "$calls"; }; sh() { cat > /dev/null; echo sh "$@" >> "$calls"; }; dot-upgrade-apps' _ "$profile" "$calls"
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "yay -Syu" "claude update" "uv self update" "codegraph upgrade" "rustup update" "uv python upgrade" "code --update-extensions")" ]
}

@test "dot-venv: creates .venv in the current folder" {
  python3() { echo "$PWD: python3 $*" >> "$calls"; make_fake_venv; }
  run dot-venv
  run head -n 1 "$calls"
  [ "$output" = "$work: python3 -m venv .venv" ]
}

@test "dot-venv: creates .venv with python3 -m venv .venv" {
  run dot-venv
  run head -n 1 "$calls"
  [ "$output" = "python3 -m venv .venv" ]
}

@test "dot-venv: prints Failed to create virtual environment. when creating it fails" {
  python3() { echo "python3 $*" >> "$calls"; make_fake_venv; return 1; }
  run dot-venv
  [ "${lines[1]}" = "Failed to create virtual environment." ]
}

@test "dot-venv: returns 1 when creating .venv fails" {
  python3() { echo "python3 $*" >> "$calls"; make_fake_venv; return 1; }
  run dot-venv
  [ "$status" -eq 1 ]
}

@test "dot-venv: does not upgrade pip when creating it fails" {
  python3() { echo "python3 $*" >> "$calls"; make_fake_venv; return 1; }
  run dot-venv
  run grep -c "pip install --upgrade pip" "$calls"
  [ "$output" = "0" ]
}

@test "dot-venv: does not install packages when creating it fails" {
  python3() { echo "python3 $*" >> "$calls"; make_fake_venv; return 1; }
  touch requirements.txt
  run dot-venv
  run grep -c "pip install -r" "$calls"
  [ "$output" = "0" ]
}

@test "dot-venv: does not activate when creating it fails" {
  python3() { echo "python3 $*" >> "$calls"; make_fake_venv; return 1; }
  dot-venv || true
  [ -z "${VIRTUAL_ENV:-}" ]
}

@test "dot-venv: uses .venv/bin/python" {
  touch requirements.txt
  run dot-venv
  run grep -c "^\.venv/bin/python -m pip install " "$calls"
  [ "$output" = "2" ]
}

@test "dot-venv: upgrades pip quietly with the .venv Python" {
  run dot-venv
  run grep -cFx ".venv/bin/python -m pip install --upgrade pip --quiet" "$calls"
  [ "$output" = "1" ]
}

@test "dot-venv: installs requirements.txt with the .venv Python when it exists" {
  touch requirements.txt
  run dot-venv
  run grep -cFx ".venv/bin/python -m pip install -r requirements.txt" "$calls"
  [ "$output" = "1" ]
}

@test "dot-venv: prints No requirements.txt found. Skipping package installation. when it doesn't exist" {
  run dot-venv
  [ "${lines[2]}" = "-> No requirements.txt found. Skipping package installation." ]
}

@test "dot-venv: does not install packages when requirements.txt doesn't exist" {
  run dot-venv
  run grep -c "pip install -r" "$calls"
  [ "$output" = "0" ]
}

@test "dot-venv: activates .venv in the calling shell, so it stays active after the function returns" {
  dot-venv
  [ "$VIRTUAL_ENV" = "$work/.venv" ]
}

@test "dot-venv: activates with .venv/bin/activate" {
  run dot-venv
  run tail -n 1 "$calls"
  [ "$output" = "sourced .venv/bin/activate" ]
}

@test "dot-venv: prints the step messages in order" {
  touch requirements.txt
  run dot-venv
  [ "$output" = "$(printf '%s\n' "-> Creating virtual environment (.venv)..." "-> Upgrading pip..." "-> Installing dependencies from requirements.txt..." "-> Activating virtual environment...")" ]
}

@test "dot-venv: creates, sets up and activates .venv in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  make_fake_venv
  run zsh -c 'source "$1"; calls="$2"; python3() { echo "python3 $*" >> "$calls"; }; dot-venv' _ "$profile" "$calls"
  run cat "$calls"
  [ "$output" = "$(printf '%s\n' "python3 -m venv .venv" ".venv/bin/python -m pip install --upgrade pip --quiet" "sourced .venv/bin/activate")" ]
}

@test "dot-venv: keeps .venv active after the function returns in zsh" {
  command -v zsh > /dev/null || skip "zsh is not installed"
  make_fake_venv
  run zsh -c 'source "$1"; python3() { :; }; dot-venv > /dev/null; print -r -- "$VIRTUAL_ENV"' _ "$profile"
  [ "$output" = "$work/.venv" ]
}
