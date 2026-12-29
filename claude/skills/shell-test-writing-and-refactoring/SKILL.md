---
name: shell-test-writing-and-refactoring
description: Rules for writing, refactoring or reviewing tests for PowerShell scripts (Pester 6) and bash/zsh scripts (bats-core) - layout, one group per function, ordering, stubbing every external command, full coverage, and breaking the code safely to check the tests. Use only when writing, extending, refactoring or reviewing tests; not for writing script code.
---

# Shell and PowerShell test writing and refactoring

Follow every rule below when writing new tests, or refactoring or reviewing existing ones.

## 1. Intended behaviour comes first

- Design tests against the **intended** behaviour, taken from the plan, the README and the user. Never derive expected values by reading what the current code does.
- Never weaken a test (loosen a check, delete a case, skip it) so that wrong code passes. If a test fails because the code is wrong, fix the code or report the defect.
- If the intended behaviour of a case is unclear, **ask the user** before writing that test. If you cannot ask directly, stop and return the questions.

## 2. Layout

- PowerShell scripts are tested with **Pester 6**. bash/zsh scripts are tested with **bats-core**, using plain `[ ... ]` checks rather than the bats-assert library.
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

## 6. Breaking the code to check the tests

Do this when writing, reviewing, merging or removing tests, but not when only renaming or moving them. bats can't measure coverage by itself, so breaks are the main way to find what the tests miss.

**A break can run a real command.** If a break sends the code down another path, it reaches commands that the test never stubbed. For example, a test that fakes macOS stubs `brew`, but breaking the OS check makes the script run the real `sudo apt-get`. So set up §6.1 before the first break, every time.

### 6.1 Make it safe first

1. **Work in a copy outside the project,** never in the project itself.
2. **List every command the script and its tests can reach,** on every OS path. Sort them into the three kinds below.
3. **Commands found through `PATH`** (`git`, `curl`, `sudo`, package managers): put a harmless fake of each one in a folder, and put that folder first on `PATH`. A fake writes its name and arguments to a log, does nothing else and exits with 97. A stub inside a test still wins over the fake, so the tests run as usual.
   - Don't fake the basic file commands that bats needs itself, such as `rm`, `mkdir` and `cat`. See §6.2 for those.
