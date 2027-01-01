alias dot-view='code ~/dotfiles'


dot-commit() {
  if [ -z "$1" ]; then echo "Usage: dot-commit \"message\""; return 1; fi

  echo "-> Pulling latest changes..."
  git pull || { echo "Git pull failed. Aborting."; return 1; }

  echo "-> Staging all changes..."
  git add .

  echo "-> Committing with message: '$1'..."
  git commit -m "$1" || { echo "Git commit failed or nothing to commit. Aborting."; return 1; }

  echo "-> Pushing to remote..."
  git push
}


dot-help() {
  cat <<'LIST'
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
LIST
}


dot-new-python() {
  if [ -z "$1" ]; then echo "Usage: dot-new-python <name>"; return 1; fi
  local template="$HOME/dotfiles/templates/python"

  echo "-> Running uv init $1..."
  uv init "$1" || return 1

  echo "-> Moving into $1..."
  cd "$1" || return 1

  echo "-> Running git init..."
  git init

  echo "-> Copying template files..."
  cp -R "$HOME/dotfiles/templates/common/files/." .
  cp -R "$template/files/." .

  echo "-> Adding tool config to pyproject.toml..."
  cat "$template/pyproject.append.toml" >> pyproject.toml

  echo "-> Installing dev dependencies..."
  uv add --dev ruff ty pytest pytest-mock pytest-cov
}


dot-new-shell() {
  if [ -z "$1" ]; then echo "Usage: dot-new-shell <name>"; return 1; fi

  echo "-> Creating folder $1..."
  mkdir "$1" || return 1

  echo "-> Moving into $1..."
  cd "$1" || return 1

  echo "-> Running git init..."
  git init

  echo "-> Copying template files..."
  cp -R "$HOME/dotfiles/templates/common/files/." .
}


dot-publish-repo() {
  local name visibility=private licence
  name="$(basename "$PWD")"
  if [ "$1" = "-public" ]; then visibility=public; fi

  echo "-> Running git init..."
  git init

  if ! git rev-parse --verify --quiet HEAD > /dev/null; then
    echo "-> Making the initial commit..."
    git add .
    git commit -m "Initial commit." || { echo "Git commit failed. Aborting."; return 1; }
  fi

  if [ "$visibility" = public ] && [ ! -e LICENSE ]; then
    echo "-> Adding the MIT licence..."
    # Read into a variable first so a missing template doesn't leave an empty LICENSE behind.
    licence="$(sed "s/\[year\]/$(date +%Y)/g" "$HOME/dotfiles/templates/public/LICENSE")" || return 1
    printf '%s\n' "$licence" > LICENSE

    echo "-> Committing the licence..."
    git add LICENSE
    git commit -m "Add MIT licence" -- LICENSE || { echo "Git commit failed. Aborting."; return 1; }
  fi

  echo "-> Creating $visibility GitHub repo '$name' and pushing to it..."
  gh repo create "$name" --source=. "--$visibility" --push
}


dot-python-check() {
  echo "-> Running pytest with coverage..."
  uv run pytest --cov

  echo "-> Running ty check..."
  uv run ty check

  echo "-> Running ruff check..."
  uv run ruff check

  echo "-> Running ruff format check..."
  uv run ruff format --check
}


