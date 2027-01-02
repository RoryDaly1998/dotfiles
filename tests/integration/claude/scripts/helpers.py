import json
import sys

import pytest

from claude.scripts import run_breaks
from tests.helpers import build_break

######################################
### HELPERS FOR test_run_breaks.py ###
######################################


### HELPERS FOR TestMainProblems ###


def run_main(folder, *breaks, arguments=("caught_before", "2")):
    (folder / "copy").mkdir()

    for name, text in SOURCES.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text, encoding="utf-8")

    path = folder / "breaks.json"
    path.write_text(json.dumps(breaks, ensure_ascii=False), encoding="utf-8")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(sys, "argv", ["run_breaks.py", str(path), str(folder), *arguments])
        run_breaks.main()


SOURCES = {
    "copy/[...name].jsonl": "1 a",
    "source.json": '{"number": 1, "text": "a"}',
    "source.py": "def add_one(number):\n    return number + 1\n",
    "source.txt": "café 1",
    "tests/source.Tests.ps1": "",
    "tests/source.bats": "",
    "tests/source.test.mjs": "",
    "tests/unit/test_source.py": "",
}
UNUSABLE_BREAK = build_break("bad", new="1")
