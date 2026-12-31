import contextlib
import json
import subprocess
import sys

import pytest

from claude.scripts import run_breaks
from tests.helpers import build_break
from tests.integration.claude.scripts.helpers import run_main


class TestMainProblems:
    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("item", "message"),
        [
            pytest.param(
                build_break("bad", old="missing"),
                "bad: the old text is in the file 0 times",
                id="old_text_missing",
            ),
            pytest.param(
                build_break("bad", old="number + 1", new="("),
                "bad: the broken file isn't valid",
                id="invalid_python",
            ),
            pytest.param(
                build_break("bad", old="number + 1", new="(number + 1)"),
                "bad: it doesn't change",
                id="same_meaning",
            ),
            pytest.param(build_break(), "first: used more than once", id="repeated_name"),
        ],
    )
    def test_exits_with_problem_of_unusable_break(self, tmp_path, item, message):
        with pytest.raises(SystemExit, match=message):
            run_main(tmp_path, build_break(), item)

    @pytest.mark.doc_example
    def test_saves_nothing_when_one_break_is_unusable(self, tmp_path):
        breaks = [build_break(), build_break("bad", old="missing")]
        with contextlib.suppress(SystemExit):
            run_main(tmp_path, *breaks)
        assert json.loads((tmp_path / "breaks.json").read_text(encoding="utf-8")) == breaks


class TestMainScript:
    def test_runs_main_when_started_as_a_script(self):
        command = [sys.executable, run_breaks.__file__, "--help"]
        result = subprocess.run(command, capture_output=True, text=True)
        assert "caught_before" in result.stdout
