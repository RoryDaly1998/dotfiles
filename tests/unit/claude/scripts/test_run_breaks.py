import argparse
import contextlib
import json
import os
import queue
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock, call

import pytest

from claude.scripts import run_breaks
from tests.helpers import build_break


@pytest.fixture
def stop_processes(mocker):
    return mocker.patch.object(run_breaks, "_stop_processes")


@pytest.fixture
def worker(tmp_path):
    (tmp_path / "0" / "copy").mkdir(parents=True)
    return tmp_path / "0"


@pytest.fixture
def workers(worker):
    workers = queue.SimpleQueue()
    workers.put(worker)
    return workers


class TestMain:
    @pytest.fixture
    def arguments(self, mocker, tmp_path):
        arguments = argparse.Namespace(
            breaks=tmp_path / "breaks.json",
            folder=Path("project"),
            field="caught_after",
            processes=2,
            names=[],
            final=False,
        )
        breaks = [build_break("first"), build_break("second", new="é")]
        arguments.breaks.write_text(json.dumps(breaks), encoding="utf-8")
        mocker.patch.object(run_breaks, "_parse_arguments", return_value=arguments)
        return arguments

    @pytest.fixture(autouse=True)
    def check_setup(self, mocker):
        return mocker.patch.object(run_breaks, "_check_setup")

    @pytest.fixture(autouse=True)
    def find_problems(self, mocker):
        return mocker.patch.object(run_breaks, "_find_problems", return_value=[])

    @pytest.fixture(autouse=True)
    def make_workers(self, mocker):
        return mocker.patch.object(run_breaks, "_make_workers")

    @pytest.fixture(autouse=True)
    def mkdtemp(self, mocker):
        return mocker.patch.object(run_breaks, "tempfile").mkdtemp

    @pytest.fixture(autouse=True)
    def print_results(self, mocker):
        return mocker.patch.object(run_breaks, "_print_results")

    @pytest.fixture(autouse=True)
    def rmtree(self, mocker):
        return mocker.patch.object(run_breaks, "shutil").rmtree

    @pytest.fixture(autouse=True)
    def run_break(self, mocker):
        return mocker.patch.object(
            run_breaks, "_run_break", side_effect=lambda item, **_: [f"catches_{item['name']}"]
        )

    @pytest.fixture(autouse=True)
    def set_up(self, mkdtemp, stop_processes):
        mkdtemp.return_value = "run_breaks_1"

    @pytest.mark.parametrize(
        ("names", "chosen"),
        [
            pytest.param([], ["first", "second"], id="no_names"),
            pytest.param(["second"], ["second"], id="one_name"),
        ],
    )
    def test_calls_find_problems_with_every_break_and_the_chosen_ones(
        self, arguments, find_problems, names, chosen
    ):
        arguments.names = names
        run_breaks.main()
        breaks, picked, *_ = find_problems.call_args_list[0].args
        assert ([b["name"] for b in breaks], [b["name"] for b in picked]) == (
            ["first", "second"],
            chosen,
        )

    def test_calls_find_problems_with_names_and_folder(self, arguments, find_problems):
        arguments.names = ["second"]
        run_breaks.main()
        assert find_problems.call_args.args[2:] == (["second"], Path("project"))

    def test_exits_with_every_problem(self, arguments, find_problems):
        find_problems.return_value = ["problem 1", "problem 2"]
        with pytest.raises(SystemExit, match="Nothing was run(.|\n)*problem 1\nproblem 2"):
            run_breaks.main()

    @pytest.mark.doc_example
    @pytest.mark.usefixtures("arguments")
    def test_does_not_call_mkdtemp_when_there_are_problems(self, find_problems, mkdtemp):
        find_problems.return_value = ["problem"]
        with contextlib.suppress(SystemExit):
            run_breaks.main()
        mkdtemp.assert_not_called()

    @pytest.mark.usefixtures("arguments")
    def test_calls_make_workers_with_temp_folder_project_and_processes(self, make_workers):
        run_breaks.main()
        make_workers.assert_called_once_with(Path("run_breaks_1"), Path("project"), 2)

    @pytest.mark.parametrize(
        "final", [pytest.param(False, id="normal"), pytest.param(True, id="final")]
    )
    def test_calls_check_setup_with_chosen_breaks_workers_and_final(
        self, arguments, check_setup, make_workers, final
    ):
        arguments.names, arguments.final = ["first"], final
        names = []
        check_setup.side_effect = lambda chosen, *rest: names.extend(
            [[b["name"] for b in chosen], *rest]
        )
        run_breaks.main()
        assert names == [["first"], make_workers.return_value, final]

    @pytest.mark.parametrize(
        "final", [pytest.param(False, id="normal"), pytest.param(True, id="final")]
    )
    def test_calls_run_break_with_workers_limit_and_final(
        self, arguments, check_setup, make_workers, run_break, final
    ):
        arguments.final = final
        run_breaks.main()
        assert run_break.call_args.kwargs == {
            "workers": make_workers.return_value,
            "limit": check_setup.return_value,
            "final": final,
        }

    @pytest.mark.doc_example
    @pytest.mark.parametrize("field", ["caught_before", "caught_after"])
    def test_saves_results_only_in_the_field_of_chosen_breaks(self, arguments, field):
        arguments.names, arguments.field = ["second"], field
        run_breaks.main()
        assert json.loads(arguments.breaks.read_text(encoding="utf-8")) == [
            build_break("first"),
            build_break("second", new="é") | {field: ["catches_second"]},
        ]

    def test_saves_text_without_escaping_it(self, arguments):
        run_breaks.main()
        assert '"new": "é"' in arguments.breaks.read_text(encoding="utf-8")

    @pytest.mark.doc_example
    def test_saves_earlier_results_when_a_later_break_raises_an_error(self, arguments, run_break):
        run_break.side_effect = [["test"], OSError]
        with contextlib.suppress(OSError):
            run_breaks.main()
        assert json.loads(arguments.breaks.read_text(encoding="utf-8"))[0]["caught_after"] == [
            "test"
        ]

    @pytest.mark.parametrize(
        "error", [pytest.param(None, id="success"), pytest.param(OSError, id="error")]
    )
    @pytest.mark.usefixtures("arguments")
    def test_calls_stop_processes_then_rmtree_whether_or_not_it_fails(
        self, check_setup, rmtree, stop_processes, error
    ):
        """A process that is still running can stop its folder from being deleted."""
        calls = Mock()
        calls.attach_mock(stop_processes, "stop")
        calls.attach_mock(rmtree, "rmtree")
        check_setup.side_effect = error
        with contextlib.suppress(OSError):
            run_breaks.main()
        assert calls.mock_calls == [
            call.stop("run_breaks_1"),
            call.rmtree(Path("run_breaks_1"), ignore_errors=True),
        ]

    def test_calls_print_results_with_chosen_breaks_and_field(self, arguments, print_results):
        arguments.names = ["first"]
        run_breaks.main()
        print_results.assert_called_once_with(
            [build_break("first", caught_after=["catches_first"])], "caught_after"
        )


