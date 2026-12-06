#!/usr/bin/env bash
# Installs the standard toolset on macOS (Homebrew) or Debian/Ubuntu Linux (apt).
# Safe to re-run.
set -euo pipefail

DOTFILES="${DOTFILES:-$HOME/dotfiles}"
have() { command -v "$1" >/dev/null 2>&1; }

case "$(uname -s)" in
  Darwin)
    if ! have brew; then
      echo "[install] Homebrew"
      /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
      eval "$(/opt/homebrew/bin/brew shellenv 2>/dev/null || /usr/local/bin/brew shellenv)"
    fi
    brew bundle --file="$DOTFILES/setup/Brewfile"
    ;;

  Linux)
    if ! have apt-get; then
      echo "This script supports apt-based distros (Debian/Ubuntu). Edit setup.sh for others." >&2
      exit 1
    fi
    sudo apt-get update
    sudo apt-get install -y git curl ca-certificates build-essential gh

    if ! have docker; then
      echo "[install] Docker Engine"
      curl -fsSL https://get.docker.com | sudo sh
      sudo usermod -aG docker "$USER"   # takes effect after you log out and back in
    fi

    if ! have uv; then
      echo "[install] uv"
      curl -LsSf https://astral.sh/uv/install.sh | sh
    fi
    ;;

  *)
    echo "Unsupported OS: $(uname -s)" >&2
    exit 1
    ;;
esac

# Rust (same installer on macOS and Linux)
if ! have rustup && [ ! -x "$HOME/.cargo/bin/rustup" ]; then
  echo "[install] Rust (rustup)"
  curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
fi

# Python via uv
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
echo "[python] installing latest Python via uv"
uv python install

echo
echo "Done. Open a new terminal so PATH changes apply."
