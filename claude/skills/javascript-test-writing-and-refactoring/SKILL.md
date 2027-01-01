---
name: javascript-test-writing-and-refactoring
description: Rules for writing or refactoring JavaScript and TypeScript tests with Node's built-in test runner - layout, one describe block per function, table cases, naming, isolation, full base/edge/boundary/failure coverage, and breaking the code to check the tests. Use only when writing, extending or refactoring tests; not for writing production code.
---

# JavaScript and TypeScript test writing and refactoring

Follow every rule below when writing new tests or refactoring existing ones.

## 1. Intended behaviour comes first

- Design tests against the **intended** behaviour, taken from the plan, the documentation, the comments in the source and the user. Never derive expected values by running the current code.
- Never weaken a test so that wrong code passes. If a test fails because the code is wrong, fix the code or report the defect.
- If the intended behaviour of a case is unclear, **ask the user** before writing that test. If you cannot ask directly, stop and return the questions.

## 2. Layout

- Use Node's built-in test runner, `node:test` and `node:assert/strict`. It needs no packages, and it reads `.ts` files directly from Node 22.18. If the project already uses another test tool, follow that instead and say so.
- Tests live in `tests/unit/` at the repository root and mirror the source files' paths, one test file per source file: `<path>/limits.ts` → `tests/unit/<path>/limits.test.mjs`.
- **Write the test files in plain JavaScript (`.mjs`),** even when the code is TypeScript. A `.ts` test file shows errors in the editor unless the project installs Node's type definitions.
- **Keep logic out of files that Node can't read,** such as `.tsx`. Put it in a `.ts` file next to them, and leave only the drawing behind.
- Run them with `node --test "tests/**/*.test.mjs"`. Keep the quotes, so that it works the same in every shell.

## 3. Structure of a test file

- Order: imports, then constants, then helpers, then the tests.
- **One `describe` block per exported function,** named after it, in the order the functions appear in the source file. Test functions that aren't exported through the ones that are.
- **Order tests within a block by the line of code they exercise,** and cases that share a line from simple to complex.
- **One assertion per test.** `assert.deepEqual` on a whole result counts as one.
- **Put cases of the same shape in a table** of `[name, input, expected]`, and make one test for each row with a loop.
- **Test names say what is returned or done,** in plain words, and are true for every case: `returns an empty bar only for the week when only it has reset`, not `handles reset`. Don't put raw numbers in a name if words are clearer: `1 ms before the reset`, not `with 1 ms left`.
- **No comments** in test files.
- **No duplicate tests.** Keep a case only if it could catch a mistake that no other case would.

## 4. Isolation and helpers

- Replace anything that leaves the process or varies between runs: network, files, environment, clock and randomness. Prefer a function that is given the time over one that reads the clock.
- Helpers build test data with sensible defaults and take only what a case changes: `agent('a', { status: 'waiting' })`.
- Helpers and constants that only one test file uses stay at the top of it. Move them to a `helpers.mjs` in the lowest folder that holds every file that uses them once a second file does.

## 5. Coverage

Every exported function is fully tested, and the tests cover 100% of the lines and branches of the source files that Node can read. Coverage shows only that a line ran, not that a test would notice it going wrong, so §6 is still needed. For each function, cover:

- **Every kind of input it accepts,** each optional value given and left out.
- **Every edge case:** empty, zero, one item and many, duplicates, and unusual but valid values. Never leave one out because it is unlikely.
- **Every error** it can throw, matched on the part of the message that identifies it.
- **Every boundary:** just below, exactly on and just above it.
- **Several items with different details,** so that mixing them up shows. Don't put their names in the expected order by chance.
- **Input left unchanged:** pass frozen objects with `Object.freeze` if the function works on a list or an object.
- **More than one time,** if the function is given the time.

## 6. Breaking the code to check the tests

Do this when writing tests for a function and when merging or removing tests, but not when only renaming or moving them.

- In a copy outside the project, make one small mistake at a time, such as `>=` for `>`, a swapped order or a dropped item, and confirm that a test fails for each. Give each run a time limit.
- Check that each break really changes the code and still loads.
- Add a case for any mistake that no test catches. If none can be added, because no possible input shows it, tell the user which break it is and why.
- **Before removing a case or changing its input, make a break aimed at it.** Remove it only if another case catches that too.
- **When merging or removing tests, run the same breaks before and after.** Every break caught before must still be caught.
