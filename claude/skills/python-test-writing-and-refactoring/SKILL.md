---
name: python-test-writing-and-refactoring
description: Rules for writing or refactoring Python unit and integration tests with pytest - layout (tests/unit and tests/integration), one test class per function/class/method, ordering, patching at point of use, mock/fixture/helper placement, parametrised ids, the doc_example marker, and full base/edge/boundary/failure/adversarial coverage. Use only when writing, extending or refactoring Python tests; not for writing production code.
---

# Python test writing and refactoring

Follow every rule below when writing new tests or refactoring existing ones. These rules are not optional.

## 1. Intended behaviour comes first

- Design tests against the **intended** behaviour, taken from the plan, any architecture docs, contracts, the docstrings in the source and the user. If a docstring and the documentation disagree, ask the user. Never derive expected values by reading what the current code returns, and never change an expected value to match the code without confirming the intended behaviour.
- Never write a test to fit existing code, and never weaken a test (loosen an assertion, delete a case, widen a tolerance, mark it xfail/skip) so that weak or incorrect code passes. If a test fails because the code is wrong, fix the code or report the defect.
- If the intended behaviour of any case is unknown or ambiguous, **ask the user** before writing that test. If you cannot ask directly, stop and return the questions.

## 2. Workflow

1. Read the unit under test and its spec. List its inputs, branches, boundaries and error paths before writing any test.
2. Resolve any unknown intended behaviour (§1).
3. Write the tests following §3 to §7. If the project's `pyproject.toml` has no pytest or coverage settings, add them first (§10).
4. Run plain `pytest` on the new test file, then the full suite, unless the repo's `CLAUDE.md` limits which tests run locally. If a test fails, follow §1. Measure the coverage, and close or explain every gap (§7).
5. Break the code to check the tests (§8).
6. Walk the checklist (§11).

## 3. Layout

- Use **pytest** with **pytest-mock** (`mocker`) and **pytest-cov** for all tests.
- **There are two kinds of test.** A **unit test** covers one unit with every collaborator mocked (§5.1). An **integration test** runs the real code together, to check that the units work as a whole (§5.2). Every unit has unit tests. Write integration tests only when the user asks for them.
- **Judge each kind of test on its own.** When writing, reviewing or deciding on unit tests, never look at the integration tests, and never look at the unit tests when doing the same for integration tests. Each tree must be complete by itself, so a gap in one is never excused by what the other covers. This applies to the tests themselves, not to shared helpers and fixtures (§6).
- `tests/` sits at the repository root and holds two trees, `tests/unit/` and `tests/integration/`. Each mirrors the project's Python layout one-to-one, whatever the directories are called: one test file per source file, at the same relative path, with a `test_` prefix. If the Python code lives under `src/`, mirror the contents of `src/` and leave out the `src` segment. Python outside `src/` mirrors at its own path. A source file with no integration tests has no file in `tests/integration/`.
- Do not add `__init__.py` files under `tests/`. Import helpers by their full path from the repository root, e.g. `from tests.unit.my_package.webhook.helpers import build_event`, because a bare `from helpers import ...` does not work in `importlib` mode (§10).
- The folders separate the two kinds of test, so don't add markers for them. `pytest tests/unit` runs the unit tests alone, `pytest tests/integration` runs the integration tests alone, and plain `pytest` runs both.
- Mark every test, unit or integration, that covers an example or an explicit rule given in the project's documentation (such as the README or a design doc, but not docstrings) with `@pytest.mark.doc_example`, so `pytest -m doc_example` checks that the documentation still holds. If the documentation covers only some cases of a parametrised test, mark those cases and not the whole test: `pytest.param(..., id="suffix", marks=pytest.mark.doc_example)`.

## 4. Structure of a test file

### 4.1 Order

A test file holds, in this order:

1. Imports.
2. Module-level fixtures and mocks shared by more than one test class.
3. Test classes.

**Unit tests:**

