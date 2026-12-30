import contextlib
import io
import json
import sys
import types

import pytest

from claude.scripts import run_breaks
from tests.helpers import build_break

######################################
### HELPERS FOR test_run_breaks.py ###
######################################


def run_main(folder, *breaks, files=None, field="caught_before", options=()):
    for name, text in (PROJECT_FILES | (files or {})).items():
        (folder / "project" / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / "project" / name).write_text(text, encoding="utf-8")

    path = folder / "breaks.json"
    path.write_text(json.dumps(breaks), encoding="utf-8")
    (folder / "temp").mkdir()
    printed = io.StringIO()

    with pytest.MonkeyPatch.context() as patch, contextlib.redirect_stdout(printed):
        command = ["run_breaks.py", str(path), str(folder / "project"), field, "2", *options]
        patch.setattr(sys, "argv", command)
        patch.setattr(run_breaks.tempfile, "tempdir", str(folder / "temp"))
        patch.setenv("PYTEST_ADDOPTS", "--collect-only")
        patch.setenv("WRITER_OUTPUT", str(folder / "writer_output.txt"))
        run_breaks.main()

    saved = {item["name"]: item.get(field) for item in json.loads(path.read_text(encoding="utf-8"))}
    return types.SimpleNamespace(folder=folder, printed=printed.getvalue(), saved=saved)


CAUGHT = build_break("caught", old="number + 1", new="number + 2")
FAILS_BOTH_TESTS = build_break(
    "fails_both_tests",
    old="+ 1\n\n\ndef count_down(number):\n",
    new="+ 2\n\n\ndef count_down(number):\n    return 1\n",
)
MISSED = build_break("missed", old="number + 1", new="number + 1 if number > 0 else 0")
PROJECT_FILES = {
    "pyproject.toml": """\
[tool.pytest.ini_options]
pythonpath = ["."]
addopts = ["--import-mode=importlib"]
""",
    "source.py": """\
def add_one(number):
    return number + 1


def count_down(number):
    while number > 0:
        number -= 1

    return number
""",
    "tests/unit/test_negative.py": """\
import source


def test_add_one_to_negative_number():
    assert source.add_one(-5) == -4
""",
    "tests/unit/test_source.py": """\
import pytest

import source


@pytest.mark.parametrize("number", [pytest.param(1, id="one - positive")])
def test_add_one(number):
    assert source.add_one(number) == 2


def test_count_down(tmp_path):
    assert source.count_down(3) == 0
""",
    "tests/unit/test_writer.py": """\
import os
import pathlib
import subprocess
import sys
import time

import source


def test_leaves_process_running(tmp_path):
    output = pathlib.Path(os.environ["WRITER_OUTPUT"])
    writer = pathlib.Path(source.__file__).with_name("writer.py")
    subprocess.Popen([sys.executable, writer, output], cwd=tmp_path)

    while not output.exists():
        time.sleep(0.05)
""",
    "writer.py": """\
import sys
import time

for _ in range(1200):
    with open(sys.argv[1], "a") as file:
        file.write(".")

    time.sleep(0.05)
""",
}


### HELPERS FOR TestMain ###


CANNOT_LOAD = build_break(
    "cannot_load", old="def add_one", new="raise RuntimeError\n\n\ndef add_one"
)
LEAVES_PROCESS = MISSED | {"name": "leaves_process", "test_file": "tests/unit/test_writer.py"}


### HELPERS FOR TestMainEndlessLoop ###


ENDLESS_LOOP = build_break("endless_loop", old="number -= 1", new="number -= 0")
