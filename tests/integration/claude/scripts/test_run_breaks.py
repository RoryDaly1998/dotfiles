import contextlib
import json
import subprocess
import sys
import time

import pytest

from claude.scripts import run_breaks
from tests.helpers import build_break
from tests.integration.claude.scripts.helpers import (
    CANNOT_LOAD,
    CAUGHT,
    ENDLESS_LOOP,
    FAILS_BOTH_TESTS,
    LEAVES_PROCESS,
    MISSED,
    PROJECT_FILES,
    run_main,
)


class TestMain:
    @pytest.fixture(scope="class")
    @classmethod
    def result(cls, tmp_path_factory):
        breaks = [
            CAUGHT,
            MISSED | {"caught_before": ["test"]},
            CANNOT_LOAD,
            FAILS_BOTH_TESTS,
            LEAVES_PROCESS,
        ]
        return run_main(
            tmp_path_factory.mktemp("main"),
            *breaks,
            CAUGHT | {"name": "not_chosen"},
            field="caught_after",
            options=[item["name"] for item in breaks],
        )

    @pytest.mark.doc_example
    def test_saves_ids_of_failing_tests_only_for_chosen_breaks(self, result):
        """The user's own pytest options are set to run no tests, which must make no difference."""
        assert result.saved == {
            "caught": ["tests/unit/test_source.py::test_add_one[one - positive]"],
            "missed": [],
            "cannot_load": ["tests/unit/test_source.py"],
            "fails_both_tests": [
                "tests/unit/test_source.py::test_add_one[one - positive]",
                "tests/unit/test_source.py::test_count_down",
            ],
            "leaves_process": [],
            "not_chosen": None,
        }

    @pytest.mark.doc_example
    def test_prints_only_uncaught_breaks_and_total(self, result):
        assert result.printed == (
            "missed: LOST, it was caught before\nleaves_process: missed\n3 of 5 breaks caught\n"
        )

    @pytest.mark.doc_example
    def test_leaves_project_unchanged(self, result):
        project = result.folder / "project"
        files = {
            path.relative_to(project).as_posix(): path.read_text(encoding="utf-8")
            for path in project.rglob("*")
            if path.is_file()
        }
        assert files == PROJECT_FILES

    @pytest.mark.doc_example
    def test_stops_process_that_a_test_left_running(self, result):
        output = result.folder / "writer_output.txt"
        size = output.stat().st_size
        time.sleep(1)
        assert output.stat().st_size == size


class TestMainFinal:
    @pytest.mark.doc_example
    def test_saves_first_failing_test_from_own_test_file_or_else_from_tree(self, tmp_path):
        result = run_main(tmp_path, FAILS_BOTH_TESTS, MISSED, options=["--final"])
        assert result.saved == {
            "fails_both_tests": ["tests/unit/test_source.py::test_add_one[one - positive]"],
            "missed": ["tests/unit/test_negative.py::test_add_one_to_negative_number"],
        }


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
            pytest.param(CAUGHT, "caught: used more than once", id="repeated_name"),
        ],
    )
    def test_exits_with_problem_of_unusable_break(self, tmp_path, item, message):
        with pytest.raises(SystemExit, match=message):
            run_main(tmp_path, CAUGHT, item)

    @pytest.mark.doc_example
    def test_saves_nothing_when_one_break_is_unusable(self, tmp_path):
        breaks = [CAUGHT, build_break("bad", old="missing")]
        with contextlib.suppress(SystemExit):
            run_main(tmp_path, *breaks)
        assert json.loads((tmp_path / "breaks.json").read_text(encoding="utf-8")) == breaks

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("test", "message"),
        [
            pytest.param(
                "assert False",
                "test_source.py already fails without a break",
                id="tests_already_fail",
            ),
            pytest.param(
                "pass",
                "test_source.py still passes when source.py can't load",
                id="tests_do_not_use_the_copy",
            ),
        ],
    )
    def test_exits_when_results_could_not_be_trusted(self, tmp_path, test, message):
        files = {"tests/unit/test_source.py": f"def test_source():\n    {test}\n"}
        with pytest.raises(SystemExit, match=message):
            run_main(tmp_path, CAUGHT, files=files)


class TestMainEndlessLoop:
    @pytest.fixture(scope="class")
    @classmethod
    def result(cls, tmp_path_factory, class_mocker):
        class_mocker.patch.object(run_breaks, "SMALLEST_LIMIT_SECONDS", 5)
        class_mocker.patch.object(run_breaks, "time").monotonic.return_value = 0
        return run_main(tmp_path_factory.mktemp("endless_loop"), ENDLESS_LOOP)

    @pytest.mark.doc_example
    def test_saves_time_limit(self, result):
        assert result.saved == {"endless_loop": ["time limit"]}

    def test_leaves_no_temporary_folder(self, result):
        """Windows can't delete the folder while a process still uses it."""
        assert list((result.folder / "temp").iterdir()) == []


class TestMainScript:
    def test_runs_main_when_started_as_a_script(self):
        command = [sys.executable, run_breaks.__file__, "--help"]
        result = subprocess.run(command, capture_output=True, text=True)
        assert "caught_before" in result.stdout