- **One test class per unit**, in the order the units appear in the source file. Each class maps to exactly one function, class or method. Name it `Test<Name>` in PascalCase: `parse_summary` → `TestParseSummary`. For a method, prefix the owning class so names never collide: `JobStore.transition` → `TestJobStoreTransition`. The class-level test class (`TestJobStore`) covers construction and class-level behaviour (`__init__`, validation, class attributes); every other method gets its own test class.
- **Order tests within a class by the line of code they exercise**, top of the function first. A test that covers several lines goes where the earliest of them would. Tests that share a line go in alphabetical order.
- **Order parametrised cases by line too.** Cases that share a line go from simple to complex, not alphabetically, such as `one_item` before `several_items`.

**Integration tests:**

- **Group test classes by scenario.** Name each class `Test<Name><Area>`, after the unit the test enters through and the area it covers. Order the classes from the simplest scenario to the most involved, and the tests within each from the plain case to the edge and adversarial cases.
- **A case belongs in the class for the most involved feature it uses,** so one that uses both filters and paging goes in the paging class if that comes later.

### 4.2 Names, docstrings and comments

- **Test method names state directly what the test asserts,** naming the call, return value or error it checks, not the behaviour it stands for: `test_calls_save_only_for_changed_items`, not `test_ignores_unchanged_items`.
- **Use `propagates` for an error that comes from something the unit calls,** and `raises` only for an error the unit raises itself: `test_propagates_error_from_load_file`, but `test_raises_value_error_when_name_is_empty`. The name then says whose error it is.
- **A test name is true for every one of its cases, in plain words.** A test that also covers `None` or a list is not `test_returns_each_user_once` but `test_returns_each_value_once`. When the unit gains a branch, check that the existing names still hold.
- **Helpers have generic names that say what they are or do in the test,** not names from a real or invented domain: `PlainClass`, `FirstError` and `SharedErrorModel`, not `LoggingMixin`, `NotFound` or `GitHubModel`. A domain name makes the reader wonder what the domain has to do with the case. This holds for type aliases and constants as well as classes, and for helpers that stand in for an example from the documentation.
- **No type hints or comments** anywhere in test files. The only exception is the group comments in `helpers.py` (§6.2).
- **Give a test a docstring only when its name cannot show why it exists.** Most tests don't need one, and test classes, fixtures and helpers never have one.
  - **Say why, never what.** Give the mistake the test guards against, or the odd behaviour behind it, such as `"""Two defaults side by side must not be mistaken for a loop."""`. A docstring that repeats the name is not needed.
  - **Improve the name first.** Add a docstring only if a better name still leaves the reader asking why.
  - **Keep it to one line that is true for every case,** and check any claim it makes about Python or a library. When a test is renamed, merged or changed, check that its docstring still holds.

### 4.3 Assertions, merging and duplicates

- **One assertion per test.** Use `@pytest.mark.parametrize` to cover several inputs of the same shape instead of adding assertions. A `pytest.raises` block or a single `assert_called_once_with` counts as the one assertion.
- **Give every parametrised case its id with `pytest.param(..., id="...")`,** never in a separate `ids=` list, which can end up on the wrong cases when one is added or moved. Leave the id out only when every value in the list is a string that is already a clear name, such as `["stat", "unlink"]`.
- **Match the part of the message that identifies the error:** `pytest.raises(TypeError, match="left unfilled")`, not a bare `pytest.raises(TypeError)`, which would also pass on an unrelated error. Match what went wrong, not any advice after it on how to fix it. Leave `match` out only when the type alone identifies the error.
- **Merge tests of the same shape into one parametrised test.** They have the same shape if their bodies are identical and only the inputs, the expected values, or the error type and message differ, so pass `error` and `message` as parameters too. If the name no longer fits every case, rename the test instead of splitting it. A merged test's name can be more general, such as `test_raises_type_error_that_names_the_cause`, as long as it is true and the case ids give the detail. Keep tests apart if merging them would need an `if`, different mock setup or a different kind of assertion.
- **No duplicate tests.** Keep a case only if it could catch a mistake that no other case would. A longer or more deeply nested version of a case stays only if it catches something the simpler one misses. Compare cases across every class in the file, not only within one test. The same input can appear twice if each test asserts something different about it. Before removing a case, check it as in §8.