class TestBreakText:
    def test_returns_text_of_file_with_old_replaced_by_new(self, tmp_path):
        (tmp_path / "source.py").write_text("é = 1\n", encoding="utf-8")
        assert run_breaks._break_text(build_break(), tmp_path) == "é = 2\n"


class TestCheckSetup:
    @pytest.fixture(autouse=True)
    def clock(self, mocker):
        clock = mocker.patch.object(run_breaks, "time")
        clock.monotonic.return_value = 0
        return clock

    @pytest.fixture(autouse=True)
    def run_break(self, mocker):
        return mocker.patch.object(run_breaks, "_run_break", return_value=["test"])

    @pytest.fixture(autouse=True)
    def run_tests(self, mocker):
        return mocker.patch.object(run_breaks, "_run_tests", return_value=[])

    @pytest.fixture(autouse=True)
    def source(self, worker):
        (worker / "copy" / "source.py").write_text("é = 1\n", encoding="utf-8")

    @pytest.mark.parametrize(
        ("final", "paths"),
        [
            pytest.param(False, ["tests/unit/test_a.py", "tests/unit/test_b.py"], id="normal"),
            pytest.param(
                True, ["tests/unit", "tests/unit/test_a.py", "tests/unit/test_b.py"], id="final"
            ),
        ],
    )
    def test_calls_run_tests_once_for_each_path(self, run_tests, worker, workers, final, paths):
        breaks = [build_break(test_file=f"tests/unit/test_{letter}.py") for letter in "bab"]
        run_breaks._check_setup(breaks, workers, final)
        assert run_tests.call_args_list == [call(worker, path, None, final) for path in paths]

    @pytest.mark.doc_example
    def test_exits_when_tests_fail_without_a_break(self, run_tests, workers):
        run_tests.return_value = ["test_a", "test_b"]
        with pytest.raises(SystemExit, match="already fails without a break: test_a, test_b"):
            run_breaks._check_setup([build_break()], workers, False)

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("times", "limit"),
        [
            pytest.param([0, 2.9, 5, 6], 30, id="just_under_the_smallest"),
            pytest.param([0, 3, 5, 6], 30, id="exactly_the_smallest"),
            pytest.param([0, 3.5, 5, 6], 35, id="slowest_run_first"),
            pytest.param([0, 1, 5, 8.5], 35, id="slowest_run_last"),
        ],
    )
    def test_returns_ten_times_the_slowest_run_but_at_least_30(self, clock, workers, times, limit):
        clock.monotonic.side_effect = times
        breaks = [build_break(test_file="tests/a.py"), build_break(test_file="tests/b.py")]
        assert run_breaks._check_setup(breaks, workers, False) == limit

    def test_calls_run_break_once_for_each_python_file_that_cannot_load(self, run_break, workers):
        breaks = [build_break(), build_break("second"), build_break(file="settings.json")]
        run_breaks._check_setup(breaks, workers, True)
        run_break.assert_called_once_with(
            {
                "file": "source.py",
                "test_file": "tests/unit/test_source.py",
                "old": "é = 1\n",
                "new": "raise RuntimeError",
            },
            workers,
            30,
            final=False,
        )

    def test_puts_worker_back_before_calling_run_break(self, run_break, workers):
        """The next run takes a worker from the queue, and would wait for ever if it was empty."""
        sizes = []
        run_break.side_effect = lambda *_, **__: sizes.append(workers.qsize()) or ["test"]
        run_breaks._check_setup([build_break()], workers, False)
        assert sizes == [1]

    @pytest.mark.doc_example
    def test_exits_when_tests_pass_with_a_file_that_cannot_load(self, run_break, workers):
        run_break.return_value = []
        with pytest.raises(SystemExit, match="still passes when source.py can't load"):
            run_breaks._check_setup([build_break()], workers, False)


