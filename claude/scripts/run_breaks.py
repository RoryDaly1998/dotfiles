"""Run deliberate mistakes ("breaks") against the tests and save which tests catch each one.

test-sub-reviewer and test-reviewer describe the breaks.json file and how to use this. Every break
is checked before any test runs, so one bad break can't stop a long run partway. The tests run in
temporary copies of the given folder, which is never changed itself. The name of a test file says
which tool runs it: pytest, Node's test runner, Pester or bats.

It must also run on the Python version of the project under review, which can be older than this
repo's.
"""

import argparse
import ast
import functools
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, NamedTuple

TYPESCRIPT = ("ts", "mts", "cts")
JAVASCRIPT = ("js", "mjs", "cjs", *TYPESCRIPT)
PARSE_ERRORS = (SyntaxError, ValueError)
POWERSHELL = "pwsh" if shutil.which("pwsh") else "powershell"
SMALLEST_LIMIT_SECONDS = 30

# What a source file holds instead of its own code when it must not load.
UNLOADABLE = {
    "py": "raise RuntimeError",
    "ps1": "throw 'broken'",
    "sh": "exit 1",
    **dict.fromkeys(JAVASCRIPT, "throw new Error()"),
}

# Node can't load a plain JavaScript file with types in it, so they are only removed when this is
# run with the argument "typescript".
NODE_CHECK = """
let text = require("fs").readFileSync(0, "utf8")
try {
  if (process.argv[1] === "typescript") text = require("module").stripTypeScriptTypes(text)
  new (require("vm").SourceTextModule)(text)
} catch (error) {
  console.error(error.message)
  process.exitCode = 1
}
"""

POWERSHELL_CHECK = """
$problems = $null
$text = [Console]::In.ReadToEnd()
[void][Management.Automation.Language.Parser]::ParseInput($text, [ref]$null, [ref]$problems)
$problems | ForEach-Object { [Console]::Error.WriteLine($_.Message) }
exit $problems.Count
"""

NODE_COMMAND = ["node", "--no-warnings", "--experimental-vm-modules", "-e", NODE_CHECK]

# Commands that read code and fail if its syntax is wrong, without running it. Python is checked in
# _parse.
SYNTAX_CHECKS = {
    "ps1": [POWERSHELL, "-NoProfile", "-Command", POWERSHELL_CHECK],
    "sh": ["bash", "-n"],
    **dict.fromkeys(JAVASCRIPT, NODE_COMMAND),
    **dict.fromkeys(TYPESCRIPT, [*NODE_COMMAND, "typescript"]),
}

PESTER_RUN = """
$config = New-PesterConfiguration
$config.Run.Path = '{path}'
$config.Run.PassThru = $true
$config.Run.SkipRemainingOnFailure = '{skip}'
$config.Output.Verbosity = 'None'
$config.Filter.FullName = '{filter}'
$result = Invoke-Pester -Configuration $config
$result.Failed | ForEach-Object {{ 'FAILED ' + $_.ExpandedPath }}
$result.FailedContainers | ForEach-Object {{ 'FAILED ' + $_.Item }}
exit [int]($result.Result -ne 'Passed' -or $result.PassedCount -eq 0)
"""

# The lines in each tool's output that name a failed test. A pytest id can have any text in square
# brackets, even the " - " that comes before a message.
FAILED_LINES = {
    "pytest": r"^(?:FAILED|ERROR) ([^\[\n]+?(?:\[.*?\])?)(?: - .*)?$",
    "node": r"^ *not ok \d+ - (.*)$",
    "Pester": r"^FAILED (.*)$",
    "bats": r"^not ok \d+ (.*)$",
}


class Target(NamedTuple):
    """The tests to run for a break: a file or a folder, and the tool that runs it.

    The filter picks tests by name, for when a whole file is too slow. It uses the tool's own
    syntax, and only Pester and bats have one.
    """

    tool: str
    path: str
    filter: str = ""


