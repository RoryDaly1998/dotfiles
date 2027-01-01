---
name: javascript-test-reviewing
description: How the test-reviewer and test-sub-reviewer agents review JavaScript and TypeScript tests that use Node's built-in test runner - what one part is, the commands for tests, breaks, coverage and checks, and the breaks that only JavaScript needs. Only for use by those two agents during a test review; for writing or refactoring tests, use javascript-test-writing-and-refactoring.
---

# Reviewing JavaScript and TypeScript tests

The `test-reviewer` and `test-sub-reviewer` agents say how a review runs. This skill holds what is different for JavaScript and TypeScript. Every rule about the tests themselves is in `javascript-test-writing-and-refactoring`.

## Parts

- **A part is one test file,** such as `limits.test.mjs`, with every `describe` block in it.
- **A unit has no tests** if it is an exported function without a `describe` block. Code that Node can't read, such as `.tsx`, can't have any. List it in the report and don't ask about it.
- **Shared test code that only one part uses** is the helpers at the top of the test file. Helpers in a file of their own are shared, so a change to them is a proposal.

## Preparing the base copy

Copy the files that set up the project, such as `package.json` and `tsconfig.json`, if there are any. The break runner only works with Node's built-in test runner and tests that need no installed packages. If the project uses another one, such as Vitest or Jest, or its tests import packages, stop and say so.

## Commands

Run the tests from inside the copy:

```
node --test "tests/**/*.test.mjs"
```

Use the ending that the project's test files have. For the break runner, `<python>` is `python`, or the project's own Python if the breaks file also has Python breaks in it.

- **Coverage:** add `--experimental-test-coverage`, and read only the rows for the source files. All of them must be at 100%.
- **Other checks:** run the lint, format and type checks that the project configures, if there are any.
- **Claude Code mods:** if the code is part of a mod, with a `.claude-plugin/plugin.json` above it, run `claude plugin validate <mod folder>` too. The tests can pass with a mod that doesn't load.

## What to look out for

- **Details mixed up between items:** in a list, use the first item's value for every item.
- **Changed input:** sort or reverse the list that the function is given, or change one of its objects. `sort` and `reverse` do that without any sign of it. Reversing twice cancels out, so the test should use `Object.freeze` instead of comparing afterwards.
- **A fixed time:** put the tests' own time into the code in place of the time it is given, and also `Date.now()`. At least one test needs a different time.
- **Order:** sort by name instead of the right field. The names in a test must not be in the expected order by chance.
- **Empty values:** swap `??` and `||`, and try `0`, `''` and `undefined` where the code treats them differently.