class TestFindProblem:
    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("file", "text", "old", "new", "expected"),
        [
            pytest.param("source.py", "a = 2", "1", "3", "0 times", id="old_text_missing"),
            pytest.param("source.py", "a = 1 + 1", "1", "3", "2 times", id="old_text_repeated"),
            pytest.param("source.py", "a = 1", "1", "(", "isn't valid", id="invalid_python"),
            pytest.param("source.py", "a = 1", "1", "'\0'", "isn't valid", id="null_character"),
            pytest.param("settings.json", '{"a": 1}', "1", "1,", "isn't valid", id="invalid_json"),
            pytest.param("source.py", "a = 1", "1", "1", "doesn't change", id="same_text"),
            pytest.param(
                "source.py", "a = 1", "1", "(1)  # one", "doesn't change", id="same_python"
            ),
            pytest.param("settings.json", '{"a": 1}', "1", " 1 ", "doesn't change", id="same_json"),
            pytest.param(
                "notes.txt", "a = 1", "1", "1", "doesn't change", id="same_text_in_other_file"
            ),
        ],
    )
    def test_returns_what_is_wrong(self, tmp_path, file, text, old, new, expected):
        (tmp_path / file).write_text(text, encoding="utf-8")
        item = build_break(file=file, old=old, new=new)
        assert expected in str(run_breaks._find_problem(item, tmp_path))

    @pytest.mark.parametrize(
        ("file", "text"),
        [
            pytest.param("source.py", "a = 1", id="python"),
            pytest.param("settings.json", '{"é": 1}', id="json"),
            pytest.param("notes.txt", "a (1", id="other"),
        ],
    )
    def test_returns_none_when_break_changes_the_file(self, tmp_path, file, text):
        (tmp_path / file).write_text(text, encoding="utf-8")
        assert run_breaks._find_problem(build_break(file=file), tmp_path) is None


