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
dot-new-python <name>  New uv project with the Python template, ruff, ty, pytest and pytest-mock
dot-new-shell <name>   New shell project with git and the shell template
dot-publish-repo       Create a GitHub repo named after this folder and push to it (private, or -public)
dot-python-check       Run pytest, ty and ruff in the current project
dot-setup-computer     Install dev apps, VS Code extensions and VS Code settings
dot-upgrade-apps       Upgrade all installed apps, tools and VS Code extensions
dot-view               Open this dotfiles repo in VS Code
dot-help               Show this list
LIST
}


dot-new-python() {
  if [ -z "$1" ]; then echo "Usage: dot-new-python <name>"; return 1; fi
  local template="$HOME/dotfiles/templates/python"

  echo "-> Running uv init $1 (creates the folder and a git repo)..."
  uv init "$1" || return 1

  echo "-> Moving into $1..."
  cd "$1" || return 1

  echo "-> Copying template files..."
  cp -R "$HOME/dotfiles/templates/common/files/." .
  cp -R "$template/files/." .

  echo "-> Adding tool config to pyproject.toml..."
  cat "$template/pyproject.append.toml" >> pyproject.toml

  echo "-> Installing dev dependencies..."
  uv add --dev ruff ty pytest pytest-mock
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
  cp -R "$HOME/dotfiles/templates/shell/files/." .
}


dot-publish-repo() {
  local name visibility=private
  name="$(basename "$PWD")"
  if [ "$1" = "-public" ]; then visibility=public; fi

  echo "-> Creating $visibility GitHub repo '$name' and pushing to it..."
  gh repo create "$name" --source=. "--$visibility" --push
}


dot-python-check() {
  echo "-> Running pytest..."
  uv run pytest

  echo "-> Running ty check..."
  uv run ty check

  echo "-> Running ruff check..."
  uv run ruff check

  echo "-> Running ruff format check..."
  uv run ruff format --check
}


dot-setup-computer() {
  local mac_apps=(
    git gh claude postman visual-studio-code docker-desktop drawio cloc postgresql@18
    node go slack microsoft-teams protonvpn zoom unity-hub spotify hashicorp/tap/terraform google-chrome
    shellcheck bats-core camunda-modeler
  )
  local arch_apps=(
    github-cli postman-bin visual-studio-code-bin docker docker-compose drawio-desktop
    cloc postgresql rustup base-devel nodejs npm go slack-desktop teams-for-linux-bin
    proton-vpn-gtk-app zoom unityhub spotify-launcher terraform google-chrome
    shellcheck bats camunda-modeler-bin
  )
  local extensions=(
    anthropic.claude-code coderabbit.coderabbit-vscode fastapilabs.fastapi-vscode
    hediet.vscode-drawio ms-python.python ms-toolsai.jupyter charliermarsh.ruff astral-sh.ty
    rust-lang.rust-analyzer golang.go ms-azuretools.vscode-containers github.vscode-pull-request-github
    pustelto.bracketeer ms-vscode.powershell mads-hartmann.bash-ide-vscode mechatroner.rainbow-csv
    github.vscode-github-actions
  )

  if [ "$(uname -s)" = "Darwin" ]; then
    if ! command -v brew >/dev/null; then
      echo "-> Installing Homebrew..."
      /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
      # shellcheck disable=SC2016
      echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
      eval "$(/opt/homebrew/bin/brew shellenv)"
    fi

    for app in "${mac_apps[@]}"; do
      echo "-> Installing $app..."
      brew install "$app"
    done

    echo "-> Putting Postgres on PATH and starting it..."
    brew link --force postgresql@18
    brew services start postgresql@18

    echo "-> Installing Rust..."
    curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
  else
    for app in "${arch_apps[@]}"; do
      echo "-> Installing $app..."
      yay -S --needed --noconfirm "$app"
    done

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

  echo "-> Installing Python with uv..."
  "$HOME/.local/bin/uv" python install --default

  for extension in "${extensions[@]}"; do
    echo "-> Installing VS Code extension $extension..."
    code --install-extension "$extension"
  done

  echo "-> Copying VS Code settings..."
  local vscode_user="$HOME/.config/Code/User"
  if [ "$(uname -s)" = "Darwin" ]; then
    vscode_user="$HOME/Library/Application Support/Code/User"
  fi
  mkdir -p "$vscode_user"
  cp "$HOME/dotfiles/vscode/settings.json" "$vscode_user/settings.json"

  echo "-> Making main the default branch name for new git repos..."
  git config --global init.defaultBranch main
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
