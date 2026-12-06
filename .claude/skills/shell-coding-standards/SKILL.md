---
name: shell-coding-standards
description: Coding standards for bash, zsh and PowerShell scripts - simplicity, flat single-file structure, keeping versions of a script in different shells in sync, compatibility, naming, quoting, error handling, comments, ordering and linting. Use when writing, changing or reviewing shell or PowerShell code; not for tests.
---

# Shell and PowerShell coding standards

Shell and PowerShell code is written to these standards and reviewed against them. Tests follow the `shell-test-writing-and-refactoring` skill instead. Where the repo's `CLAUDE.md` sets a more specific convention, follow it.

## Design

- **Simplicity**: write the simplest code that does the job. No speculative features, options, flags or layers. No clever tricks where plain code works.
- **Keep code flat**: each function runs its steps straight through, top to bottom. Don't break it into small helper functions or layers the way you might in Python. Extract a helper only when two functions really repeat the same logic, and reuse an existing function instead of re-implementing it.
- **One file per shell**: keep a script in a single file for each shell. Don't split code across files that source, dot-source or import each other.
- **Same script in several shells**: if a script has versions for more than one shell (for example a `.sh` and a `.ps1`), keep their behaviour and output the same. They differ only where the OS or shell forces it.

## Compatibility

- A script meant for both bash and zsh uses only syntax both support. Use arrays for lists, never space-separated strings, because zsh doesn't split unquoted variables into words. Declare function variables with `local`.
- A script meant for Windows PowerShell 5.1 as well as PowerShell 7 doesn't use 7-only syntax such as `&&`, `||`, `? :` or `??`.

## Naming

- Follow the naming the repo already uses for commands and functions.
- bash/zsh variables are lowercase snake_case. PowerShell variables are camelCase.

## Safety and errors

- In bash/zsh, quote every variable expansion: `"$1"`, `"$HOME/project"`.
- When a later step depends on an earlier one, check the earlier one and stop with a clear message if it fails: `|| return 1` in bash/zsh, `if ($LASTEXITCODE -ne 0) { return }` in PowerShell.
- Use `sudo` or admin rights only for the steps that need them.

## Comments

- Keep comments to a minimum. Use them only to explain a step whose reason isn't obvious, never to narrate the code.

## Ordering

- In a file that defines several aliases and functions, put aliases first, then functions, each group in alphabetical order. In PowerShell, one-line functions that stand in for aliases count as aliases.

## Tooling

- bash/zsh: `bash -n <script>` passes, and so does `zsh -n <script>` for scripts that must also run in zsh. `shellcheck <script>` passes; add `--shell=bash` for files without a shebang line.
- PowerShell: the parser reports no errors (`$errors = $null; [void][System.Management.Automation.Language.Parser]::ParseFile("<full path to script>", [ref]$null, [ref]$errors); $errors` prints nothing), and `Invoke-ScriptAnalyzer -Path <script>` passes. Ignore a warning only when it conflicts with a convention in the repo's `CLAUDE.md`.