class TestFindProblems:
    @pytest.fixture(autouse=True)
    def find_problem(self, mocker):
        return mocker.patch.object(run_breaks, "_find_problem", return_value=None)

    @pytest.mark.parametrize(
        ("known", "names", "expected"),
        [
            pytest.param(["a", "b"], [], [], id="no_names"),
            pytest.param(["a", "b"], ["b"], [], id="known_name"),
            pytest.param(
                ["a"],
                ["b", "c"],
                ["b: no break has this name", "c: no break has this name"],
                id="unknown_names",
            ),
            pytest.param(
                ["b", "a", "b", "a", "a"],
                [],
                ["a: used more than once", "b: used more than once"],
                id="repeated_names",
                marks=pytest.mark.doc_example,
            ),
        ],
    )
    def test_returns_unknown_and_repeated_names(self, known, names, expected):
        breaks = [build_break(name) for name in known]
        assert run_breaks._find_problems(breaks, [], names, Path("project")) == expected

    def test_calls_find_problem_only_with_chosen_breaks(self, find_problem):
        first, second = build_break("first"), build_break("second")
        run_breaks._find_problems([first, second], [second], [], Path("project"))
        find_problem.assert_called_once_with(second, Path("project"))

    def test_returns_name_and_problem_only_of_breaks_with_one(self, find_problem):
        find_problem.side_effect = [None, "is wrong"]
        breaks = [build_break("first"), build_break("second")]
        result = run_breaks._find_problems(breaks, breaks, [], Path("project"))
        assert result == ["second: is wrong"]


class TestMakeWorkers:
    @pytest.fixture
    def folder(self, tmp_path):
        (tmp_path / "project" / "tests" / "__pycache__").mkdir(parents=True)
        (tmp_path / "project" / "tests" / "test_source.py").touch()
        return tmp_path / "project"

    @pytest.mark.parametrize(
        "processes", [pytest.param(1, id="one"), pytest.param(3, id="several")]
    )
    def test_returns_a_folder_for_each_process(self, tmp_path, folder, processes):
        workers = run_breaks._make_workers(tmp_path / "root", folder, processes)
        found = [workers.get_nowait() for _ in range(workers.qsize())]
        assert found == [tmp_path / "root" / str(number) for number in range(processes)]

    def test_copies_everything_except_python_caches(self, tmp_path, folder):
        run_breaks._make_workers(tmp_path / "root", folder, 1)
        copied = [path.name for path in (tmp_path / "root" / "0" / "copy" / "tests").iterdir()]
        assert copied == ["test_source.py"]


