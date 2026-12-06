#!/usr/bin/env bash
# Bootstrap macOS / Linux:
#   1. clones this repo to ~/dotfiles (or pulls if it's already there)
#   2. hooks shell/aliases.sh into ~/.bashrc and ~/.zshrc
#
# On a brand-new machine (change the URL to your repo):
#   curl -fsSL https://raw.githubusercontent.com/<your-username>/dotfiles/main/install.sh | bash
set -euo pipefail

REPO_URL="https://github.com/<your-username>/dotfiles.git"
DEST="$HOME/dotfiles"

if ! command -v git >/dev/null 2>&1; then
  case "$(uname -s)" in
    Darwin) xcode-select --install || true; echo "Re-run once the git/Xcode tools install finishes."; exit 0 ;;
    Linux)  sudo apt-get update && sudo apt-get install -y git ;;
  esac
fi

if [ -d "$DEST/.git" ]; then
  git -C "$DEST" pull --ff-only
else
  git clone "$REPO_URL" "$DEST"
fi

HOOK='[ -f "$HOME/dotfiles/shell/aliases.sh" ] && . "$HOME/dotfiles/shell/aliases.sh"'
for rc in "$HOME/.bashrc" "$HOME/.zshrc"; do
  touch "$rc"
  if ! grep -qF "$HOOK" "$rc"; then
    printf '\n%s\n' "$HOOK" >> "$rc"
    echo "Hooked $rc"
  fi
done

echo
echo "Done. Open a new terminal, then run 'setup-machine' to install your tools."
