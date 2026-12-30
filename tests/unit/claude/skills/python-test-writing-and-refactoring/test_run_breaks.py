import argparse
import contextlib
import importlib
import json
import os
import queue
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock, call

import pytest

helpers = importlib.import_module(
    "tests.unit.claude.skills.python-test-writing-and-refactoring.helpers"
)
build_break = helpers.build_break

pytestmark = pytest.mark.unit


@pytest.fixture
def run_breaks():
    return importlib.import_module("claude.skills.python-test-writing-and-refactoring.run_breaks")


@pytest.fixture
def stop_processes(run_breaks, mocker):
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
    def arguments(self, run_breaks, mocker, tmp_path):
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
    def check_setup(self, run_breaks, mocker):
        return mocker.patch.object(run_breaks, "_check_setup")

    @pytest.fixture(autouse=True)
    def find_problems(self, run_breaks, mocker):
        return mocker.patch.object(run_breaks, "_find_problems", return_value=[])

    @pytest.fixture(autouse=True)
    def make_workers(self, run_breaks, mocker):
        return mocker.patch.object(run_breaks, "_make_workers")

    @pytest.fixture(autouse=True)
    def mkdtemp(self, run_breaks, mocker):
        return mocker.patch.object(run_breaks, "tempfile").mkdtemp

    @pytest.fixture(autouse=True)
    def print_results(self, run_breaks, mocker):
        return mocker.patch.object(run_breaks, "_print_results")

    @pytest.fixture(autouse=True)
    def rmtree(self, run_breaks, mocker):
        return mocker.patch.object(run_breaks, "shutil").rmtree

    @pytest.fixture(autouse=True)
    def run_break(self, run_breaks, mocker):
        return mocker.patch.object(
            run_breaks, "_run_break", side_effect=lambda item, **_: [f"catches_{item['name']}"]
        )

    @pytest.fixture(autouse=True)
    def set_up(self, mkdtemp, stop_processes):
        mkdtemp.return_value = "run_breaks_1"

    @pytest.mark.parametrize(
        ("names", "chosen"),
        [([], ["first", "second"]), (["second"], ["second"])],
        ids=["no_names", "one_name"],
    )
    def test_calls_find_problems_with_every_break_and_the_chosen_ones(
        self, run_breaks, arguments, find_problems, names, chosen
    ):
        arguments.names = names
        run_breaks.main()
        breaks, picked, *_ = find_problems.call_args_list[0].args
        assert ([b["name"] for b in breaks], [b["name"] for b in picked]) == (
            ["first", "second"],
            chosen,
        )

    def test_calls_find_problems_with_names_and_folder(self, run_breaks, arguments, find_problems):
        arguments.names = ["second"]
        run_breaks.main()
        assert find_problems.call_args.args[2:] == (["second"], Path("project"))

    def test_exits_with_every_problem(self, run_breaks, arguments, find_problems):
        find_problems.return_value = ["problem 1", "problem 2"]
        with pytest.raises(SystemExit, match="Nothing was run(.|\n)*problem 1\nproblem 2"):
            run_breaks.main()

    @pytest.mark.usefixtures("arguments")
    def test_does_not_call_mkdtemp_when_there_are_problems(
        self, run_breaks, find_problems, mkdtemp
    ):
        find_problems.return_value = ["problem"]
        with contextlib.suppress(SystemExit):
            run_breaks.main()
        mkdtemp.assert_not_called()

    @pytest.mark.usefixtures("arguments")
    def test_calls_make_workers_with_temp_folder_project_and_processes(
        self, run_breaks, make_workers
    ):
        run_breaks.main()
        make_workers.assert_called_once_with(Path("run_breaks_1"), Path("project"), 2)

    @pytest.mark.parametrize("final", [False, True], ids=["normal", "final"])
    def test_calls_check_setup_with_chosen_breaks_workers_and_final(
        self, run_breaks, arguments, check_setup, make_workers, final
    ):
        arguments.names, arguments.final = ["first"], final
        names = []
        check_setup.side_effect = lambda chosen, *rest: names.extend(
            [[b["name"] for b in chosen], *rest]
        )
        run_breaks.main()
        assert names == [["first"], make_workers.return_value, final]

    @pytest.mark.parametrize("final", [False, True], ids=["normal", "final"])
    def test_calls_run_break_with_workers_limit_and_final(
        self, run_breaks, arguments, check_setup, make_workers, run_break, final
    ):
        arguments.final = final
        run_breaks.main()
        assert run_break.call_args.kwargs == {
            "workers": make_workers.return_value,
            "limit": check_setup.return_value,
            "final": final,
        }

    @pytest.mark.parametrize("field", ["caught_before", "caught_after"])
    def test_saves_results_only_in_the_field_of_chosen_breaks(self, run_breaks, arguments, field):
        arguments.names, arguments.field = ["second"], field
        run_breaks.main()
        assert json.loads(arguments.breaks.read_text(encoding="utf-8")) == [
            build_break("first"),
            build_break("second", new="é") | {field: ["catches_second"]},
        ]

    def test_saves_text_without_escaping_it(self, run_breaks, arguments):
        run_breaks.main()
        assert '"new": "é"' in arguments.breaks.read_text(encoding="utf-8")

    def test_saves_earlier_results_when_a_later_break_raises_an_error(
        self, run_breaks, arguments, run_break
    ):
        run_break.side_effect = [["test"], OSError]
        with contextlib.suppress(OSError):
            run_breaks.main()
        assert json.loads(arguments.breaks.read_text(encoding="utf-8"))[0]["caught_after"] == [
            "test"
        ]

    @pytest.mark.parametrize("error", [None, OSError], ids=["success", "error"])
    @pytest.mark.usefixtures("arguments")
    def test_calls_stop_processes_then_rmtree_whether_or_not_it_fails(
        self, run_breaks, check_setup, rmtree, stop_processes, error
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

    def test_calls_print_results_with_chosen_breaks_and_field(
        self, run_breaks, arguments, print_results
    ):
        arguments.names = ["first"]
        run_breaks.main()
        print_results.assert_called_once_with(
            [build_break("first", caught_after=["catches_first"])], "caught_after"
        )


class TestBreakText:
    def test_returns_text_of_file_with_old_replaced_by_new(self, run_breaks, tmp_path):
        (tmp_path / "source.py").write_text("é = 1\n", encoding="utf-8")
        assert run_breaks._break_text(build_break(), tmp_path) == "é = 2\n"


class TestCheckSetup:
    @pytest.fixture(autouse=True)
    def clock(self, run_breaks, mocker):
        clock = mocker.patch.object(run_breaks, "time")
        clock.monotonic.return_value = 0
        return clock

    @pytest.fixture(autouse=True)
    def run_break(self, run_breaks, mocker):
        return mocker.patch.object(run_breaks, "_run_break", return_value=["test"])

    @pytest.fixture(autouse=True)
    def run_tests(self, run_breaks, mocker):
        return mocker.patch.object(run_breaks, "_run_tests", return_value=[])

    @pytest.fixture(autouse=True)
    def source(self, worker):
        (worker / "copy" / "source.py").write_text("é = 1\n", encoding="utf-8")

    @pytest.mark.parametrize(
        ("final", "paths"),
        [
            (False, ["tests/unit/test_a.py", "tests/unit/test_b.py"]),
            (True, ["tests/unit", "tests/unit/test_a.py", "tests/unit/test_b.py"]),
        ],
        ids=["normal", "final"],
    )
    def test_calls_run_tests_once_for_each_path(
        self, run_breaks, run_tests, worker, workers, final, paths
    ):
        breaks = [build_break(test_file=f"tests/unit/test_{letter}.py") for letter in "bab"]
        run_breaks._check_setup(breaks, workers, final)
        assert run_tests.call_args_list == [call(worker, path, 600, final) for path in paths]

    def test_exits_when_tests_fail_without_a_break(self, run_breaks, run_tests, workers):
        run_tests.return_value = ["test_a", "test_b"]
        with pytest.raises(SystemExit, match="already fails without a break: test_a, test_b"):
            run_breaks._check_setup([build_break()], workers, False)

    @pytest.mark.parametrize(
        ("times", "limit"),
        [([0, 2.9, 5, 6], 30), ([0, 3, 5, 6], 30), ([0, 3.5, 5, 6], 35), ([0, 1, 5, 8.5], 35)],
        ids=[
            "just_under_the_smallest",
            "exactly_the_smallest",
            "slowest_run_first",
            "slowest_run_last",
        ],
    )
    def test_returns_ten_times_the_slowest_run_but_at_least_30(
        self, run_breaks, clock, workers, times, limit
    ):
        clock.monotonic.side_effect = times
        breaks = [build_break(test_file="tests/a.py"), build_break(test_file="tests/b.py")]
        assert run_breaks._check_setup(breaks, workers, False) == limit

    def test_calls_run_break_once_for_each_python_file_that_cannot_load(
        self, run_breaks, run_break, workers
    ):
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

    def test_puts_worker_back_before_calling_run_break(self, run_breaks, run_break, workers):
        """The next run takes a worker from the queue, and would wait for ever if it was empty."""
        sizes = []
        run_break.side_effect = lambda *_, **__: sizes.append(workers.qsize()) or ["test"]
        run_breaks._check_setup([build_break()], workers, False)
        assert sizes == [1]

    def test_exits_when_tests_pass_with_a_file_that_cannot_load(
        self, run_breaks, run_break, workers
    ):
        run_break.return_value = []
        with pytest.raises(SystemExit, match="still passes when source.py can't load"):
            run_breaks._check_setup([build_break()], workers, False)


class TestFindProblem:
    @pytest.mark.parametrize(
        ("file", "text", "old", "new", "expected"),
        [
            ("source.py", "a = 2", "1", "3", "0 times"),
            ("source.py", "a = 1 + 1", "1", "3", "2 times"),
            ("source.py", "a = 1", "1", "(", "isn't valid"),
            ("source.py", "a = 1", "1", "'\0'", "isn't valid"),
            ("settings.json", '{"a": 1}', "1", "1,", "isn't valid"),
            ("source.py", "a = 1", "1", "1", "doesn't change"),
            ("source.py", "a = 1", "1", "(1)  # one", "doesn't change"),
            ("settings.json", '{"a": 1}', "1", " 1 ", "doesn't change"),
            ("notes.txt", "a = 1", "1", "1", "doesn't change"),
        ],
        ids=[
            "old_text_missing",
            "old_text_repeated",
            "invalid_python",
            "null_character",
            "invalid_json",
            "same_text",
            "same_python",
            "same_json",
            "same_text_in_other_file",
        ],
    )
    def test_returns_what_is_wrong(self, run_breaks, tmp_path, file, text, old, new, expected):
        (tmp_path / file).write_text(text, encoding="utf-8")
        item = build_break(file=file, old=old, new=new)
        assert expected in str(run_breaks._find_problem(item, tmp_path))

    @pytest.mark.parametrize(
        ("file", "text"),
        [("source.py", "a = 1"), ("settings.json", '{"é": 1}'), ("notes.txt", "a (1")],
        ids=["python", "json", "other"],
    )
    def test_returns_none_when_break_changes_the_file(self, run_breaks, tmp_path, file, text):
        (tmp_path / file).write_text(text, encoding="utf-8")
        assert run_breaks._find_problem(build_break(file=file), tmp_path) is None


class TestFindProblems:
    @pytest.fixture(autouse=True)
    def find_problem(self, run_breaks, mocker):
        return mocker.patch.object(run_breaks, "_find_problem", return_value=None)

    @pytest.mark.parametrize(
        ("known", "names", "expected"),
        [
            (["a", "b"], [], []),
            (["a", "b"], ["b"], []),
            (["a"], ["b", "c"], ["b: no break has this name", "c: no break has this name"]),
            (["b", "a", "b", "a", "a"], [], ["a: used more than once", "b: used more than once"]),
        ],
        ids=["no_names", "known_name", "unknown_names", "repeated_names"],
    )
    def test_returns_unknown_and_repeated_names(self, run_breaks, known, names, expected):
        breaks = [build_break(name) for name in known]
        assert run_breaks._find_problems(breaks, [], names, Path("project")) == expected

    def test_calls_find_problem_only_with_chosen_breaks(self, run_breaks, find_problem):
        first, second = build_break("first"), build_break("second")
        run_breaks._find_problems([first, second], [second], [], Path("project"))
        find_problem.assert_called_once_with(second, Path("project"))

    def test_returns_name_and_problem_only_of_breaks_with_one(self, run_breaks, find_problem):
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

    @pytest.mark.parametrize("processes", [1, 3], ids=["one", "several"])
    def test_returns_a_folder_for_each_process(self, run_breaks, tmp_path, folder, processes):
        workers = run_breaks._make_workers(tmp_path / "root", folder, processes)
        found = [workers.get_nowait() for _ in range(workers.qsize())]
        assert found == [tmp_path / "root" / str(number) for number in range(processes)]

    def test_copies_everything_except_python_caches(self, run_breaks, tmp_path, folder):
        run_breaks._make_workers(tmp_path / "root", folder, 1)
        copied = [path.name for path in (tmp_path / "root" / "0" / "copy" / "tests").iterdir()]
        assert copied == ["test_source.py"]


class TestParse:
    @pytest.mark.parametrize(
        ("file", "first", "second", "expected"),
        [
            ("source.py", "a = 1", "a  =  1  # one", True),
            ("source.py", "a = 1", "a = 2", False),
            ("settings.json", '{"a": 1}', '{ "a":1 }', True),
            ("settings.json", '{"a": 1}', '{"a": 2}', False),
            ("notes.txt", "a = 1", "a  = 1", False),
        ],
        ids=["python_layout", "python_value", "json_layout", "json_value", "other_layout"],
    )
    def test_returns_equal_results_only_for_the_same_meaning(
        self, run_breaks, file, first, second, expected
    ):
        assert (run_breaks._parse(file, first) == run_breaks._parse(file, second)) is expected


class TestParseArguments:
    @pytest.mark.parametrize(
        ("extra", "names", "final"),
        [([], [], False), (["a", "b"], ["a", "b"], False), (["--final"], [], True)],
        ids=["no_options", "names", "final"],
    )
    def test_returns_every_argument(self, run_breaks, mocker, extra, names, final):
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

    def test_exits_when_field_is_unknown(self, run_breaks, mocker, capsys):
        """A misspelt field would save the results where nothing reads them."""
        mocker.patch.object(sys, "argv", ["run_breaks.py", "breaks.json", "project", "caught", "2"])
        with contextlib.suppress(SystemExit):
            run_breaks._parse_arguments()
        assert "invalid choice: 'caught'" in capsys.readouterr().err


class TestPrintResults:
    @pytest.mark.parametrize(
        ("field", "breaks", "expected"),
        [
            ("caught_before", [], "0 of 0 breaks caught\n"),
            (
                "caught_before",
                [{"caught_before": []}, {"caught_before": ["test"]}],
                "break0: missed\n1 of 2 breaks caught\n",
            ),
            (
                "caught_after",
                [
                    {"caught_before": ["test"], "caught_after": []},
                    {"caught_before": [], "caught_after": []},
                    {"caught_after": []},
                    {"caught_before": ["test"], "caught_after": ["test"]},
                ],
                "break0: LOST, it was caught before\nbreak1: missed\nbreak2: missed\n"
                "1 of 4 breaks caught\n",
            ),
        ],
        ids=["no_breaks", "before", "after"],
    )
    def test_prints_each_uncaught_break_and_the_total(
        self, run_breaks, capsys, field, breaks, expected
    ):
        items = [build_break(f"break{number}") | item for number, item in enumerate(breaks)]
        run_breaks._print_results(items, field)
        assert capsys.readouterr().out == expected


class TestRunBreak:
    @pytest.fixture(autouse=True)
    def run_tests(self, run_breaks, mocker):
        return mocker.patch.object(run_breaks, "_run_tests", return_value=["test"])

    @pytest.fixture(autouse=True)
    def source(self, worker):
        source = worker / "copy" / "source.py"
        source.write_bytes("é = 1\r\n".encode())
        return source

    def test_calls_run_tests_with_the_break_in_the_file(
        self, run_breaks, run_tests, source, workers
    ):
        seen = []
        run_tests.side_effect = lambda *_: seen.append(source.read_bytes()) or ["a"]
        run_breaks._run_break(build_break(), workers, 30, False)
        assert seen == ["é = 2\n".encode()]

    @pytest.mark.parametrize("final", [False, True], ids=["normal", "final"])
    def test_calls_run_tests_with_worker_path_limit_and_final(
        self, run_breaks, run_tests, worker, workers, final
    ):
        run_breaks._run_break(build_break(), workers, 30, final)
        run_tests.assert_called_once_with(worker, "tests/unit/test_source.py", 30, final)

    @pytest.mark.parametrize(
        ("results", "runs", "final", "expected"),
        [
            ([["a", "b"]], 1, False, ["a", "b"]),
            ([[]], 1, False, []),
            ([["a"], ["b"]], 2, False, ["a"]),
            ([["a"], []], 2, False, []),
            ([[], ["c"]], 1, True, ["c"]),
            ([[], []], 1, True, []),
        ],
        ids=[
            "caught",
            "missed",
            "caught_every_time",
            "missed_once",
            "caught_only_by_tree",
            "missed_by_tree",
        ],
    )
    def test_returns_failed_tests_only_when_every_run_catches_the_break(
        self, run_breaks, run_tests, workers, results, runs, final, expected
    ):
        run_tests.side_effect = results
        assert run_breaks._run_break(build_break(runs=runs), workers, 30, final) == expected

    @pytest.mark.parametrize("error", [None, OSError], ids=["success", "error"])
    def test_restores_file_and_puts_worker_back_whether_or_not_it_fails(
        self, run_breaks, run_tests, source, workers, error
    ):
        run_tests.side_effect = error
        with contextlib.suppress(OSError):
            run_breaks._run_break(build_break(), workers, 30, False)
        assert (source.read_bytes(), workers.qsize()) == ("é = 1\r\n".encode(), 1)


class TestRunTests:
    @pytest.fixture(autouse=True)
    def run(self, run_breaks, mocker):
        fake = Mock(TimeoutExpired=subprocess.TimeoutExpired)
        fake.run.return_value.returncode = 0
        return mocker.patch.object(run_breaks, "subprocess", fake).run

    @pytest.mark.parametrize(
        ("stop_at_first", "options"), [(False, []), (True, ["-x"])], ids=["every_test", "first"]
    )
    def test_calls_run_with_pytest_command(self, run_breaks, run, worker, stop_at_first, options):
        run_breaks._run_tests(worker, "tests/unit", 30, stop_at_first)
        command = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--tb=no", "-rfE"]
        command += ["--basetemp", str(worker / "temp"), *options, "tests/unit"]
        assert run.call_args.args == (command,)

    def test_calls_run_in_copy_with_time_limit(self, run_breaks, run, worker):
        run_breaks._run_tests(worker, "tests/unit", 30, False)
        used = run.call_args.kwargs
        assert (used["cwd"], used["timeout"]) == (worker / "copy", 30)

    def test_calls_run_with_users_environment_without_their_pytest_options(
        self, run_breaks, run, worker, mocker
    ):
        mocker.patch.dict(os.environ, {"PYTEST_ADDOPTS": "-q", "OTHER": "kept"}, clear=True)
        run_breaks._run_tests(worker, "tests/unit", 30, False)
        assert run.call_args.kwargs["env"] == {
            "PYTEST_ADDOPTS": "",
            "OTHER": "kept",
            "PYTHONDONTWRITEBYTECODE": "1",
        }

    def test_calls_stop_processes_with_worker_folder_when_time_runs_out(
        self, run_breaks, run, stop_processes, worker
    ):
        """The text ends in a separator, so that worker 1 doesn't also match worker 10."""
        run.side_effect = subprocess.TimeoutExpired("pytest", 30)
        run_breaks._run_tests(worker, "tests/unit", 30, False)
        stop_processes.assert_called_once_with(f"{worker.parent.name}{os.sep}0{os.sep}")

    @pytest.mark.usefixtures("stop_processes")
    def test_returns_time_limit_when_time_runs_out(self, run_breaks, run, worker):
        run.side_effect = subprocess.TimeoutExpired("pytest", 30)
        assert run_breaks._run_tests(worker, "tests/unit", 30, False) == ["time limit"]

    @pytest.mark.parametrize(
        ("code", "output", "expected"),
        [
            (0, "FAILED tests/a.py::test_a\n", []),
            (1, "FAILED tests/a.py::test_a[x y]\n1 failed\n", ["tests/a.py::test_a[x y]"]),
            (1, "FAILED tests/a.py::test_a - assert 1\n", ["tests/a.py::test_a"]),
            (
                1,
                "FAILED tests/a.py::test_a\nERROR tests/a.py::test_b\n",
                ["tests/a.py::test_a", "tests/a.py::test_b"],
            ),
            (2, "ERROR tests/a.py\n", ["tests/a.py"]),
            (3, "a test printed FAILED\n", ["exit code 3"]),
        ],
        ids=[
            "passed",
            "failed",
            "failed_with_message",
            "failed_and_error",
            "file_cannot_load",
            "crash_without_summary",
        ],
    )
    def test_returns_ids_of_failed_tests_or_exit_code(
        self, run_breaks, run, worker, code, output, expected
    ):
        def write_output(*_, stdout, **__):
            stdout.write(output)
            return Mock(returncode=code)

        run.side_effect = write_output
        assert run_breaks._run_tests(worker, "tests/unit", 30, False) == expected

    def test_returns_ids_when_output_is_not_valid_utf_8(self, run_breaks, run, worker):
        def write_output(*_, stdout, **__):
            stdout.buffer.write(b"\xff\nFAILED tests/a.py::test_a\n")
            return Mock(returncode=1)

        run.side_effect = write_output
        result = run_breaks._run_tests(worker, "tests/unit", 30, False)
        assert result == ["tests/a.py::test_a"]


class TestStopProcesses:
    @pytest.fixture(autouse=True)
    def run(self, run_breaks, mocker):
        return mocker.patch.object(run_breaks, "subprocess").run

    @pytest.mark.parametrize("platform", ["linux", "darwin"])
    def test_calls_run_with_pkill_outside_windows(self, run_breaks, run, mocker, platform):
        mocker.patch.object(run_breaks, "sys", platform=platform)
        run_breaks._stop_processes("run_breaks_1")
        run.assert_called_once_with(["pkill", "-KILL", "-f", "run_breaks_1"], capture_output=True)

    @pytest.mark.parametrize(
        "part",
        ["$_.ProcessId -ne $PID", ".Contains('run_breaks_1')", "Stop-Process -Id $_.ProcessId"],
        ids=["not_itself", "only_matching", "stops"],
    )
    def test_calls_run_with_powershell_script_on_windows(self, run_breaks, run, mocker, part):
        mocker.patch.object(run_breaks, "sys", platform="win32")
        run_breaks._stop_processes("run_breaks_1")
        assert part in run.call_args.args[0][-1]


class TestTestPaths:
    @pytest.mark.parametrize(
        ("final", "expected"),
        [
            (False, ["tests/unit/test_source.py"]),
            (True, ["tests/unit/test_source.py", "tests/unit"]),
        ],
        ids=["normal", "final"],
    )
    def test_returns_test_file_then_tree_only_for_final_run(self, run_breaks, final, expected):
        assert run_breaks._test_paths(build_break(), final) == expected