class TestParse:
    @pytest.mark.parametrize(
        ("file", "first", "second", "expected"),
        [
            pytest.param("source.py", "a = 1", "a  =  1  # one", True, id="python_layout"),
            pytest.param("source.py", "a = 1", "a = 2", False, id="python_value"),
            pytest.param("settings.json", '{"a": 1}', '{ "a":1 }', True, id="json_layout"),
            pytest.param("settings.json", '{"a": 1}', '{"a": 2}', False, id="json_value"),
            pytest.param("notes.txt", "a = 1", "a  = 1", False, id="other_layout"),
        ],
    )
    def test_returns_equal_results_only_for_the_same_meaning(self, file, first, second, expected):
        assert (run_breaks._parse(file, first) == run_breaks._parse(file, second)) is expected


class TestParseArguments:
    @pytest.mark.parametrize(
        ("extra", "names", "final"),
        [
            pytest.param([], [], False, id="no_options"),
            pytest.param(["a", "b"], ["a", "b"], False, id="names"),
            pytest.param(["--final"], [], True, id="final"),
        ],
    )
    def test_returns_every_argument(self, mocker, extra, names, final):
        command = ["run_breaks.py", "breaks.json", "project", "caught_before", "2", *extra]
        mocker.patch.object(sys, "argv", command)
        assert vars(run_breaks._parse_arguments()) == {
            "breaks": Path("breaks.json"),
            "folder": Path("project"),
            "field": "caught_before",
            "processes": 2,
            "names": names,
            "final": final,
        }

    def test_exits_when_field_is_unknown(self, mocker, capsys):
        """A misspelt field would save the results where nothing reads them."""
        mocker.patch.object(sys, "argv", ["run_breaks.py", "breaks.json", "project", "caught", "2"])
        with contextlib.suppress(SystemExit):
            run_breaks._parse_arguments()
        assert "invalid choice: 'caught'" in capsys.readouterr().err


class TestPrintResults:
    @pytest.mark.parametrize(
        ("field", "breaks", "expected"),
        [
            pytest.param("caught_before", [], "0 of 0 breaks caught\n", id="no_breaks"),
            pytest.param(
                "caught_before",
                [{"caught_before": []}, {"caught_before": ["test"]}],
                "break0: missed\n1 of 2 breaks caught\n",
                id="before",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                "caught_after",
                [
                    {"caught_before": ["test"], "caught_after": []},
                    {"caught_before": [], "caught_after": []},
                    {"caught_after": []},
                    {"caught_before": ["test"], "caught_after": ["test"]},
                ],
                "break0: LOST, it was caught before\nbreak1: missed\nbreak2: missed\n"
                "1 of 4 breaks caught\n",
                id="after",
                marks=pytest.mark.doc_example,
            ),
        ],
    )
    def test_prints_each_uncaught_break_and_the_total(self, capsys, field, breaks, expected):
        items = [build_break(f"break{number}") | item for number, item in enumerate(breaks)]
        run_breaks._print_results(items, field)
        assert capsys.readouterr().out == expected


