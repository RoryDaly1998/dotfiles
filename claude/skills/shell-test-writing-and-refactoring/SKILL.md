---
name: shell-test-writing-and-refactoring
description: Rules for writing or refactoring tests for PowerShell scripts (Pester 5) and bash/zsh scripts (bats-core) - layout, one group per function, ordering, stubbing every external command, and full coverage. Use only when writing, extending or refactoring tests; not for writing script code.
---

# Shell and PowerShell test writing and refactoring

Follow every rule below when writing new tests or refactoring existing ones.

## 1. Intended behaviour comes first

- Design tests against the **intended** behaviour, taken from the plan, the README and the user. Never derive expected values by reading what the current code does.
- Never weaken a test (loosen a check, delete a case, skip it) so that wrong code passes. If a test fails because the code is wrong, fix the code or report the defect.
- If the intended behaviour of a case is unclear, **ask the user** before writing that test. If you cannot ask directly, stop and return the questions.

## 2. Layout

- PowerShell scripts are tested with **Pester 5**. bash/zsh scripts are tested with **bats-core**, using plain `[ ... ]` checks rather than the bats-assert library.
- Tests live in `tests/` at the repository root and mirror the scripts' paths, one test file per script:
  - `<path>/<name>.ps1` → `tests/<path>/<name>.Tests.ps1`
  - `<path>/<name>.sh` → `tests/<path>/<name>.bats`
- Run them with `Invoke-Pester tests` and `bats -r tests`.

## 3. Structure of a test file

- Load the script once at the top: `BeforeAll { . "$PSScriptRoot/<relative path to script>" }` in Pester, `source "$BATS_TEST_DIRNAME/<relative path to script>"` in bats' `setup()`.
- **One group per function**, in the order the functions appear in the script:
  - Pester: one `Describe '<function>'` block per function.
  - bats has no groups, so start each test name with the function name: `@test "sync-repo: stops when git pull fails"`.
- **Order tests within a function by the line of code they exercise**, top of the function first.
- Test names describe the behaviour: `stops when git pull fails`, `creates a private repo by default`.
- **No comments** in test files.
- **One check per test**: one `Should` in Pester, one `[ ... ]` in bats. In Pester, use `-ForEach` to cover several inputs of the same shape.

## 4. Isolation and stubbing

- A test covers **only the logic of the function under test**. Replace every external command it runs (`git`, `curl`, package managers, `sudo` and so on) and every other function it calls.
- **A test must never install, upgrade, push or change system settings for real.** Check that each stub is actually called. A stub that's never hit may mean the real command ran instead.
- Pester: replace commands with `Mock <command> { }` and check calls with `Should -Invoke`. Outside Pester, built-in aliases (such as `irm` and `iex`) take priority over functions with the same name, so remove the alias before stubbing one with a function. Set `$global:LASTEXITCODE` inside a mock to simulate success or failure.
- bats: define a function with the command's name that records its arguments, e.g. `git() { echo "$*" >> "$BATS_TEST_TMPDIR/git_calls"; }`, then check the recorded file. Fake the OS with `uname() { echo Darwin; }`.
- **Test against the operating system the script is intended for, never the one the tests happen to run on.** Fake the OS in every test whose result depends on it (`uname() { echo Darwin; }` in bats), so each OS path is tested and every test gives the same result on any machine.
- **Only run a test on a computer that has the shell it is intended for.** A test that starts a real shell, such as a zsh test, skips with a message when that shell isn't installed: `command -v zsh >/dev/null || skip "zsh is not installed"` in bats, `-Skip:(-not (Get-Command pwsh -ErrorAction SilentlyContinue))` on an `It` in Pester. A test that can't run safely on a real computer, because it changes something no stub can replace, runs only on CI and skips with a message everywhere else: `-Skip:($env:GITHUB_ACTIONS -ne 'true')` on its `It` or `Describe`. It still stubs every external command it runs. Never skip or change a test for any other reason.
- Put a stub at the narrowest scope that covers every test that uses it: inside the test if only one test uses it; in `BeforeEach` inside the `Describe` (Pester) or in `setup()` (bats) if several do.
- Functions that create or change files run in a temporary folder: `$TestDrive` in Pester, `$BATS_TEST_TMPDIR` in bats.

## 5. Coverage

For every function, cover:

- Each argument given and omitted, including switches.
- Every branch: each OS path, file exists and doesn't exist, success and failure.
- Every early return and failure path.
- Every loop with zero, one and many items, where the code allows it.

## 6. Refactoring existing tests

- Apply every rule above. Coverage must never go down.
- Never change an expected value to match the code without confirming the intended behaviour.

## 7. Workflow

1. Read the function and list its arguments, branches and failure paths before writing any test.
2. Resolve any unknown intended behaviour with the user.
3. Write the tests.
4. Run the new tests, then the full suite for every shell, unless the repo's `CLAUDE.md` limits which tests run locally.
5. A failing test means the code or the test design is wrong: fix the code or report the defect. Never weaken the test.

## Example

`scripts/sync.ps1` and `scripts/sync.sh` each define `sync-repo`, which runs `git pull` and then `git push`, and stops if the pull fails.

`tests/scripts/sync.Tests.ps1`:

```powershell
BeforeAll {
    . "$PSScriptRoot/../../scripts/sync.ps1"
}

Describe 'sync-repo' {
    BeforeEach {
        Mock git { $global:LASTEXITCODE = 0 }
    }

    It 'pulls before pushing' {
        sync-repo
        Should -Invoke git -Times 1 -Exactly -ParameterFilter { $args[0] -eq 'pull' }
    }

    It 'does not push when git pull fails' {
        Mock git { $global:LASTEXITCODE = 1 } -ParameterFilter { $args[0] -eq 'pull' }
        sync-repo
        Should -Invoke git -Times 0 -Exactly -ParameterFilter { $args[0] -eq 'push' }
    }
}
```

`tests/scripts/sync.bats`:

```bash
setup() {
  source "$BATS_TEST_DIRNAME/../../scripts/sync.sh"
  git() { echo "$*" >> "$BATS_TEST_TMPDIR/git_calls"; }
}

@test "sync-repo: pulls before pushing" {
  sync-repo
  run head -n 1 "$BATS_TEST_TMPDIR/git_calls"
  [ "$output" = "pull" ]
}

@test "sync-repo: does not push when git pull fails" {
  git() { echo "$*" >> "$BATS_TEST_TMPDIR/git_calls"; [ "$1" != "pull" ]; }
  sync-repo || true
  run grep -c "^push$" "$BATS_TEST_TMPDIR/git_calls"
  [ "$output" = "0" ]
}
```
