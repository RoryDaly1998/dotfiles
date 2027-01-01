---
name: python-test-reviewing
description: How the test-reviewer and test-sub-reviewer agents review Python tests - what one part is, the commands for tests, breaks, coverage and checks, and the breaks that only Python needs. Only for use by those two agents during a test review; for writing or refactoring tests, use python-test-writing-and-refactoring.
---

# Reviewing Python tests

The `test-reviewer` and `test-sub-reviewer` agents say how a review runs. This skill holds what is different for Python. Every rule about the tests themselves is in `python-test-writing-and-refactoring`.

## Parts

- **A part is one test class.** The project keeps unit and integration tests apart, in `tests/unit/` and `tests/integration/`.
- **A unit has no tests** if it has no unit test class of its own.
- **Shared test code that only one part uses** is the class's own group in `helpers.py`. A reviewer may change that.
- **Everything else that is shared is a proposal:** other helpers, module-level fixtures and anything in a `conftest.py`. That includes moving one of the class's helpers to a shared group.
- **At the end, the main agent checks every `helpers.py`:** grouped and ordered as the test skill says, with nothing unused, repeated or at the wrong depth.

## Preparing the base copy

Copy `pyproject.toml` along with the source, tests and documentation. Leave out the virtual environment, because the commands below use the project's own.

## Commands

Run the tests from inside the copy, with the project's path filled in:

```
uv run --no-sync --project "<project>" python -B -m pytest -p no:cacheprovider
```

For the break runner, `<python>` is `uv run --no-sync --project "<project>" python`. If the project doesn't use uv, use its own Python for both, and say so in your report.

- **Coverage:** measure each kind of test on its own, as the test skill says. Before any run with `--cov`, set the `COVERAGE_FILE` environment variable to a path in your work folder outside `copy`, so that the coverage file doesn't show up in the diff.
- **Other checks:** run the lint, format and type checks that the project configures, such as ruff and ty. Ruff makes a `.ruff_cache` folder, so leave that out of every diff with `diff -r -x .ruff_cache`.

## What to look out for

- **Equal but different objects:** where a test compares with `==`, also try a break that returns an equal but different object, such as the later of two equal values. `==` can't show that, so if the intended behaviour says which object comes back, the case needs `is`.
- **Order that varies:** set a break's `runs` higher when the result could vary between runs, such as with the order of a set.
- **The `doc_example` marker:** a rule that is only in a docstring is intended behaviour, but it doesn't earn the marker.
- **Python versions:** when looking for bugs, try the oldest Python that the project supports as well, if it is installed.