class TestRunBreak:
    @pytest.fixture(autouse=True)
    def run_tests(self, mocker):
        return mocker.patch.object(run_breaks, "_run_tests", return_value=["test"])

    @pytest.fixture(autouse=True)
    def source(self, worker):
        source = worker / "copy" / "source.py"
        source.write_bytes("é = 1\r\n".encode())
        return source

    def test_calls_run_tests_with_the_break_in_the_file(self, run_tests, source, workers):
        seen = []
        run_tests.side_effect = lambda *_: seen.append(source.read_bytes()) or ["a"]
        run_breaks._run_break(build_break(), workers, 30, False)
        assert seen == ["é = 2\n".encode()]

    @pytest.mark.parametrize(
        "final", [pytest.param(False, id="normal"), pytest.param(True, id="final")]
    )
    def test_calls_run_tests_with_worker_path_limit_and_final(
        self, run_tests, worker, workers, final
    ):
        run_breaks._run_break(build_break(), workers, 30, final)
        run_tests.assert_called_once_with(worker, "tests/unit/test_source.py", 30, final)

    @pytest.mark.parametrize(
        ("results", "runs", "final", "expected"),
        [
            pytest.param([["a", "b"]], 1, False, ["a", "b"], id="caught"),
            pytest.param([[]], 1, False, [], id="missed"),
            pytest.param(
                [["a"], ["b"]],
                2,
                False,
                ["a"],
                id="caught_every_time",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                [["a"], []], 2, False, [], id="missed_once", marks=pytest.mark.doc_example
            ),
            pytest.param(
                [[], ["c"]], 1, True, ["c"], id="caught_only_by_tree", marks=pytest.mark.doc_example
            ),
            pytest.param([[], []], 1, True, [], id="missed_by_tree"),
        ],
    )
    def test_returns_failed_tests_only_when_every_run_catches_the_break(
        self, run_tests, workers, results, runs, final, expected
    ):
        run_tests.side_effect = results
        assert run_breaks._run_break(build_break(runs=runs), workers, 30, final) == expected

    @pytest.mark.parametrize(
        "error", [pytest.param(None, id="success"), pytest.param(OSError, id="error")]
    )
    def test_restores_file_and_puts_worker_back_whether_or_not_it_fails(
        self, run_tests, source, workers, error
    ):
        run_tests.side_effect = error
        with contextlib.suppress(OSError):
            run_breaks._run_break(build_break(), workers, 30, False)
        assert (source.read_bytes(), workers.qsize()) == ("é = 1\r\n".encode(), 1)


class TestRunTests:
    @pytest.fixture(autouse=True)
    def mkdtemp(self, worker, mocker):
        (worker / "run").mkdir()
        mkdtemp = mocker.patch.object(run_breaks, "tempfile").mkdtemp
        mkdtemp.return_value = str(worker / "run")
        return mkdtemp

    @pytest.fixture(autouse=True)
    def run(self, mocker):
        fake = Mock(TimeoutExpired=subprocess.TimeoutExpired)
        fake.run.return_value.returncode = 0
        return mocker.patch.object(run_breaks, "subprocess", fake).run

    def test_calls_mkdtemp_in_worker_folder(self, mkdtemp, worker):
        run_breaks._run_tests(worker, "tests/unit", 30, False)
        mkdtemp.assert_called_once_with(dir=worker)

    @pytest.mark.parametrize(
        ("stop_at_first", "options"),
        [
            pytest.param(False, [], id="every_test"),
            pytest.param(True, ["-x"], id="first", marks=pytest.mark.doc_example),
        ],
    )
    def test_calls_run_with_pytest_command(self, run, worker, stop_at_first, options):
        run_breaks._run_tests(worker, "tests/unit", 30, stop_at_first)
        command = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--tb=no", "-rfE"]
        command += ["--basetemp", str(worker / "run" / "temp"), *options, "tests/unit"]
        assert run.call_args.args == (command,)

    def test_calls_run_in_copy_with_time_limit(self, run, worker):
        run_breaks._run_tests(worker, "tests/unit", 30, False)
        used = run.call_args.kwargs
        assert (used["cwd"], used["timeout"]) == (worker / "copy", 30)

    def test_calls_run_with_users_environment_without_their_pytest_options(
        self, run, worker, mocker
    ):
        mocker.patch.dict(os.environ, {"PYTEST_ADDOPTS": "-q", "OTHER": "kept"}, clear=True)
        run_breaks._run_tests(worker, "tests/unit", 30, False)
        assert run.call_args.kwargs["env"] == {
            "PYTEST_ADDOPTS": "",
            "OTHER": "kept",
            "PYTHONDONTWRITEBYTECODE": "1",
        }

    @pytest.mark.doc_example
    def test_calls_stop_processes_with_worker_folder_when_time_runs_out(
        self, run, stop_processes, worker
    ):
        """The text ends in a separator, so that worker 1 doesn't also match worker 10."""
        run.side_effect = subprocess.TimeoutExpired("pytest", 30)
        run_breaks._run_tests(worker, "tests/unit", 30, False)
        stop_processes.assert_called_once_with(f"{worker.parent.name}{os.sep}0{os.sep}")

    @pytest.mark.doc_example
    @pytest.mark.usefixtures("stop_processes")
    def test_returns_time_limit_when_time_runs_out(self, run, worker):
        run.side_effect = subprocess.TimeoutExpired("pytest", 30)
        assert run_breaks._run_tests(worker, "tests/unit", 30, False) == ["time limit"]

    @pytest.mark.parametrize(
        ("code", "output", "expected"),
        [
            pytest.param(0, "FAILED tests/a.py::test_a\n", [], id="passed"),
            pytest.param(
                1,
                "FAILED tests/a.py::test_a[x y]\n1 failed\n",
                ["tests/a.py::test_a[x y]"],
                id="failed",
            ),
            pytest.param(
                1,
                "FAILED tests/a.py::test_a - assert [1]\n",
                ["tests/a.py::test_a"],
                id="failed_with_message",
            ),
            pytest.param(
                1,
                "FAILED tests/a.py::test_a[b - c] - no - d\n",
                ["tests/a.py::test_a[b - c]"],
                id="failed_with_dash_in_id",
            ),
            pytest.param(
                1,
                "FAILED tests/a.py::test_a\nERROR tests/a.py::test_b\n",
                ["tests/a.py::test_a", "tests/a.py::test_b"],
                id="failed_and_error",
            ),
            pytest.param(2, "ERROR tests/a.py\n", ["tests/a.py"], id="file_cannot_load"),
            pytest.param(3, "a test printed FAILED\n", ["exit code 3"], id="crash_without_summary"),
        ],
    )
    def test_returns_ids_of_failed_tests_or_exit_code(self, run, worker, code, output, expected):
        def write_output(*_, stdout, **__):
            stdout.write(output)
            return Mock(returncode=code)

        run.side_effect = write_output
        assert run_breaks._run_tests(worker, "tests/unit", 30, False) == expected

    def test_returns_ids_when_output_is_not_valid_utf_8(self, run, worker):
        def write_output(*_, stdout, **__):
            stdout.buffer.write(b"\xff\nFAILED tests/a.py::test_a\n")
            return Mock(returncode=1)

        run.side_effect = write_output
        result = run_breaks._run_tests(worker, "tests/unit", 30, False)
        assert result == ["tests/a.py::test_a"]


