import json
import sys

import pytest

from claude.scripts import run_breaks

######################################
### HELPERS FOR test_run_breaks.py ###
######################################


### HELPERS FOR TestMainProblems ###


def run_main(folder, *breaks):
    source = "def add_one(number):\n    return number + 1\n"
    (folder / "source.py").write_text(source, encoding="utf-8")
    path = folder / "breaks.json"
    path.write_text(json.dumps(breaks), encoding="utf-8")

    with pytest.MonkeyPatch.context() as patch:
        command = ["run_breaks.py", str(path), str(folder), "caught_before", "2"]
        patch.setattr(sys, "argv", command)
        run_breaks.main()
