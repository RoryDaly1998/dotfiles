---
name: shell-test-reviewing
description: How the test-reviewer and test-sub-reviewer agents review Pester and bats tests - what one part is, making the review safe with fake commands, the commands for tests, breaks and checks, and comparing the versions of a script. Only for use by those two agents during a test review; for writing or refactoring tests, use shell-test-writing-and-refactoring.
---

# Reviewing Pester and bats tests

The `test-reviewer` and `test-sub-reviewer` agents say how a review runs. This skill holds what is different for shell scripts. Every rule about the tests themselves is in `shell-test-writing-and-refactoring`, called the test skill below.

**A break can run a real command,** such as an installer. Nobody breaks anything until the main agent has done everything under "Preparing the base copy".

## Parts

- **A part is one function of a script, in every shell it is written for:** its `Describe` block in the `.Tests.ps1` file and its `@test "<function>: ..."` tests in the `.bats` file. One reviewer takes them all, so that it can compare the versions. Tests of the script as a whole, outside any function, are one more part.
- **Shared test code is a proposal:** anything outside the function's own block, such as the top-level `BeforeAll` and functions it defines, bats' `setup()`, and its helper functions.
- **A unit has no tests** if a function has none in one of its shells.
- **Shell tests are usually not split into unit and integration tests.** Then a break's `tree` is `.`.

## Preparing the base copy

The main agent does this once for the whole review, before it starts any reviewer. Follow §6.1 of the test skill exactly:

1. **Make the safety folder** next to the base copy, with a `fakes` folder, an empty `home` folder and the path for a `log` file. List every command that the scripts and their tests can reach, on every OS path, and put a fake in `fakes` for each one that §6.1 says to.
2. **Add the default mocks** to the top of each Pester file in the base copy, between the lines `# review safety start` and `# review safety end`. This block is the only difference allowed between the project and the base copy. Nobody changes it, and it must never reach the project.
3. **Find what nothing can stop,** such as full paths and .NET methods that write outside the home folder. Tell each reviewer which functions reach them. They must not break those functions, and report that instead.
4. **Prove that it works,** as steps 7 and 8 of §6.1 say: the fakes are in use, the unbroken tests pass, and the log is empty. If it isn't, stop and report the test that already runs a real command.

Give every reviewer the path of the safety folder.

## Commands

Put these in front of **every** command that runs tests, including the break runner. In Git Bash on Windows:

```
FAKE_LOG="<safety>/log" HOME="<safety>/home" USERPROFILE="<safety>/home" APPDATA="<safety>/home/AppData/Roaming" LOCALAPPDATA="<safety>/home/AppData/Local" PATH="<safety>/fakes:$PATH" <command>
```

On macOS and Linux, leave out `USERPROFILE`, `APPDATA` and `LOCALAPPDATA`.

- **Tests:** run only your function's tests, with `$config.Filter.FullName = '<function>.*'` in Pester and `bats --filter '^<function>: '` in bats.
- **Break runner:** `<python>` is `python`. Give every break a `filter`, `<function>.*` for Pester and `^<function>: ` for bats, so that it runs only the function's own tests. Starting Pester takes seconds each time, and many projects don't allow the whole suite to run locally. Breaks in the `.ps1` file use the Pester file as their `test_file`, and breaks in the `.sh` file use the bats one.
- **PowerShell versions:** the break runner uses `pwsh` if it is installed. Run the finished tests in every version of PowerShell that the project supports.
- **bats:** never run it on Windows. Review those tests by reading them against the script, the test skill and the Pester version, and say in the report that no breaks were run on them.
- **Coverage:** don't measure it. List every line, branch, argument and message of the function instead, and make at least one break for each.
- **Other checks:** the commands under "Tooling" in the `shell-coding-standards` skill, on the test files.

## What to look out for

- **Compare the versions.** A behaviour that is tested in one shell but not in the other is a gap, unless the scripts are meant to differ there. A bats test never makes up for a gap in the Pester tests, or the other way round.
- **What §6.2 of the test skill says never to break,** such as the path given to a command that deletes files.
- **Only a failing test catches a break.** A line in the log doesn't, because it shows only that the break reached a command with no stub.
- **Look at the log after every run of the unbroken tests.** A line in it means that one of your changes lets a test reach a real command.

## History

`tests/review_history/history.json` has one entry for each function, which covers its tests in every shell. Only say that a function was reviewed in full if all of them were. If a shell's tests could only be read, because they can't run on this computer, they still count, but say so in the report.
