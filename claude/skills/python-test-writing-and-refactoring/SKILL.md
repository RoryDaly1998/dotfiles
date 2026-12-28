---
name: python-test-writing-and-refactoring
description: Rules for writing or refactoring Python unit and integration tests with pytest - layout (tests/unit and tests/integration), one test class per function/class/method, ordering, patching at point of use, mock/fixture/helper placement, the integration and doc_example markers, and full base/edge/boundary/failure/adversarial coverage. Use only when writing, extending or refactoring Python tests; not for writing production code.
---

# Python test writing and refactoring

Follow every rule below when writing new tests or refactoring existing ones. These rules are not optional.

## 1. Intended behaviour comes first

- Design tests against the **intended** behaviour, taken from the plan, any architecture docs, contracts and the user. Never derive expected values by reading what the current code returns.
- Never write a test to fit existing code, and never weaken a test (loosen an assertion, delete a case, widen a tolerance, mark it xfail/skip) so that weak or incorrect code passes. If a test fails because the code is wrong, fix the code or report the defect.
- If the intended behaviour of any case is unknown or ambiguous, **ask the user** before writing that test. If you cannot ask directly, stop and return the questions.

## 2. Layout and configuration

- Use **pytest** with **pytest-mock** (`mocker`) for all tests.
- **There are two kinds of test.** A **unit test** covers one unit with every collaborator mocked (§4). An **integration test** runs the real code together, to check that the units work as a whole (§4.1). Every unit has unit tests. Write integration tests only when the user asks for them.
- **Judge each kind of test on its own.** When writing, reviewing or deciding on unit tests, never look at the integration tests, and never look at the unit tests when doing the same for integration tests. Each tree must be complete by itself, so a gap in one is never excused by what the other covers. This applies to the tests themselves, not to shared helpers and fixtures (§4).
- Configure pytest in `pyproject.toml` so tests live in a separate `tests/` directory, and register the `integration` marker:

  ```toml
  [tool.pytest.ini_options]
  testpaths = ["tests"]
  pythonpath = ["src"]
  addopts = ["--strict-markers", "--import-mode=importlib"]
  markers = [
      "integration: runs the real code together, with no collaborators mocked (deselect with -m \"not integration\")",
      "doc_example: covers an example or explicit rule given in the documentation (select with -m doc_example)",
  ]
  ```

  `importlib` mode lets test files with the same name sit in different directories without `__init__.py` files, which the unit and integration trees rely on. `pythonpath = ["src"]` makes the source packages importable (drop it if the project has no `src/` directory). `--strict-markers` makes an unregistered marker an error, so both markers must be listed.

- `tests/` sits at the repository root and holds two trees, `tests/unit/` and `tests/integration/`. Each mirrors the project's Python layout one-to-one, whatever the directories are called: one test file per source file, at the same relative path, with a `test_` prefix. If the Python code lives under `src/`, mirror the contents of `src/` and leave out the `src` segment. Python outside `src/` mirrors at its own path. A source file with no integration tests has no file in `tests/integration/`. Examples:
  - `src/my_package/stores/job_store.py` → `tests/unit/my_package/stores/test_job_store.py`, and `tests/integration/my_package/stores/test_job_store.py` if it has integration tests
  - `src/my_package/webhook/handler.py` → `tests/unit/my_package/webhook/test_handler.py`
  - `scripts/build.py` → `tests/unit/scripts/test_build.py`
- Every integration test file starts, after its imports, with `pytestmark = pytest.mark.integration`, so `pytest -m "not integration"` runs the unit tests alone and plain `pytest` runs both.
- Mark every test, unit or integration, that covers an example or an explicit rule given in the project's documentation (such as the README or a design doc, but not docstrings) with `@pytest.mark.doc_example`, so `pytest -m doc_example` checks that the documentation still holds.
- Do not add `__init__.py` files under `tests/`. Import helpers by their full path from the repository root, e.g. `from tests.unit.my_package.webhook.helpers import build_event`; a bare `from helpers import ...` does not work in `importlib` mode. (Tested with pytest 9.2: in the default import mode, two `test_handler.py` files in different directories fail with "import file mismatch" unless the directories are packages. `importlib` mode avoids that without `__init__.py` files. Tests importing from a `helpers.py` need the full path because a bare import fails in `importlib` mode.)
- Tests have no docstrings or type hints, so if ruff's `D` (pydocstyle) or `ANN` (annotations) rules are enabled, add them to `[tool.ruff.lint.per-file-ignores]` for `"tests/**"`. Do the same for `S101` (assert) if bandit rules are enabled.

## 3. Structure of a test file

In this order:

1. Imports.
2. Module-level fixtures and mocks shared by more than one test class.
3. Test classes, in the order their targets appear in the source file.