class TestStopProcesses:
    @pytest.fixture(autouse=True)
    def run(self, mocker):
        return mocker.patch.object(run_breaks, "subprocess").run

    @pytest.mark.parametrize("platform", ["linux", "darwin"])
    def test_calls_run_with_pkill_outside_windows(self, run, mocker, platform):
        mocker.patch.object(run_breaks, "sys", platform=platform)
        run_breaks._stop_processes("run_breaks_1")
        run.assert_called_once_with(["pkill", "-KILL", "-f", "run_breaks_1"], capture_output=True)

    @pytest.mark.parametrize(
        "part",
        [
            pytest.param("$_.ProcessId -ne $PID", id="not_itself"),
            pytest.param(".Contains('run_breaks_1')", id="only_matching"),
            pytest.param("Stop-Process -Id $_.ProcessId", id="stops"),
        ],
    )
    def test_calls_run_with_powershell_script_on_windows(self, run, mocker, part):
        mocker.patch.object(run_breaks, "sys", platform="win32")
        run_breaks._stop_processes("run_breaks_1")
        assert part in run.call_args.args[0][-1]


class TestTestPaths:
    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("final", "expected"),
        [
            pytest.param(False, ["tests/unit/test_source.py"], id="normal"),
            pytest.param(True, ["tests/unit/test_source.py", "tests/unit"], id="final"),
        ],
    )
    def test_returns_test_file_then_tree_only_for_final_run(self, final, expected):
        assert run_breaks._test_paths(build_break(), final) == expected