## 5. Isolation and mocking

**Patch at the point of use, never where the thing is defined,** in both kinds of test. Patch the name in the namespace of the module under test:

- `my_package/clients/slack.py` does `from my_package.config import get_config` → patch `"my_package.clients.slack.get_config"`, not `"my_package.config.get_config"`.
- `my_package/slack_verify.py` does `import time` → patch `"my_package.slack_verify.time"`, not `"time.time"`.

### 5.1 Unit tests

- A test covers **only the logic of the unit under test**. Never test secondary functions, dependencies or integrations. Mock every collaborator the unit calls: other functions in the same module, other modules, third-party libraries, network, filesystem, environment, clock and randomness.
- **Two things are not mocked.** A function's calls to itself run for real, because they are part of the unit. So does a library whose classes are the data being tested, such as pydantic in a function that builds pydantic models, because a mock would leave nothing real to check.
- **Test only inputs that can reach the unit.** Leave out ones that never can, such as those another unit always rejects before calling it. Do test inputs that reach the unit and are deliberately skipped or passed on unchanged, because leaving them alone is behaviour too.

### 5.2 Integration tests

- **Run the project's own code for real.** Mock none of the project's functions, classes or modules. The point is to check that they work together, so an integration test covers behaviour that the unit tests already cover piece by piece.
- **Still replace anything that leaves the process or varies between runs:** network, filesystem, environment, clock and randomness. Prefer the library's own test doubles where they exist, such as `httpx.MockTransport`, over patching.

## 6. Fixtures and helpers

This section applies to unit and integration tests alike.

### 6.1 Where they go

- Place each mock or fixture at the **narrowest scope that covers every user of it**:

  | Used by | Put it |
  |---|---|
  | One test | Inside that test |
  | Several tests in one class | A fixture method on that class |
  | Several classes in one file | A module-level fixture at the top of the file |
  | Several files in one directory | `conftest.py` in that directory |
  | Files in several directories | `conftest.py` in the lowest directory that contains all of them |

- A `conftest.py` holds only fixtures shared by several files, in alphabetical order.
- Use `autouse=True` only when every test in the fixture's scope needs it; otherwise request the fixture by name.
- **Set up only what the test needs.** Don't give a mock a return value or side effect that makes no difference to the result.
- **Move repeated setup out of the tests.** If several tests build or look up the same value, make it a constant, function or fixture.
- **Helpers** (functions that are not fixtures, such as builders and factories, and the classes, type aliases and constants the tests use) go in a separate `helpers.py` next to the test files that use them, never inside a test file. If several directories use a helper, move it to a `helpers.py` in the lowest directory that contains all of them. A helper used by both unit and integration tests therefore goes in `tests/helpers.py`.
- **Keep one copy of each helper.** The same object under two names, or two helpers that do the same job, is a duplicate, including across the unit and integration trees. Two helpers may be alike apart from their names only when a test needs two different ones, such as `FirstError` and `SecondError`.

### 6.2 Organising `helpers.py`

- **Group helpers by test file, then by test class.** Helpers used by several test files come first. After them comes one group for each test file, in alphabetical order. Within a file's group, helpers used by several of its test classes come first, then one group for each test class that has helpers of its own, in the order those classes appear in the file.
- **Indirect use counts.** A helper counts as used by a test class even if the class only reaches it through another helper.
- **Order each group by kind, then alphabetically:** type aliases, classes, functions, then constants. Constants go last because they are often read from the classes above them.
- **Break the alphabetical order only where Python needs it.** A class that another one uses as a base, or in its base's brackets, must be defined first, so put it just before the class that needs it.
- **Mark each file's group with a three-line banner and each class's group with a single line,** as in the example below, so that the two are easy to tell apart. The banner's top and bottom lines are as long as its middle one. Add the banner even if only one test file uses the `helpers.py`. Helpers used by several test files have no comment, so a `helpers.py` in a folder above the test files has none at all.
- **Move a helper when its use changes.** When a second test class starts using it, move it to the start of that file's group. When a second test file does, move it to the top of the `helpers.py`.

