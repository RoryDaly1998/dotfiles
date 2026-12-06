# Shared aliases for bash and zsh (macOS + Linux).
# Your ~/.bashrc / ~/.zshrc just sources this file.

: "${DOTFILES:=$HOME/dotfiles}"
export DOTFILES

# ---------------------------------------------------------------------------
# Aliases
# ---------------------------------------------------------------------------
alias g='git'
alias gst='git status'
alias glog='git log --oneline --graph --decorate -20'
alias ll='ls -lah'
alias up='cd ..'
alias reload='exec "$SHELL" -l'

# Paste your existing aliases/functions below this line.


# ---------------------------------------------------------------------------
# uvnew: `uv init` + copy the Python template into the new project
#   uvnew my-project               -> app layout (main.py)
#   uvnew my-lib lib               -> src/ layout library
#   uvnew my-cli package           -> src/ layout with a console script
#   uvnew my-project app 3.12      -> pin a Python version
# ---------------------------------------------------------------------------
uvnew() {
  if [ -z "$1" ]; then
    echo "usage: uvnew <name> [app|lib|package] [python-version]"
    return 1
  fi
  local name="$1" kind="${2:-app}" py="$3"
  local tpl="$DOTFILES/templates/python"

  case "$kind" in app|lib|package) ;; *) echo "kind must be app, lib or package"; return 1 ;; esac
  [ -d "$tpl" ] || { echo "Template not found: $tpl"; return 1; }
  [ -e "$name" ] && { echo "'$name' already exists"; return 1; }

  local args=(init "$name" "--$kind")
  [ -n "$py" ] && args+=(--python "$py")
  uv "${args[@]}" || return

  cd "$name" || return
  cp -R "$tpl/files/." .
  cat "$tpl/pyproject.append.toml" >> pyproject.toml

  local deps
  deps=$(grep -v '^[[:space:]]*$' "$tpl/dev-dependencies.txt" | tr '\n' ' ')
  # shellcheck disable=SC2086
  [ -n "$deps" ] && uv add --dev $deps

  printf '\nCreated %s. Run tests with: uv run pytest\n' "$name"
}

# setup-machine: install the standard toolset (detects macOS vs Linux)
setup-machine() {
  bash "$DOTFILES/setup/setup.sh" "$@"
}

# Pull the latest dotfiles and reload
update-dotfiles() {
  git -C "$DOTFILES" pull --ff-only && . "$DOTFILES/shell/aliases.sh"
}