4. **PowerShell cmdlets that change anything outside `$TestDrive`** (`Install-Module`, `Invoke-WebRequest`, `Set-ItemProperty`): these don't go through `PATH`. In the copy, add a `BeforeAll` at the very top of the test file, outside every `Describe`, that mocks each one to write to the log and `throw`. A mock inside a test still wins over it. It must be `BeforeAll`, because Pester doesn't allow `BeforeEach` there.
5. **Commands that nothing above stops:** a full path (`/usr/bin/git`), a name with its extension (`git.exe`, which a `.cmd` fake doesn't catch), any command in a script that sets `PATH` itself, or a .NET method that changes something outside the folders in step 6, such as `[Environment]::SetEnvironmentVariable` with `'User'` or `'Machine'`, or `[IO.File]::WriteAllText`. Mock `git.exe` as in step 4. For the others, don't break a function that can reach one unless you are in a throwaway container or virtual machine. Report it instead.
6. **Use an empty temporary folder as the home folder,** so that a break can't touch real settings files. Set `HOME` for bats, and `USERPROFILE`, `APPDATA` and `LOCALAPPDATA` on Windows, because changing `USERPROFILE` doesn't move the other two. PowerShell reads `USERPROFILE` only when it starts, so set them first and then start a new `pwsh` or `powershell`. The Documents folder doesn't move: `[Environment]::GetFolderPath('MyDocuments')` still gives the real one. Treat a function that writes there like the commands in step 5.
7. **Prove that the fakes are in use.** From inside a test, check that `type -P git` in bash, or `@(Get-Command git -CommandType Application)[0].Source` in PowerShell, gives the fake. Both ignore stubs, which `command -v` and a plain `Get-Command` don't.
8. **Run the unbroken tests once with all this in place.** They must pass, and the log must be empty. A line in the log means that a test already runs a real command, so fix that missing stub before going on.

A fake for bats, and for `pwsh` on macOS and Linux, saved once under each command's name and made executable:

```bash
#!/usr/bin/env bash
printf '%s %s\n' "${0##*/}" "$*" >> "$FAKE_LOG"
exit 97
```

A fake for `pwsh` on Windows, saved as `<command>.cmd`:

```bat
@echo off
echo %~n0 %*>>"%FAKE_LOG%"
exit /b 97
```

Default mocks at the top of a copied Pester file:

```powershell
BeforeAll {
    Mock Install-Module {
        Add-Content $env:FAKE_LOG 'Install-Module'
        throw 'real Install-Module reached'
    }
}
```

Running the tests with the fakes:

```bash
FAKE_LOG="$work/log" HOME="$work/home" PATH="$work/fakes:$PATH" bats -r tests
```

```powershell
$env:FAKE_LOG = "$work\log"
$env:USERPROFILE = "$work\home"
$env:APPDATA = "$work\home\AppData\Roaming"
$env:LOCALAPPDATA = "$work\home\AppData\Local"
$env:PATH = "$work\fakes;$env:PATH"
pwsh -NoProfile -Command 'Invoke-Pester tests'
```

### 6.2 Which breaks to make

- **Make one small mistake at a time,** and confirm that a test fails for each: a condition flipped or removed, two steps swapped, an argument dropped or changed, a wrong message or exit code, a failure ignored, a loop that skips or repeats an item. Make at least one for every line, branch, argument and message.
- **Never break these:**
  - the name of a command, if the new name isn't faked
  - a stub, a fake or anything else that keeps the tests safe
  - a path given to a real command that deletes, moves or writes files, or the check that guards it. With an empty variable, `rm -rf "$dir/"*` deletes everything on the computer. Stub the file command in that test first, or leave the break out and report it.
- **Give each run a time limit,** because a break can make a loop run forever or a command wait for input.

### 6.3 Judging the result

- **Only a failing test catches a break.** A line in the log doesn't, because it shows only that the break reached an unstubbed command.
- Check that each break really changes the code and still loads. A script that no longer parses fails every test and proves nothing.
- Add a case for any mistake that no test catches. If none can be added, because the break changes nothing or no possible input shows it, tell the user which break it is and why.
- **Before removing a case, make a break aimed at it:** a mistake that this case would catch. Remove the case only if another one catches it too. Changing a case's input or expected value counts as removing the old case. Never skip this because the mistake seems unlikely.
- **When merging, changing or removing tests, run the same breaks before and after.** Every break caught before must still be caught.
- **Break each shell's version on its own.** A bats test never makes up for a gap in the Pester tests, or the other way round.

## 7. Refactoring existing tests

- Apply every rule above. Coverage must never go down.
- Never change an expected value to match the code without confirming the intended behaviour.

## 8. Reviewing existing tests

- **One agent reviews all the tests for a script,** and both versions if it has a `.sh` and a `.ps1`. Don't split a script's tests between agents.
- **Never commit, and never change the script.** Report a possible bug with an example, and don't write a test that fits the wrong behaviour.
- **Build and check every change in a copy,** then copy only the finished test files into the project. First check that nobody has changed them in the meantime.
- **Follow the repo's `CLAUDE.md` if it limits which tests run locally.** Wherever this section or §6 says to run tests, run only what it allows, and say in the report what was left to CI.

Steps:

1. Run the full suite for every shell, and the linters. Record the results and the number of tests. If a test already fails, stop and report it.
2. List the intended behaviour of each function from the README, the plan and the comments in the script. Compare the list with the tests, and check every test against every rule in this skill.
3. **Compare the two versions of the script's tests.** A behaviour tested in one shell but not in the other is a gap, unless the scripts are meant to differ there.
4. Break the code as in §6 **before changing any test.** Save each break: the file, the old text, the new text and the tests that caught it.
5. Make the changes, then run every saved break again.
6. Run the full suite and the linters again, and account for every difference in the number of tests.
7. Report what was added, changed and removed, with the break that proves each removal. List the breaks caught before and after, the breaks not caught or not run and why, functions with no tests, possible bugs, and questions. Say which shells or tests could not be run on this computer.

## 9. Workflow

1. Read the function and list its arguments, branches and failure paths before writing any test.
2. Resolve any unknown intended behaviour with the user.
3. Write the tests.
4. Run the new tests, then the full suite for every shell, unless the repo's `CLAUDE.md` limits which tests run locally.
5. A failing test means the code or the test design is wrong: fix the code or report the defect. Never weaken the test.
6. Break the code to check the tests (§6).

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