```python
class FirstItem:
    pass


def build_items(*names):
    return [{"name": name} for name in names]


################################
### HELPERS FOR test_load.py ###
################################


class SecondItem:
    pass


### HELPERS FOR TestLoadItems ###


class ItemWithoutName:
    pass


################################
### HELPERS FOR test_save.py ###
################################


### HELPERS FOR TestSaveItems ###


class ReadOnlyItem(FirstItem):
    pass


READ_ONLY_ITEM = ReadOnlyItem()
```

Here `FirstItem` and `build_items` are used by both test files, and `SecondItem` by several classes in `test_load.py`.

## 7. Coverage

Every function, class and method is fully unit-tested. For each unit, cover:

- **Happy path for every type of input** it accepts (each accepted type, each enum member, each optional argument given and omitted).
- **Every edge case**: empty, `None`, zero, negative, single item vs many, duplicates, unusual but valid values.
- **Every error path**: each `raise`, each `except` branch, each early return, each validation failure. Where two errors could apply to the same input, test which one is raised. Include every error the documentation lists, and errors from Python or a library that reach the caller. If a documented error is not built yet, report it to the user.
- **Every branch** of every `if`/`match`/loop (zero, one and many iterations).

**The unit tests alone must cover 100% of the source, branches included,** unless there is a good reason for a gap, such as a placeholder for code that is not built yet. Measure each kind of test on its own, because in a full run an integration test can hide a gap in the unit tests:

- **Unit tests:** run `pytest tests/unit --cov` and read only the rows for the source files.
- **Integration tests,** if there are any: run `pytest tests/integration --cov` and read only the rows for the source files. They don't need to reach 100%, but look into every gap in the code that their scenarios run through.
- **Test files and helpers:** run the full suite with `pytest --cov` and read their rows. These must be 100% too, because a line that never runs is a mistake or not needed.

Tell the user about each gap and its reason. Never write a test only to raise the number. Coverage shows only that a line ran, not that a test would notice it going wrong, so the breaks in §8 are still needed.

Specific rules:

- **Never leave out a case because it is unlikely.** Leave one out only if it cannot happen, if a simpler case already covers it (§4.3), or if it only tests older syntax (below).
- **Try an input before calling it impossible.** In a unit test, a case is impossible if no caller can pass it to the unit (§5.1). In an integration test, it is impossible if Python or a library rejects it before the project's code runs, though the rejection itself can be tested if the project relies on it. An input that only a type checker rejects is still possible.
- **Test only the syntax of the Python versions the project supports.** Where a newer way of writing something is available on all of them, don't add cases for the older way, even though it still runs. For example, a project on Python 3.12 or later tests `class Box[T]`, not `TypeVar` with `Generic[T]`.
- **No test may pass by luck.** Where a result could depend on something that varies between runs, such as the order of a set, choose inputs that fail for the mistake every time. Then break the code and run the test several times, in separate processes, to confirm that it does.
- **Boundaries**: test just below, exactly on, and just above every boundary (e.g. a 300-second limit → 299, 300, 301).
- **Elapsed time**: when the behaviour depends on real elapsed time that is not mocked, test either side of the boundary with a buffer large enough that the test's own runtime cannot flip the result (e.g. a 5-second timeout → 4 s and 6 s, not 4.999 s and 5.001 s). Prefer mocking the clock at point of use where the code allows it, then test exactly on the boundary too.
- **Strings**: test the base value, empty string, different case, leading whitespace and trailing whitespace. Drop a variant if it makes no sense for that function or couldn't catch a mistake the others miss.
- **Adversarial inputs**: test inputs a careless or hostile caller could pass, such as objects that compare equal but are not the same, values that cannot be hashed, look-alike values that differ only by identity, inputs that make the code loop or recurse, and inputs that are valid to Python but break an assumption the code makes.
- **Deliberate misuse**: a test that passes something a type checker rejects, such as too many type arguments, still belongs in the suite. Turn that rule off for the test folder in `pyproject.toml`, since tests have no comments to ignore it with.
- **Integration tests** cover every scenario end to end, including every edge and adversarial case, even where the unit tests already cover the pieces.

## 8. Breaking the code to check the tests