Rules:

- **One test class per unit** (unit tests): each class maps to exactly one function, class or method. Name it `Test<Name>` in PascalCase: `parse_summary` → `TestParseSummary`. For a method, prefix the owning class so names never collide: `JobStore.transition` → `TestJobStoreTransition`. The class-level test class (`TestJobStore`) covers construction and class-level behaviour (`__init__`, validation, class attributes); every other method gets its own test class.
- **Order tests within a class by the line of code they exercise**, top of the function first. Parametrised cases follow the same order.
- **Integration test classes are grouped by scenario** (integration tests). Each class is named after the unit the test enters through, followed by the area it covers. Order the classes from the simplest scenario to the most involved, and the tests within each from the plain case to the edge and adversarial cases.
- **Test method names state directly what the test asserts,** naming the call, return value or error it checks, not the behaviour it stands for: `test_calls_save_only_for_changed_items`, not `test_ignores_unchanged_items`. Other examples: `test_returns_none_for_unknown_channel`, `test_raises_value_error_on_expired_timestamp`, `test_does_not_call_send_when_queue_empty`.
- **Use `propagates` for an error that comes from something the unit calls,** and `raises` only for an error the unit raises itself: `test_propagates_error_from_load_file`, but `test_raises_value_error_when_name_is_empty`. The name then says whose error it is.
- **A test name is true for every one of its cases, in plain words.** A test that also covers `None` or a list is not `test_returns_each_user_once` but `test_returns_each_value_once`. When the unit gains a branch, check that the existing names still hold.
- **Helpers have generic names that say what they are or do in the test,** not names from a real or invented domain: `PlainClass`, `FirstError` and `SharedErrorModel`, not `LoggingMixin`, `NotFound` or `GitHubModel`. A domain name makes the reader wonder what the domain has to do with the case. This holds for type aliases and constants as well as classes, and for helpers that stand in for an example from the documentation.
- **No docstrings, type hints or comments** anywhere in test files.
- **One assertion per test.** Use `@pytest.mark.parametrize` (with `ids=`) to cover several inputs of the same shape instead of adding assertions. A `pytest.raises` block or a single `assert_called_once_with` counts as the one assertion.
- **No duplicate tests.** Merge tests of the same shape into one parametrised test, and keep a case only if it could catch a mistake that no other case would.
- **Match the part of the message that identifies the error:** `pytest.raises(TypeError, match="left unfilled")`, not a bare `pytest.raises(TypeError)`, which would also pass on an unrelated error. Leave `match` out only when the type alone identifies the error.

## 4. Isolation and mocking

This section applies to unit tests. Integration tests follow §4.1 instead.

- A test covers **only the logic of the unit under test**. Never test secondary functions, dependencies or integrations. Don't test inputs that can never reach the unit, such as ones another unit always rejects before calling it. Do test inputs that reach the unit and are deliberately skipped or passed on unchanged, because leaving them alone is behaviour too. Mock every collaborator the unit calls: other functions in the same module, other modules, third-party libraries, network, filesystem, environment, clock and randomness.
- **Patch at the point of use, never where the thing is defined.** Patch the name in the namespace of the module under test:
  - `my_package/clients/slack.py` does `from my_package.config import get_config` → patch `"my_package.clients.slack.get_config"`, not `"my_package.config.get_config"`.
  - `my_package/slack_verify.py` does `import time` → patch `"my_package.slack_verify.time"`, not `"time.time"`.
- Place each mock or fixture at the **narrowest scope that covers every user of it**:

  | Used by | Put it |
  |---|---|
  | One test | Inside that test |
  | Several tests in one class | A fixture method on that class |
  | Several classes in one file | A module-level fixture at the top of the file |
  | Several files in one directory | `conftest.py` in that directory |
  | Files in several directories | `conftest.py` in the lowest directory that contains all of them |

- Use `autouse=True` only when every test in the fixture's scope needs it; otherwise request the fixture by name.
- **Set up only what the test needs.** Don't give a mock a return value or side effect that makes no difference to the result.
- **Helpers** (functions that are not fixtures, such as builders and factories, and the classes, type aliases and constants the tests use) go in a separate `helpers.py` next to the test files that use them. If several directories use a helper, move it to a `helpers.py` in the lowest directory that contains all of them, following the same rule as for conftest. A helper used by both unit and integration tests therefore goes in `tests/helpers.py`. Never define helpers inside a test file.

### 4.1 Integration tests

