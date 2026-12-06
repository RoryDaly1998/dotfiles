# Repo rules

- Keep everything as simple as possible. Implement exactly what is asked: no extra options, flags, aliases or features that haven't been discussed.
- Every function exists in both `profile.ps1` (Windows) and `profile.sh` (macOS/Linux, bash and zsh), with the same behaviour and the same printed messages.
- Every function prints a `-> ...` line before each step it runs, so it's clear what it's doing. Simple aliases (like `view-dotfiles`) don't print. PowerShell aliases can't take arguments, so on Windows these are one-line functions.
- Order both profile files with aliases first, then functions, each group in alphabetical order. In `profile.ps1`, the one-line functions that stand in for aliases count as aliases.
- When a function is added, renamed or removed, update `lsfunc` in both profiles and the command table in `README.md`.
- `profile.sh` assumes the repo is cloned to `~/dotfiles`.
- Python project template: everything in `templates/python/files/` is copied verbatim into new projects; `templates/python/pyproject.append.toml` is appended to the project's `pyproject.toml`.
- Test changes in a scratch folder: dot-source `profile.ps1` in `powershell -NoProfile`, and source `profile.sh` in bash (run `bash -n profile.sh` first). Never run `commit` to test, because it pushes.
