"""Run deliberate mistakes ("breaks") against the tests and save which tests catch each one.

python-test-class-reviewer and python-test-reviewer describe the breaks.json file and how to use
this. Every break is checked before any test runs, so one bad break can't stop a long run partway.
The tests run in temporary copies of the given folder, which is never changed itself.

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
from typing import Any

PARSE_ERRORS = (SyntaxError, ValueError)
SMALLEST_LIMIT_SECONDS = 30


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
            for item, caught in zip(chosen, pool.map(run, chosen), strict=True):
                item[arguments.field] = caught
                text = json.dumps(breaks, indent=2, ensure_ascii=False)
                arguments.breaks.write_text(text + "\n", encoding="utf-8", newline="\n")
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

    for path in sorted({path for item in breaks for path in _test_paths(item, final)}):
        started = time.monotonic()

        if failed := _run_tests(worker, path, None, final):
            sys.exit(f"{path} already fails without a break: {', '.join(failed)}")

        slowest = max(slowest, time.monotonic() - started)

    workers.put(worker)
    limit = max(SMALLEST_LIMIT_SECONDS, 10 * slowest)

    for file, test_file in sorted({(item["file"], item["test_file"]) for item in breaks}):
        if file.endswith(".py"):
            text = (worker / "copy" / file).read_text(encoding="utf-8")
            item = {"file": file, "test_file": test_file, "old": text, "new": "raise RuntimeError"}

            if not _run_break(item, workers, limit, final=False):
                sys.exit(f"{test_file} still passes when {file} can't load, so it doesn't test it.")

    return limit


def _find_problem(item: dict[str, Any], folder: Path) -> str | None:
    """Return what is wrong with a break, or None if it really changes the code."""
    path = Path(item["file"])

    # Any other path could lead out of the temporary copies, and the break would change a real file.
    if path.anchor or ".." in path.parts or not (folder / path).is_file():
        return f"{item['file']} isn't the relative path of a file in {folder}"

    if item.get("runs", 1) < 1:
        return "runs must be at least 1"

    text = (folder / path).read_text(encoding="utf-8")

    if (count := text.count(item["old"])) != 1:
        return f"the old text is in the file {count} times, not once"

    try:
        same = _parse(item["file"], text) == _parse(item["file"], _break_text(item, folder))
    except PARSE_ERRORS as error:
        return f"the broken file isn't valid: {error}"

    return "it doesn't change what the file does" if same else None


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
    """Return what the text means, without the layout and comments of Python and JSON files.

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
    parser.add_argument("processes", type=int, help="how many pytest processes to run at once")
    parser.add_argument("names", nargs="*", help="run only the breaks with these names")
    parser.add_argument(
        "--final",
        action="store_true",
        help="stop at the first test that catches a break, and try every test in its tree if "
        "its own test file misses it",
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
    original = source.read_bytes()

    try:
        source.write_text(_break_text(item, worker / "copy"), encoding="utf-8", newline="\n")

        for path in _test_paths(item, final):
            runs = [_run_tests(worker, path, limit, final) for _ in range(item.get("runs", 1))]

            if all(runs):
                return runs[0]

        return []
    finally:
        # Without its worker, another break would wait for ever, and the error would never show.
        try:
            source.write_bytes(original)
        finally:
            workers.put(worker)


def _run_tests(worker: Path, path: str, limit: float | None, stop_at_first: bool) -> list[str]:
    """Run pytest in a worker's copy and return the ids of the tests that failed.

    A test can leave a process behind, which must not affect this run or the next. The output goes
    to a file, because waiting for a pipe that the process keeps open would hang. Each run has its
    own temporary folder, because Windows can't clear one that the process still uses.
    """
    folder = Path(tempfile.mkdtemp(dir=worker))
    command = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--tb=no", "-rfE"]
    command += ["--color=no", "--basetemp", str(folder / "temp")]
    command += [*(["-x"] if stop_at_first else []), path]
    # The user's own pytest options could change the output that is read below.
    environment = os.environ | {"PYTEST_ADDOPTS": "", "PYTHONDONTWRITEBYTECODE": "1"}

    with (folder / "output.txt").open("w", encoding="utf-8") as output:
        try:
            result = subprocess.run(
                command,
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
    # Lines before the summary can look the same, such as the ones that a test logs.
    summary = text.partition("= short test summary info =")[2]
    # The id can have any text in square brackets, even the " - " that comes before a message.
    line = r"^(?:FAILED|ERROR) ([^\[\n]+?(?:\[.*?\])?)(?: - .*)?$"
    failed = re.findall(line, summary, re.MULTILINE)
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


def _test_paths(item: dict[str, Any], final: bool) -> list[str]:
    """Return the paths to run for a break, in order, until one of them catches it."""
    return [item["test_file"], *([f"tests/{item['tree']}"] if final else [])]


if __name__ == "__main__":
    main()