- **Run the project's own code for real.** Mock none of the project's functions, classes or modules. The point is to check that they work together, so an integration test covers behaviour that the unit tests already cover piece by piece.
- **Still replace anything that leaves the process or varies between runs:** network, filesystem, environment, clock and randomness. Prefer the library's own test doubles where they exist, such as `httpx.MockTransport`, over patching. Patch at the point of use, as in §4.
- **Every other rule still applies:** one assertion per test, parametrise inputs of the same shape, no docstrings, type hints or comments, and mocks, fixtures and helpers at the narrowest shared scope.

## 5. Coverage

Every function, class and method is fully unit-tested. For each unit, cover:

- **Happy path for every type of input** it accepts (each accepted type, each enum member, each optional argument given and omitted).
- **Every edge case**: empty, `None`, zero, negative, single item vs many, duplicates, unusual but valid values.
- **Every error path**: each `raise`, each `except` branch, each early return, each validation failure. Where two errors could apply to the same input, test which one is raised.
- **Every branch** of every `if`/`match`/loop (zero, one and many iterations).

Specific rules:

- **Boundaries**: test just below, exactly on, and just above every boundary (e.g. a 300-second limit → 299, 300, 301).
- **Elapsed time**: when the behaviour depends on real elapsed time that is not mocked, test either side of the boundary with a buffer large enough that the test's own runtime cannot flip the result (e.g. a 5-second timeout → 4 s and 6 s, not 4.999 s and 5.001 s). Prefer mocking the clock at point of use where the code allows it, then test exactly on the boundary too.
- **Strings**: test the base value, empty string, different case, leading whitespace and trailing whitespace. Drop a variant if it makes no sense for that function or couldn't catch a mistake the others miss.
- **Adversarial inputs**: test inputs a careless or hostile caller could pass, such as objects that compare equal but are not the same, values that cannot be hashed, look-alike values that differ only by identity, inputs that make the code loop or recurse, and inputs that are valid to Python but break an assumption the code makes.
- **Deliberate misuse**: a test that passes something a type checker rejects, such as too many type arguments, still belongs in the suite. Turn that rule off for the test folder in `pyproject.toml`, since tests have no comments to ignore it with.
- **Integration tests** cover every scenario end to end, including every edge and adversarial case, even where the unit tests already cover the pieces.

## 6. Refactoring existing tests

- Apply every rule above. Move mocks, fixtures and helpers to their correct scope, split multi-assertion tests (parametrise where possible), reorder classes and tests, and remove docstrings, comments and type hints.
- Coverage must never go down. Removing a duplicate (§3) does not lower it. Keep every behaviour previously tested unless it contradicts the intended behaviour; if it does, ask the user.
- Never change an expected value to match the code without confirming the intended behaviour.

## 7. Workflow

1. Read the unit under test and its spec. List its inputs, branches, boundaries and error paths before writing any test.
2. Resolve any unknown intended behaviour with the user.
3. Write the tests following sections 2-5.
4. Run `pytest` on the new test file, then the full suite, unless the repo's `CLAUDE.md` limits which tests run locally.
5. A failing test means the code or the test design is wrong against intended behaviour - fix the code or report the defect. Never weaken the test.
6. Break the code to check the tests. In a copy outside the project, never in the project itself, make one small mistake at a time, such as a dropped argument, a swapped order or `>=` for `>`, and confirm that a test fails for each. Add a case for any mistake that no test catches.
7. Walk the checklist below.

## 8. Checklist

- [ ] Test file mirrors the source path under `tests/unit/` or `tests/integration/`; no `__init__.py` under `tests/`; helpers imported by full path.
- [ ] `integration` and `doc_example` markers registered in `pyproject.toml`; every integration file sets `pytestmark = pytest.mark.integration`; every test of a documented example or rule has `@pytest.mark.doc_example`.
- [ ] Unit tests: one `Test<Name>` class per function, class and method, ordered as in the source file. Integration tests: classes named `Test<Name><Area>`, simplest scenario first.
- [ ] Tests within each class ordered by the line they exercise.
- [ ] Test names true for every case.
- [ ] One assertion per test; parametrised where inputs share a shape; no duplicates.
- [ ] Errors matched on the part of the message that identifies them.
- [ ] No docstrings, type hints or comments.
- [ ] Unit tests: every collaborator mocked, patched at point of use. Integration tests: only what leaves the process or varies between runs replaced.
- [ ] Mocks, fixtures and helpers at the narrowest shared scope; helpers in `helpers.py`.
- [ ] Happy path per input type, edge cases, adversarial inputs, error paths and every branch covered.
- [ ] Boundaries tested below, on and above; elapsed-time boundaries tested either side with a buffer.
- [ ] Strings tested for base, empty, case, leading and trailing whitespace.
- [ ] Every deliberate break of the code is caught by a test.
- [ ] Expected values come from intended behaviour, not the current code.
- [ ] Unit and integration tests each judged on their own, without looking at the other tree's tests.