dot-setup-claude() {
  local folder merged current='{}' settings="$HOME/.claude/settings.json"

  for folder in agents skills hooks scripts review_history; do
    echo "-> Copying Claude Code $folder..."
    mkdir -p "$HOME/.claude/$folder"
    cp -R "$HOME/dotfiles/claude/$folder/." "$HOME/.claude/$folder" || { echo "Copying Claude Code $folder failed. Aborting."; return 1; }
  done

  # With the hook in the settings but no script to run, Claude Code blocks every file read and shell command.
  if [ ! -e "$HOME/.claude/hooks/block-env-files.py" ]; then echo "The hook script block-env-files.py is missing, so the Claude Code settings were left unchanged. Aborting."; return 1; fi

  if ! command -v jq >/dev/null; then echo "jq is not installed, so the Claude Code settings were left unchanged. Install it, then run dot-setup-claude again."; return 1; fi

  echo "-> Merging Claude Code settings..."
  if [ -e "$settings" ]; then current="$(cat "$settings")"; fi
  # -s reads the whole input as one list, so an empty file is an error instead of producing empty settings.
  merged="$(printf '%s\n' "$current" | jq -s --slurpfile repo "$HOME/dotfiles/claude/settings.json" '
    if map(type) == ["object"] then .[0] else error("not a JSON object") end
    | .env += ($repo[0].env // {})
    | .hooks += {}
    | .permissions += {}
    | reduce ($repo[0].hooks // {} | to_entries[]) as $event (.;
        [$event.value[].hooks[].command | values] as $commands
        | .hooks[$event.key] = (
            (.hooks[$event.key] // []
              | map(.hooks |= map(select(.command | IN($commands[]) | not)))
              | map(select(.hooks != [])))
            + $event.value
          )
      )
    | reduce ($repo[0].permissions // {} | to_entries[]) as $list (.;
        (.permissions[$list.key] // []) as $rules
        | .permissions[$list.key] = $rules + ($list.value - $rules)
      )
  ')" || { echo "Merging failed, so ~/.claude/settings.json was left unchanged. Check that it and the repo's claude/settings.json hold valid settings, then run dot-setup-claude again."; return 1; }
  printf '%s\n' "$merged" > "$settings"

  if [ ! -x "$HOME/.local/bin/codegraph" ]; then echo "CodeGraph is not installed, so it was not set up in Claude Code. Install it, then run dot-setup-claude again."; return 1; fi

  # codegraph install reports the install straight away, unless telemetry is already off.
  echo "-> Turning off CodeGraph telemetry..."
  "$HOME/.local/bin/codegraph" telemetry off

  echo "-> Setting up CodeGraph in Claude Code..."
  "$HOME/.local/bin/codegraph" install --target claude --location global --yes
}


dot-setup-computer() {
  local app

  if [ "$(uname -s)" = "Darwin" ]; then
    if ! command -v brew >/dev/null; then
      echo "-> Installing Homebrew..."
      /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
      # shellcheck disable=SC2016
      echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
      eval "$(/opt/homebrew/bin/brew shellenv)"
    fi

    # Read through fd 3 so installers can still prompt on stdin. tr drops Windows line endings, IFS trims spaces
    # and tabs, and the || [ -n ] check keeps a last line with no newline.
    while IFS=$' \t' read -r app <&3 || [ -n "$app" ]; do
      [ -n "$app" ] || continue
      echo "-> Installing $app..."
      brew install "$app"
    done 3< <(tr -d '\r' < "$HOME/dotfiles/apps/brew.txt")

    echo "-> Putting Postgres on PATH and starting it..."
    brew link --force postgresql@18
    brew services start postgresql@18

    echo "-> Installing Rust..."
    curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
  else
    while IFS=$' \t' read -r app <&3 || [ -n "$app" ]; do
      [ -n "$app" ] || continue
      echo "-> Installing $app..."
      yay -S --needed --noconfirm "$app"
    done 3< <(tr -d '\r' < "$HOME/dotfiles/apps/yay.txt")

    echo "-> Starting Docker and letting you use it without sudo..."
    sudo systemctl enable --now docker
    sudo usermod -aG docker "$USER"

    echo "-> Setting up and starting Postgres..."
    sudo test -d /var/lib/postgres/data/base || sudo -u postgres initdb -D /var/lib/postgres/data
    sudo systemctl enable --now postgresql

    echo "-> Installing the stable Rust toolchain..."
    rustup default stable
  fi

  echo "-> Installing Claude Code CLI..."
  curl -fsSL https://claude.ai/install.sh | bash

  echo "-> Installing uv..."
  curl -LsSf https://astral.sh/uv/install.sh | sh

  echo "-> Installing CodeGraph..."
  curl -fsSL https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.sh | sh

  echo "-> Installing Python with uv..."
  "$HOME/.local/bin/uv" python install --default

  dot-setup-claude
  dot-setup-vscode

  echo "-> Making main the default branch name for new git repos..."
  git config --global init.defaultBranch main
}


dot-setup-vscode() {
  local extension

  # Read the same way as the app lists in dot-setup-computer.
  while IFS=$' \t' read -r extension <&3 || [ -n "$extension" ]; do
    [ -n "$extension" ] || continue
    echo "-> Installing VS Code extension $extension..."
    code --install-extension "$extension"
  done 3< <(tr -d '\r' < "$HOME/dotfiles/vscode/extensions.txt")

  echo "-> Copying VS Code settings..."
  local vscode_user="$HOME/.config/Code/User"
  if [ "$(uname -s)" = "Darwin" ]; then
    vscode_user="$HOME/Library/Application Support/Code/User"
  fi
  mkdir -p "$vscode_user"
  cp "$HOME/dotfiles/vscode/settings.json" "$vscode_user/settings.json"
}


dot-upgrade-apps() {
  if [ "$(uname -s)" = "Darwin" ]; then
    echo "-> Upgrading all Homebrew apps..."
    brew update
    brew upgrade
  else
    echo "-> Upgrading all Arch packages..."
    yay -Syu
  fi

  echo "-> Upgrading Claude Code..."
  claude update

  echo "-> Upgrading uv..."
  uv self update

  echo "-> Upgrading CodeGraph..."
  codegraph upgrade

  echo "-> Upgrading Rust..."
  rustup update

  echo "-> Upgrading Python installed by uv..."
  uv python upgrade

  echo "-> Upgrading VS Code extensions..."
  code --update-extensions
}


dot-venv() {
  echo "-> Creating virtual environment (.venv)..."
  python3 -m venv .venv || { echo "Failed to create virtual environment."; return 1; }

  echo "-> Upgrading pip..."
  .venv/bin/python -m pip install --upgrade pip --quiet

  if [ -f requirements.txt ]; then
    echo "-> Installing dependencies from requirements.txt..."
    .venv/bin/python -m pip install -r requirements.txt
  else
    echo "-> No requirements.txt found. Skipping package installation."
  fi

  echo "-> Activating virtual environment..."
  # shellcheck disable=SC1091
  . .venv/bin/activate
}