def main() -> None:
    """Check the breaks, run them, save the results and print the ones that no test caught."""
    arguments = _parse_arguments()
    breaks = json.loads(arguments.breaks.read_text(encoding="utf-8"))
    chosen = [item for item in breaks if not arguments.names or item["name"] in arguments.names]

    if problems := _find_problems(breaks, chosen, arguments.names, arguments.folder):
        sys.exit("Nothing was run. Fix these first:\n" + "\n".join(problems))

    root = Path(tempfile.mkdtemp(prefix="run_breaks_"))

    try:
        workers = _make_workers(root, arguments.folder, arguments.processes)
        limit = _check_setup(chosen, workers, arguments.final)
        run = functools.partial(_run_break, workers=workers, limit=limit, final=arguments.final)

        with ThreadPoolExecutor(arguments.processes) as pool:
            results = zip(chosen, pool.map(run, chosen), strict=True)

            for done, (item, caught) in enumerate(results, 1):
                item[arguments.field] = caught
                text = json.dumps(breaks, indent=2, ensure_ascii=False)
                arguments.breaks.write_text(text + "\n", encoding="utf-8", newline="\n")

                if done % 20 == 0:
                    print(f"{done} of {len(chosen)} breaks run", flush=True)
    finally:
        _stop_processes(root.name)
        shutil.rmtree(root, ignore_errors=True)

    _print_results(chosen, arguments.field)


def _break_text(item: dict[str, Any], folder: Path) -> str:
    """Return the text of the source file with the break in it."""
    text = (folder / item["file"]).read_text(encoding="utf-8")
    return text.replace(item["old"], item["new"])


def _check_setup(
    breaks: list[dict[str, Any]], workers: queue.SimpleQueue[Path], final: bool
) -> float:
    """Check that the results can be trusted, and return the time limit for a break in seconds.

    The tests must pass without a break. They must also fail when a source file can't load,
    because otherwise they are testing some other copy of it and every break would look missed.
    Only runs with a break have a limit, because a break can cause an endless loop.
    """
    worker = workers.get()
    slowest = 0.0

    for target in sorted({target for item in breaks for target in _targets(item, final)}):
        started = time.monotonic()

        if failed := _run_tests(worker, target, None, final):
            sys.exit(f"{target.path} already fails without a break: {', '.join(failed)}")

        slowest = max(slowest, time.monotonic() - started)

    workers.put(worker)
    limit = max(SMALLEST_LIMIT_SECONDS, 10 * slowest)

    for file, target in sorted({(item["file"], _targets(item, False)[0]) for item in breaks}):
        if new := UNLOADABLE.get(_suffix(file)):
            old = (worker / "copy" / file).read_text(encoding="utf-8")
            item = {"file": file, "test_file": target.path, "filter": target.filter}

            if not _run_break(item | {"old": old, "new": new}, workers, limit, final=False):
                sys.exit(
                    f"{target.path} still passes when {file} can't load, so it doesn't test it."
                )

    return limit


def _command(target: Target, worker: Path, folder: Path, stop_at_first: bool) -> list[str]:
    """Return the command that runs the tests in a worker's copy.

    It always has the path of the worker in it, because _stop_processes looks for that.
    """
    path = worker / "copy" / target.path

    if target.tool == "node":
        names = f"{{{','.join(JAVASCRIPT)}}}"
        pattern = path if path.is_file() else path / "**" / f"*.test.{names}"
        return ["node", "--test", "--test-reporter=tap", str(pattern)]

    if target.tool == "Pester":
        quoted = {"path": str(path).replace("'", "''"), "filter": target.filter.replace("'", "''")}
        script = PESTER_RUN.format(skip="Run" if stop_at_first else "None", **quoted)
        return [POWERSHELL, "-NoProfile", "-Command", script]

    if target.tool == "bats":
        chosen = ["--filter", target.filter] if target.filter else []
        return ["bats", "--tap", "--recursive", *chosen, str(path)]

    command = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--tb=no", "-rfE"]
    command += ["--color=no", "--basetemp", str(folder / "temp")]
    return [*command, *(["-x"] if stop_at_first else []), target.path]


