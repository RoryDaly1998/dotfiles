# Repo rules

- Keep everything as simple as possible. Implement exactly what is asked: no extra options, flags, aliases or features that haven't been discussed.
- Every function exists in both `profile.ps1` (Windows) and `profile.sh` (macOS/Linux, bash and zsh), with the same behaviour and the same printed messages. The exception is behaviour that comes from the shell itself, such as PowerShell matching parameter names in any letter case: don't add code to make one profile copy the other's shell behaviour.
- Every function prints a `-> ...` line before each step it runs, so it's clear what it's doing. Simple aliases (like `dot-view`) don't print. PowerShell aliases can't take arguments, so on Windows these are one-line functions.
- Order both profile files with aliases first, then functions, each group in alphabetical order. In `profile.ps1`, the one-line functions that stand in for aliases count as aliases.
- When a function is added, renamed or removed, update `dot-help` in both profiles and the command table in `README.md`.
- `profile.sh` must run in both bash and zsh. `profile.ps1` must run in both Windows PowerShell 5.1 and PowerShell 7.
- Command names start with `dot-` and are short, lowercase and hyphenated (`dot-new-python`, `dot-upgrade-apps`) in both profiles, not PowerShell's Verb-Noun style.
- PSScriptAnalyzer warnings to ignore, because they conflict with these rules: `Write-Host` for progress messages, non Verb-Noun command names, and the official `irm ... | iex` installer one-liners.
- `profile.sh` assumes the repo is cloned to `~/dotfiles`.
- Project templates: `dot-new-python` and `dot-new-shell` copy `templates/common/files/` (files shared by every project type) and then `templates/<language>/files/` verbatim into the new project. `dot-new-python` also appends `templates/python/pyproject.append.toml` to the project's `pyproject.toml`. `dot-publish-repo -public` copies `templates/public/LICENSE` (the MIT licence, with `[year]` replaced by the current year) into a project that has no `LICENSE` and commits it before creating the repo.
- Test changes in a scratch folder: dot-source `profile.ps1` in `powershell -NoProfile`, and source `profile.sh` in bash (run `bash -n profile.sh` first). Never run `dot-commit`, `dot-publish-repo`, `dot-setup-computer` or `dot-upgrade-apps` for real to test them, because they push, install or upgrade; use stubs.
