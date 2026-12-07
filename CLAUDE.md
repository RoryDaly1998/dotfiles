# Repo rules

- Keep everything as simple as possible. Implement exactly what is asked: no extra options, flags, aliases or features that haven't been discussed.
- Every function exists in both `profile.ps1` (Windows) and `profile.sh` (macOS/Linux, bash and zsh), with the same behaviour and the same printed messages. The exception is behaviour that comes from the shell itself, such as PowerShell matching parameter names in any letter case: don't add code to make one profile copy the other's shell behaviour.
- Every function prints a `-> ...` line before each step it runs, so it's clear what it's doing. Simple aliases (like `view-dotfiles`) don't print. PowerShell aliases can't take arguments, so on Windows these are one-line functions.
- Order both profile files with aliases first, then functions, each group in alphabetical order. In `profile.ps1`, the one-line functions that stand in for aliases count as aliases.
- When a function is added, renamed or removed, update `lsfunc` in both profiles and the command table in `README.md`.
- `profile.sh` must run in both bash and zsh. `profile.ps1` must run in both Windows PowerShell 5.1 and PowerShell 7.
- Command names are short, lowercase and hyphenated (`new-python`, `upgrade-apps`) in both profiles, not PowerShell's Verb-Noun style.
- PSScriptAnalyzer warnings to ignore, because they conflict with these rules: `Write-Host` for progress messages, non Verb-Noun command names, and the official `irm ... | iex` installer one-liners.
- `profile.sh` assumes the repo is cloned to `~/dotfiles`.
- Project templates: `new-python` and `new-shell` copy `templates/common/files/` (files shared by every project type) and then `templates/<language>/files/` verbatim into the new project. `new-python` also appends `templates/python/pyproject.append.toml` to the project's `pyproject.toml`.
- Test changes in a scratch folder: dot-source `profile.ps1` in `powershell -NoProfile`, and source `profile.sh` in bash (run `bash -n profile.sh` first). Never run `commit`, `publish-repo`, `setup-computer` or `upgrade-apps` for real to test them, because they push, install or upgrade; use stubs.