def _find_problem(item: dict[str, Any], folder: Path) -> str | None:
    """Return what is wrong with a break, or None if it really changes the code."""
    path = Path(item["file"])

    # Any other path could lead out of the temporary copies, and the break would change a real file.
    if path.anchor or ".." in path.parts or not (folder / path).is_file():
        return f"{item['file']} isn't the relative path of a file in {folder}"

    if item.get("runs", 1) < 1:
        return "runs must be at least 1"

    if (tool := _tool(item["test_file"])) is None:
        return f"no test tool runs {item['test_file']}"

    if item.get("filter") and tool not in ("Pester", "bats"):
        return f"{tool} tests can't have a filter"

    # A tool can pass when it finds no tests, and the break would look missed.
    if not (folder / item["test_file"]).is_file():
        return f"{item['test_file']} isn't a file in {folder}"

    if not (folder / "tests" / item["tree"]).is_dir():
        return f"tests/{item['tree']} isn't a folder in {folder}"

    text = (folder / path).read_text(encoding="utf-8")

    if (count := text.count(item["old"])) != 1:
        return f"the old text is in the file {count} times, not once"

    broken = _break_text(item, folder)

    try:
        same = _parse(item["file"], text) == _parse(item["file"], broken)
    except PARSE_ERRORS as error:
        return f"the broken file isn't valid: {error}"

    if same:
        return "it doesn't change what the file does"

    error = _syntax_error(item["file"], broken)
    return f"the broken file isn't valid: {error}" if error else None


def _find_problems(
    breaks: list[dict[str, Any]], chosen: list[dict[str, Any]], names: list[str], folder: Path
) -> list[str]:
    """Return a line for each unknown name, repeated name and break that can't be used."""
    known = [item["name"] for item in breaks]
    problems = [f"{name}: no break has this name" for name in names if name not in known]
    problems += [
        f"{name}: used more than once" for name in sorted(set(known)) if known.count(name) > 1
    ]
    found = [(item["name"], _find_problem(item, folder)) for item in chosen]
    return problems + [f"{name}: {problem}" for name, problem in found if problem]


def _make_workers(root: Path, folder: Path, processes: int) -> queue.SimpleQueue[Path]:
    """Copy the folder once for each process, so that breaks can't affect each other."""
    workers = queue.SimpleQueue()

    for number in range(processes):
        ignore = shutil.ignore_patterns("__pycache__")
        shutil.copytree(folder, root / str(number) / "copy", ignore=ignore)
        workers.put(root / str(number))

    return workers


def _parse(file: str, text: str) -> str:
    """Return what the text means, without the layout of Python and JSON or Python's comments.

    Python is compiled too, because some mistakes, such as a return outside a function, only show
    then. JSON is turned back into text, because Python counts 1, 1.0 and true as equal.
    """
    if file.endswith(".py"):
        tree = ast.parse(text)
        compile(tree, file, "exec")
        return ast.dump(tree)

    return json.dumps(json.loads(text), sort_keys=True) if file.endswith(".json") else text


def _parse_arguments() -> argparse.Namespace:
    """Read the command line."""
    parser = argparse.ArgumentParser(description="Run breaks and save which tests catch them.")
    parser.add_argument("breaks", type=Path, help="the breaks.json file, which is updated")
    parser.add_argument("folder", type=Path, help="the copy of the project to test")
    parser.add_argument("field", choices=["caught_before", "caught_after"], help="where to save")
    parser.add_argument("processes", type=int, help="how many test processes to run at once")
    parser.add_argument("names", nargs="*", help="run only the breaks with these names")
    parser.add_argument(
        "--final",
        action="store_true",
        help="try every test in a break's tree if its own test file misses it, and stop pytest and "
        "Pester at the first test that catches it",
    )
    # Plain parse_args refuses names after --final on older versions of Python.
    arguments = parser.parse_intermixed_args()

    if arguments.processes < 1:
        parser.error("argument processes: must be at least 1")

    return arguments


def _print_results(breaks: list[dict[str, Any]], field: str) -> None:
    """Print each break that no test caught, and how many were caught."""
    missed = [item for item in breaks if not item[field]]

    for item in missed:
        result = "LOST, it was caught before" if item.get("caught_before") else "missed"
        print(f"{item['name']}: {result}")

    print(f"{len(breaks) - len(missed)} of {len(breaks)} breaks caught")


