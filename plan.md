# Plan: make this repo public and usable by others

The goal is a public repo that shows off this work and that friends or colleagues can fork and use for their own setup. It stays a personal dotfiles repo: my own apps and settings stay in it, and other people change them in their fork.

The repo keeps the name `dotfiles`, and it is still cloned to `~/dotfiles`.

## Steps, in order

### 1. Add the `dot-` prefix to every command (done)

This groups the commands together, so typing `dot-` and pressing Tab lists them all. It also stops generic names like `commit` and `venv` from clashing with other tools or people's own commands.

| Now | Becomes |
|---|---|
| `commit` | `dot-commit` |
| `lsfunc` | `dot-help` |
| `new-python` | `dot-new-python` |
| `new-shell` | `dot-new-shell` |
| `publish-repo` | `dot-publish-repo` |
| `python-check` | `dot-python-check` |
| `setup-computer` | `dot-setup-computer` |
| `upgrade-apps` | `dot-upgrade-apps` |
| `venv` | `dot-venv` |
| `view-dotfiles` | `dot-view` |

Things to update:
- Both profiles (`profile.ps1` and `profile.sh`), keeping them in alphabetical order with aliases first.
- The help list printed by `dot-help`.
- The command table in `README.md`.
- The tests in `tests/`.
- The naming rule and command names in `CLAUDE.md`.

### 2. Move the app and extension lists into their own files (done)

At the moment the lists of apps and VS Code extensions sit inside `setup-computer` in both profiles. Move them into plain text files with one entry per line:

| File | Used on |
|---|---|
| `apps/brew.txt` | macOS |
| `apps/yay.txt` | Arch Linux |
| `apps/winget.txt` | Windows |
| `vscode/extensions.txt` | every system |

Each system gets its own app list because the same app often has a different name on each one. For example, the GitHub CLI is `gh` on macOS, `github-cli` on Arch and `GitHub.cli` on Windows. VS Code extensions have the same name everywhere, so they share one file.

The files hold my own apps, so `dot-setup-computer` works exactly as it does now. Someone who forks the repo just edits the text files instead of the code. Adding an app means adding a line to each of the three app files.

### 3. Stop `dot-setup-computer` overwriting VS Code settings

At the moment, every run copies `vscode/settings.json` over the VS Code settings on the machine. Any settings changed on that machine and not copied back into the repo are lost.

Change it to copy the settings only when the machine doesn't have a settings file yet. When one already exists, print a line saying it's being left alone.

### 4. Add a licence

Add a `LICENSE` file with the MIT licence. Without one, other people legally can't reuse the code.

### 5. Rewrite the README for other people

- **Getting started:** fork the repo first, then clone your fork to `~/dotfiles`. That way people can change the app lists and push to their own copy.
- **Make it yours:** explain that the app lists in `apps/`, the extensions in `vscode/extensions.txt`, the VS Code settings and the project templates are mine, and are meant to be edited.
- **What's opinionated:** a short warning section. `dot-commit` stages every change and pushes straight away. `dot-setup-computer` uses `sudo` and runs installer scripts downloaded from the internet.
- **Show it off:** add a badge showing the tests pass, and paste in the `dot-help` output so visitors can see the commands at a glance.
- Update the command table with the new names.

### 6. Make the repo public

Do this last, once the steps above are done.

## Decided against

- **A one-repo-public, one-repo-private setup.** It means syncing changes between two repos by hand, and the public one would fall behind. Nothing in the app lists is private.
- **A full command line tool, or a Go or Rust rewrite.** Most commands just run other programs, so a rewrite is a lot of work for little gain. Some commands also have to change folder or turn on a Python environment in the current terminal, which a separate program can't do. Only worth it as a learning project.
- **An `add-app` command.** Adding a line to a text file is just as easy.
- **An "upgrade apps that are already installed" flag on `dot-setup-computer`.** Running it again already skips or upgrades installed apps, and `dot-upgrade-apps` upgrades everything.
- **"Skip extensions" and "only extensions" flags.** If that's ever needed, a separate `dot-install-extensions` command would be simpler than flags.
- **Hiding my email address in the commit history.** I'm happy for it to be public.