Do this when writing tests for a unit and when merging or removing tests, but not when only renaming or moving them.

- In a copy outside the project, never in the project itself, make one small mistake at a time, such as a dropped argument, a swapped order or `>=` for `>`, and confirm that a test fails for each.
- **Give each run with a break in it a time limit,** because a break can make a loop run forever. Tests on unbroken code never need one. A break that makes the tests run past the limit counts as caught.
- Check that each break really changes the code. One that replaces a line with itself, or never runs, proves nothing.
- Run the breaks against the unit tests and the integration tests separately, because each tree must be complete by itself (§3).
- Add a case for any mistake that no test catches. If none can be added, because the break changes nothing or no possible input shows it, tell the user which break it is and why.
- **Before removing a case, make a break aimed at it:** a mistake that this case would catch. Remove the case only if another one catches it too. Breaks you already have don't prove that a case is unnecessary, because none of them may be aimed at it. Never skip this because the mistake seems unlikely.
- **Changing a case's input or expected value counts as removing the old case,** so check it in the same way. If no other case covers the old one, keep it and add the new one beside it.
- **When merging or removing tests, run the same breaks before and after.** Every break caught before must still be caught.

## 9. Refactoring existing tests

- Apply every rule above. Move mocks, fixtures and helpers to their correct scope, split multi-assertion tests (parametrise where possible), reorder classes, tests and helpers, and remove type hints, docstrings that only repeat the name and every comment except the group comments (§6.2).
- Coverage must never go down. Removing a duplicate (§4.3) does not lower it. Keep every behaviour previously tested unless it contradicts the intended behaviour; if it does, ask the user.

## 10. Project setup

The project's `pyproject.toml` needs these settings:

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["src"]
addopts = ["--strict-markers", "--import-mode=importlib"]
markers = [
    "doc_example: covers an example or explicit rule given in the documentation (select with -m doc_example)",
]

[tool.coverage.run]
source = ["src", "tests"]
branch = true
omit = [".venv/*"]

[tool.coverage.report]
include_namespace_packages = true
```

- **`pythonpath`** makes the source packages importable. Drop it if the project has no `src/` directory.
- **`--strict-markers`** makes an unregistered marker an error, so `doc_example` must be listed.
- **`--import-mode=importlib`** lets test files with the same name sit in different directories without `__init__.py` files, which the unit and integration trees rely on. In the default mode they fail with "import file mismatch". (Tested with pytest 9.2.)
- **`source`** includes `tests`, so a line in a test or helper that never runs shows up as well. Use the project's own folders if it has no `src/` directory.
- **`branch`** checks that both outcomes of each `if` are tested.
- **`include_namespace_packages`** reports files that no test imports in folders without an `__init__.py`.
- **`omit`** is for VS Code's Testing tab, which passes `--cov=.` and so overrides `source`. It keeps installed packages out of the report. (Checked on pytest-cov 7.1.0, coverage 7.18.1 and VS Code's Python extension 2026.14.0.)

If ruff's `D` (pydocstyle) or `ANN` (annotations) rules are enabled, add them to `[tool.ruff.lint.per-file-ignores]` for `"tests/**"`, because most tests have no docstring and none have type hints (§4.2). Do the same for `S101` (assert) if bandit rules are enabled.

## 11. Checklist

These are the rules that are easiest to miss. Every other rule still applies.

- [ ] Every test or case that covers a documented example or rule is marked `doc_example`, and no others are.
- [ ] Every parametrised case has its id in `pytest.param`, not in an `ids=` list.
- [ ] Every test name and docstring is true for every one of its cases.
- [ ] Errors are matched on the part of the message that identifies them.
- [ ] No duplicate tests or helpers, and every removed case was checked with a break aimed at it.
- [ ] `helpers.py` is grouped and ordered as in §6.2.
- [ ] Every documented error is tested, or reported as not built yet.
- [ ] Coverage was measured for each kind of test on its own (§7), and every gap is closed or explained.
- [ ] Every deliberate break is caught by a test or explained to the user, and no test can pass by luck.
- [ ] Unit and integration tests were each judged on their own.