def _run_break(
    item: dict[str, Any], workers: queue.SimpleQueue[Path], limit: float, final: bool
) -> list[str]:
    """Return the tests that catch a break, or an empty list if any of its runs misses it."""
    worker = workers.get()
    source = worker / "copy" / item["file"]

    # Without its worker, another break would wait for ever, and the error would never show.
    try:
        original = source.read_bytes()

        try:
            broken = _break_text(item, worker / "copy")
            source.write_text(broken, encoding="utf-8", newline="\n")

            for target in _targets(item, final):
                count = item.get("runs", 1)
                runs = [_run_tests(worker, target, limit, final) for _ in range(count)]

                if all(runs):
                    return runs[0]

            return []
        finally:
            source.write_bytes(original)
    finally:
        workers.put(worker)


def _run_tests(worker: Path, target: Target, limit: float | None, stop_at_first: bool) -> list[str]:
    """Run the tests in a worker's copy and return the ids of the ones that failed.

    A test can leave a process behind, which must not affect this run or the next. The output goes
    to a file, because waiting for a pipe that the process keeps open would hang. Each run has its
    own temporary folder, because Windows can't clear one that the process still uses.
    """
    folder = Path(tempfile.mkdtemp(dir=worker))
    # The user's own pytest options could change the output that is read below.
    environment = os.environ | {"PYTEST_ADDOPTS": "", "PYTHONDONTWRITEBYTECODE": "1"}

    with (folder / "output.txt").open("w", encoding="utf-8") as output:
        try:
            result = subprocess.run(
                _command(target, worker, folder, stop_at_first),
                cwd=worker / "copy",
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.STDOUT,
                timeout=limit,
            )
        except subprocess.TimeoutExpired:
            _stop_processes(f"{worker.parent.name}{os.sep}{worker.name}{os.sep}")
            return ["time limit"]

    if result.returncode == 0:
        return []

    text = (folder / "output.txt").read_text(encoding="utf-8", errors="replace")

    if target.tool == "pytest":
        # Lines before the summary can look the same, such as the ones that a test logs.
        text = text.partition("= short test summary info =")[2]

    failed = re.findall(FAILED_LINES[target.tool], text, re.MULTILINE)
    # A test that fails and then has an error while it cleans up is listed twice.
    return list(dict.fromkeys(failed)) or [f"exit code {result.returncode}"]


def _stop_processes(text: str) -> None:
    """Stop every process with the text in its command line.

    Tests can leave processes of their own behind, which stopping pytest doesn't stop. The text is
    always part of a temporary folder's unique name, so nothing else can match.
    """
    if sys.platform == "win32":
        script = (
            "Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and "
            f"$_.CommandLine -and $_.CommandLine.Contains('{text}') }} | ForEach-Object "
            "{ Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
        )
        command = ["powershell", "-NoProfile", "-Command", script]
    else:
        command = ["pkill", "-KILL", "-f", text]

    subprocess.run(command, capture_output=True)


def _suffix(file: str) -> str:
    """Return the last part of a file's name, such as py."""
    return file.rpartition(".")[2]


def _syntax_error(file: str, text: str) -> str | None:
    """Return what is wrong with the syntax of code in a language that has its own checker.

    Code that can't load fails every test, which says nothing about the tests.
    """
    if (command := SYNTAX_CHECKS.get(_suffix(file))) is None:
        return None

    # PowerShell 7 can refuse correct code that starts with a byte order mark.
    text = text.removeprefix("\ufeff")
    result = subprocess.run(command, input=text, capture_output=True, text=True, encoding="utf-8")
    return result.stderr.strip() if result.returncode else None


def _targets(item: dict[str, Any], final: bool) -> list[Target]:
    """Return the tests to run for a break, in order, until one of them catches it.

    A break with a filter never runs the whole tree, which the filter is there to avoid.
    """
    tool = str(_tool(item["test_file"]))
    own = Target(tool, item["test_file"], item.get("filter", ""))
    return [own, Target(tool, f"tests/{item['tree']}")] if final and not own.filter else [own]


def _tool(test_file: str) -> str | None:
    """Return the tool that runs a test file, or None if there is none."""
    if test_file.endswith(".Tests.ps1"):
        return "Pester"

    if re.search(rf"\.test\.({'|'.join(JAVASCRIPT)})$", test_file):
        return "node"

    return {"py": "pytest", "bats": "bats"}.get(_suffix(test_file))


if __name__ == "__main__":
    main()
