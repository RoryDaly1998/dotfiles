import argparse
import contextlib
import json
import os
import queue
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import ANY, Mock, call

import pytest

from claude.scripts import run_breaks
from claude.scripts.run_breaks import Target
from tests.helpers import build_break
from tests.unit.claude.scripts.helpers import (
    BATS_FILE,
    NODE_FILE,
    PESTER_FILE,
    PYTEST_FILE,
    PYTEST_TREE,
    SUMMARY_HEADER,
)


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
        breaks = [build_break("first"), build_break("second")]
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
        mkdtemp.return_value = "temp/run_breaks_1"

    @pytest.mark.parametrize("method", ["read_text", "write_text"])
    def test_calls_read_text_and_write_text_with_encoding(self, arguments, method):
        """Python older than 3.15 can use another encoding by default, such as cp1252 on Windows."""
        arguments.breaks = Mock(wraps=arguments.breaks)
        run_breaks.main()
        assert getattr(arguments.breaks, method).call_args.kwargs["encoding"] == "utf-8"

    @pytest.mark.parametrize(
        ("names", "chosen"),
        [
            pytest.param([], ["first", "second"], id="no_names", marks=pytest.mark.doc_example),
            pytest.param(["second"], ["second"], id="one_name", marks=pytest.mark.doc_example),
            pytest.param(
                ["first", "second"],
                ["first", "second"],
                id="several_names",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(["second", "second"], ["second"], id="repeated_name"),
            pytest.param(["sec", "first_2", "FIRST"], [], id="similar_names"),
        ],
    )
    def test_calls_find_problems_with_every_break_and_the_chosen_ones(
        self, arguments, find_problems, names, chosen
    ):
        arguments.names = names
        run_breaks.main()
        breaks, picked, *_ = find_problems.call_args.args
        assert ([b["name"] for b in breaks], [b["name"] for b in picked]) == (
            ["first", "second"],
            chosen,
        )

    def test_calls_find_problems_with_names_and_folder(self, arguments, find_problems):
        arguments.names = ["second"]
        run_breaks.main()
        assert find_problems.call_args.args[2:] == (["second"], Path("project"))

    @pytest.mark.usefixtures("arguments")
    def test_exits_with_every_problem(self, find_problems):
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
    def test_calls_mkdtemp_with_prefix(self, mkdtemp):
        run_breaks.main()
        mkdtemp.assert_called_once_with(prefix="run_breaks_")

    @pytest.mark.doc_example
    @pytest.mark.usefixtures("arguments")
    def test_calls_make_workers_with_temp_folder_project_and_processes(self, make_workers):
        run_breaks.main()
        make_workers.assert_called_once_with(Path("temp/run_breaks_1"), Path("project"), 2)

    @pytest.mark.parametrize(
        ("name", "error"),
        [
            pytest.param("_make_workers", OSError, id="make_workers"),
            pytest.param(
                "_check_setup", SystemExit, id="check_setup", marks=pytest.mark.doc_example
            ),
            pytest.param("_run_break", OSError, id="run_break"),
        ],
    )
    @pytest.mark.usefixtures("arguments")
    def test_propagates_errors_from_the_functions_it_calls(self, mocker, name, error):
        mocker.patch.object(run_breaks, name, side_effect=error("went wrong"))
        with pytest.raises(error, match="went wrong"):
            run_breaks.main()

    @pytest.mark.parametrize(
        "final", [pytest.param(False, id="normal"), pytest.param(True, id="final")]
    )
    def test_calls_check_setup_with_chosen_breaks_workers_and_final(
        self, arguments, check_setup, make_workers, final
    ):
        arguments.names, arguments.final = ["first"], final
        run_breaks.main()
        chosen, *rest = check_setup.call_args.args
        assert ([b["name"] for b in chosen], rest) == (
            ["first"],
            [make_workers.return_value, final],
        )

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

    @pytest.mark.usefixtures("arguments")
    def test_calls_thread_pool_executor_with_processes(self, mocker):
        pool = mocker.patch.object(run_breaks, "ThreadPoolExecutor", wraps=ThreadPoolExecutor)
        run_breaks.main()
        pool.assert_called_once_with(2)

    def test_saves_each_result_in_its_break_when_a_later_one_finishes_first(
        self, arguments, run_break
    ):
        """Breaks run at the same time, so they can finish in any order."""
        finished = threading.Event()
        results = {"first": lambda: finished.wait(10), "second": finished.set}
        run_break.side_effect = lambda item, **_: [results[item["name"]]()]
        run_breaks.main()
        saved = json.loads(arguments.breaks.read_text(encoding="utf-8"))
        assert [b["caught_after"] for b in saved] == [[True], [None]]

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("field", "earlier"),
        [
            pytest.param("caught_before", {}, id="caught_before"),
            pytest.param(
                "caught_after",
                {"caught_before": ["old"], "caught_after": ["old"]},
                id="caught_after_again",
            ),
        ],
    )
    def test_saves_results_only_in_the_field_of_chosen_breaks(self, arguments, field, earlier):
        breaks = [build_break("first", **earlier), build_break("second", **earlier)]
        arguments.breaks.write_text(json.dumps(breaks), encoding="utf-8")
        arguments.names, arguments.field = ["second"], field
        run_breaks.main()
        assert json.loads(arguments.breaks.read_text(encoding="utf-8")) == [
            breaks[0],
            breaks[1] | {field: ["catches_second"]},
        ]

    def test_saves_indented_json_without_escaping_text(self, arguments):
        arguments.breaks.write_text('[{"name": "é"}]', encoding="utf-8")
        run_breaks.main()
        saved = (
            '[\n  {\n    "name": "é",\n    "caught_after": [\n      "catches_é"\n    ]\n  }\n]\n'
        )
        assert arguments.breaks.read_bytes() == saved.encode()

    @pytest.mark.doc_example
    def test_calls_write_text_after_each_break(self, arguments):
        arguments.breaks = Mock(wraps=arguments.breaks)
        run_breaks.main()
        texts = [used.args[0] for used in arguments.breaks.write_text.call_args_list]
        assert [["caught_after" in b for b in json.loads(text)] for text in texts] == [
            [True, False],
            [True, True],
        ]

    @pytest.mark.doc_example
    def test_saves_earlier_results_when_a_later_break_raises_an_error(self, arguments, run_break):
        arguments.processes = 1
        run_break.side_effect = [["test_a", "test_b"], OSError]
        with contextlib.suppress(OSError):
            run_breaks.main()
        saved = json.loads(arguments.breaks.read_text(encoding="utf-8"))
        assert saved[0]["caught_after"] == ["test_a", "test_b"]

    @pytest.mark.parametrize(
        ("name", "error"),
        [
            pytest.param("_check_setup", None, id="success"),
            pytest.param("_make_workers", OSError, id="make_workers_error"),
            pytest.param("_check_setup", SystemExit, id="check_setup_exit"),
            pytest.param("_run_break", OSError, id="run_break_error"),
        ],
    )
    @pytest.mark.usefixtures("arguments")
    def test_calls_stop_processes_then_rmtree_whether_or_not_it_fails(
        self, mocker, rmtree, stop_processes, name, error
    ):
        """A process that is still running can stop its folder from being deleted."""
        calls = Mock()
        calls.attach_mock(stop_processes, "stop")
        calls.attach_mock(rmtree, "rmtree")
        mocker.patch.object(run_breaks, name, side_effect=error)
        with contextlib.suppress(OSError, SystemExit):
            run_breaks.main()
        assert calls.mock_calls == [
            call.stop("run_breaks_1"),
            call.rmtree(Path("temp/run_breaks_1"), ignore_errors=True),
        ]

    @pytest.mark.usefixtures("arguments")
    def test_does_not_call_rmtree_while_a_break_is_running(self, rmtree, run_break):
        """An error in one break doesn't stop the others that are running."""
        started, deleted, too_early = threading.Event(), threading.Event(), []

        def fail_first(item, **_):
            if item["name"] == "first":
                started.wait(10)
                raise OSError
            started.set()
            too_early.append(deleted.wait(0.5))

        run_break.side_effect = fail_first
        rmtree.side_effect = lambda *_, **__: deleted.set()
        with contextlib.suppress(OSError):
            run_breaks.main()
        assert too_early == [False]

    def test_calls_print_results_with_chosen_breaks_and_field(self, arguments, print_results):
        arguments.names = ["first"]
        run_breaks.main()
        print_results.assert_called_once_with(
            [build_break("first", caught_after=["catches_first"])], "caught_after"
        )

    def test_calls_print_results_with_empty_list_when_there_are_no_breaks(
        self, arguments, print_results
    ):
        arguments.breaks.write_text("[]", encoding="utf-8")
        run_breaks.main()
        print_results.assert_called_once_with([], "caught_after")

    @pytest.mark.usefixtures("arguments")
    def test_does_not_call_print_results_when_a_break_raises_an_error(
        self, print_results, run_break
    ):
        """A break without a result can't be printed, and that error would hide the real one."""
        run_break.side_effect = OSError
        with contextlib.suppress(OSError):
            run_breaks.main()
        print_results.assert_not_called()


class TestBreakText:
    def test_calls_read_text_with_utf_8(self, mocker):
        """Before Python 3.15, a file is read in the system's encoding unless one is given."""
        read_text = mocker.patch.object(run_breaks.Path, "read_text")
        run_breaks._break_text(build_break(), Path("project"))
        read_text.assert_called_once_with(encoding="utf-8")

    @pytest.mark.doc_example
    def test_changes_neither_the_file_nor_the_break(self, tmp_path):
        (tmp_path / "source.py").write_bytes(b"a = 1\r\n")
        item = build_break()
        run_breaks._break_text(item, tmp_path)
        assert ((tmp_path / "source.py").read_bytes(), item) == (b"a = 1\r\n", build_break())

    @pytest.mark.parametrize(
        ("file", "text", "old", "new", "expected"),
        [
            pytest.param(
                "source.py",
                "é = 1\n",
                "1",
                "2",
                "é = 2\n",
                id="value",
                marks=pytest.mark.doc_example,
            ),
            pytest.param("source.py", "", "", "a = 1", "a = 1", id="empty_file"),
            pytest.param("src/source.py", "a = 1", "1", "2", "a = 2", id="file_in_folder"),
            pytest.param("notes.txt", "\ufeffa 1", "1", "2", "\ufeffa 2", id="byte_order_mark"),
            pytest.param(
                "source.py",
                "a = 1\r\nb = 2\r\nc = 3\r\n",
                "a = 1\nb = 2\n",
                "b = 2\na = 1\n",
                "b = 2\na = 1\nc = 3\n",
                id="several_lines_with_windows_line_endings",
            ),
            pytest.param("source.py", "a = 1\n", "1", "1", "a = 1\n", id="new_same_as_old"),
            pytest.param(
                "source.py", "a = 1\n", "1", "1 + 1", "a = 1 + 1\n", id="new_contains_old"
            ),
            pytest.param(
                "source.py",
                "if a:\n    b()\n    c()\n",
                "    b()\n",
                "",
                "if a:\n    c()\n",
                id="indented_line_removed",
            ),
            pytest.param(
                "source.py",
                "Aa = 1\n",
                "a",
                "b",
                "Ab = 1\n",
                id="letter_beside_its_capital",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                "source.py",
                'a = "(.)"\n',
                "(.)",
                r"\1",
                'a = "\\1"\n',
                id="regular_expression_characters",
                marks=pytest.mark.doc_example,
            ),
        ],
    )
    def test_returns_text_of_file_with_old_replaced_by_new(
        self, tmp_path, file, text, old, new, expected
    ):
        (tmp_path / "src").mkdir()
        (tmp_path / file).write_bytes(text.encode())
        item = build_break(file=file, old=old, new=new)
        assert run_breaks._break_text(item, tmp_path) == expected


class TestCheckSetup:
    @pytest.fixture(autouse=True)
    def clock(self, mocker):
        clock = mocker.patch.object(run_breaks, "time")
        clock.monotonic.return_value = 0
        return clock

    @pytest.fixture(autouse=True)
    def targets(self, mocker):
        targets = [Target("pytest", "tests/a.py"), Target("pytest", "tests/b.py")]
        return mocker.patch.object(run_breaks, "_targets", return_value=targets)

    @pytest.fixture(autouse=True)
    def run_break(self, mocker):
        return mocker.patch.object(run_breaks, "_run_break", return_value=["test"])

    @pytest.fixture(autouse=True)
    def run_tests(self, mocker):
        return mocker.patch.object(run_breaks, "_run_tests", return_value=[])

    @pytest.fixture(autouse=True)
    def source(self, worker):
        (worker / "copy" / "source.py").write_bytes("é = 1\r\n".encode())

    @pytest.mark.parametrize(
        "final", [pytest.param(False, id="normal"), pytest.param(True, id="final")]
    )
    def test_calls_targets_with_each_break_and_final_then_only_its_own_tests(
        self, targets, workers, final
    ):
        breaks = [build_break("first"), build_break("second")]
        run_breaks._check_setup(breaks, workers, final)
        assert targets.call_args_list == [
            call(item, value) for value in (final, False) for item in breaks
        ]

    def test_calls_run_tests_between_two_calls_to_monotonic(self, clock, run_tests, workers):
        calls = Mock()
        calls.attach_mock(clock.monotonic, "monotonic")
        calls.attach_mock(run_tests, "run_tests")
        run_breaks._check_setup([build_break()], workers, False)
        expected = ["monotonic", "run_tests", "monotonic"] * 2
        assert [name for name, *_ in calls.mock_calls] == expected

    @pytest.mark.parametrize(
        "final", [pytest.param(False, id="normal"), pytest.param(True, id="final")]
    )
    def test_calls_run_tests_once_for_each_target_in_order(
        self, targets, run_tests, worker, workers, final
    ):
        """With only a few targets, a set could give them in the right order by luck."""
        a, b, c, d, e, f, g, h = [Target("pytest", path) for path in "abcdefgh"]
        targets.side_effect = [[h, g, f, e], [e, d, c, b, a], [h], [e]]
        run_breaks._check_setup([build_break(), build_break("second")], workers, final)
        expected = [call(worker, target, None, final) for target in (a, b, c, d, e, f, g, h)]
        assert run_tests.call_args_list == expected

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("results", "message"),
        [
            pytest.param(
                [["test_a", "test_b"], []],
                "tests/a.py already fails without a break: test_a, test_b",
                id="first_target",
            ),
            pytest.param(
                [[], ["test_c"]],
                "tests/b.py already fails without a break: test_c",
                id="last_target",
            ),
        ],
    )
    def test_exits_when_tests_fail_without_a_break(self, run_tests, workers, results, message):
        run_tests.side_effect = results
        with pytest.raises(SystemExit, match=message):
            run_breaks._check_setup([build_break()], workers, False)

    @pytest.mark.parametrize(
        ("times", "limit"),
        [
            pytest.param([], 30, id="no_breaks"),
            pytest.param(
                [0, 2.9, 5, 6], 30, id="just_under_the_smallest", marks=pytest.mark.doc_example
            ),
            pytest.param(
                [0, 3, 5, 6], 30, id="exactly_the_smallest", marks=pytest.mark.doc_example
            ),
            pytest.param([0, 3.5, 5, 6], 35, id="slowest_run_first", marks=pytest.mark.doc_example),
            pytest.param([0, 1, 5, 8.5], 35, id="slowest_run_last", marks=pytest.mark.doc_example),
        ],
    )
    def test_returns_ten_times_the_slowest_run_but_at_least_30(self, clock, workers, times, limit):
        clock.monotonic.side_effect = times
        breaks = [build_break() for _ in times]
        assert run_breaks._check_setup(breaks, workers, False) == limit

    def test_puts_worker_back_once_before_calling_run_break(self, run_break, worker, workers):
        """The next run takes a worker from the queue, and would wait for ever if it was empty."""
        found = []

        def empty_queue(*_, **__):
            found.extend(workers.get_nowait() for _ in range(workers.qsize()))
            return ["test"]

        run_break.side_effect = empty_queue
        run_breaks._check_setup([build_break()], workers, False)
        assert found == [worker]

    def test_calls_run_break_once_for_each_code_file_and_test_file_in_order(
        self, run_break, targets, worker, workers
    ):
        """With only a few pairs, a set could give them in the right order by luck."""
        (worker / "copy" / "empty.py").touch()
        texts = {"empty.py": "", "source.py": "é = 1\n"}
        expected = [(file, path, text) for file, text in texts.items() for path in "abcd"]
        breaks = [build_break(file=file, test_file=path) for file, path, _ in expected * 2]
        breaks = [build_break(file="data.json"), *reversed(breaks)]
        targets.side_effect = lambda item, _: [Target("pytest", item["test_file"])]
        run_breaks._check_setup(breaks, workers, False)
        items = [used.args[0] for used in run_break.call_args_list]
        assert [(item["file"], item["test_file"], item["old"]) for item in items] == expected

    @pytest.mark.parametrize(
        ("file", "new"),
        [
            pytest.param("source.py", "raise RuntimeError", id="python"),
            pytest.param("source.js", "throw new Error()", id="javascript"),
            pytest.param("source.ts", "throw new Error()", id="typescript"),
            pytest.param("source.ps1", "throw 'broken'", id="powershell"),
            pytest.param("source.sh", "exit 1", id="shell"),
        ],
    )
    def test_calls_run_break_with_code_that_cannot_load(
        self, run_break, worker, workers, file, new
    ):
        (worker / "copy" / file).write_bytes("é = 1\r\n".encode())
        run_breaks._check_setup([build_break(file=file)], workers, False)
        item = run_break.call_args.args[0]
        assert (item["file"], item["old"], item["new"]) == (file, "é = 1\n", new)

    @pytest.mark.parametrize(
        "final", [pytest.param(False, id="normal"), pytest.param(True, id="final")]
    )
    def test_calls_run_break_with_the_breaks_own_tests_and_the_limit(
        self, clock, run_break, targets, workers, final
    ):
        clock.monotonic.side_effect = [0, 4]
        targets.return_value = [Target("Pester", "tests/a.Tests.ps1", "get-a.*")]
        run_breaks._check_setup([build_break()], workers, final)
        run_break.assert_called_once_with(
            {
                "file": "source.py",
                "test_file": "tests/a.Tests.ps1",
                "filter": "get-a.*",
                "old": "é = 1\n",
                "new": "raise RuntimeError",
            },
            workers,
            40,
            final=False,
        )

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("results", "message"),
        [
            pytest.param(
                [[], ["test"]], "tests/a.py still passes when source.py can't load", id="first_file"
            ),
            pytest.param(
                [["test"], []], "tests/b.py still passes when source.py can't load", id="last_file"
            ),
        ],
    )
    def test_exits_when_tests_pass_with_a_file_that_cannot_load(
        self, run_break, targets, workers, results, message
    ):
        targets.side_effect = lambda item, _: [Target("pytest", item["test_file"])]
        run_break.side_effect = results
        breaks = [build_break(test_file="tests/a.py"), build_break(test_file="tests/b.py")]
        with pytest.raises(SystemExit, match=message):
            run_breaks._check_setup(breaks, workers, False)


class TestCommand:
    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("stop_at_first", "options"),
        [
            pytest.param(False, [], id="every_test"),
            pytest.param(True, ["-x"], id="first"),
        ],
    )
    def test_returns_pytest_command(self, worker, stop_at_first, options):
        command = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--tb=no", "-rfE"]
        command += ["--color=no", "--basetemp", str(worker / "run" / "temp")]
        command += [*options, "tests/unit"]
        assert run_breaks._command(PYTEST_TREE, worker, worker / "run", stop_at_first) == command

    def test_returns_node_command_for_a_file(self, worker):
        path = worker / "copy" / NODE_FILE.path
        path.parent.mkdir(parents=True)
        path.touch()
        assert run_breaks._command(NODE_FILE, worker, worker / "run", False) == [
            "node",
            "--test",
            "--test-reporter=tap",
            str(path),
        ]

    def test_returns_node_command_for_every_test_file_in_a_folder(self, worker):
        (worker / "copy" / "tests" / "unit").mkdir(parents=True)
        command = run_breaks._command(Target("node", "tests/unit"), worker, worker / "run", False)
        folder = worker / "copy" / "tests" / "unit"
        assert command[-1] == str(folder / "**" / "*.test.{js,mjs,cjs,ts,mts,cts}")

    @pytest.mark.parametrize(
        ("stop_at_first", "skip"),
        [pytest.param(False, "None", id="every_test"), pytest.param(True, "Run", id="first")],
    )
    def test_returns_powershell_command_for_pester(self, mocker, worker, stop_at_first, skip):
        mocker.patch.object(run_breaks, "POWERSHELL", "shell")
        mocker.patch.object(run_breaks, "PESTER_RUN", "{path}|{filter}|{skip}")
        path = worker / "copy" / "tests/get.Tests.ps1"
        command = run_breaks._command(PESTER_FILE, worker, worker / "run", stop_at_first)
        assert command == ["shell", "-NoProfile", "-Command", f"{path}|get-a.*|{skip}"]

    def test_returns_pester_script_with_quotes_doubled(self, mocker, worker):
        mocker.patch.object(run_breaks, "PESTER_RUN", "{path}|{filter}|{skip}")
        target = Target("Pester", "tests/it's.Tests.ps1", "get-a.it's*")
        command = run_breaks._command(target, worker, worker / "run", False)
        assert command[-1].endswith("it''s.Tests.ps1|get-a.it''s*|None")

    @pytest.mark.parametrize(
        ("target", "options"),
        [
            pytest.param(BATS_FILE, ["--filter", "^get-a:"], id="with_a_filter"),
            pytest.param(Target("bats", "tests/get.bats"), [], id="without_a_filter"),
        ],
    )
    def test_returns_bats_command(self, worker, target, options):
        path = str(worker / "copy" / "tests/get.bats")
        command = ["bats", "--tap", "--recursive", *options, path]
        assert run_breaks._command(target, worker, worker / "run", False) == command


class TestFindProblem:
    @pytest.fixture
    def break_text(self, mocker):
        return mocker.patch.object(run_breaks, "_break_text")

    @pytest.fixture
    def parse(self, mocker, break_text):
        return mocker.patch.object(run_breaks, "_parse")

    @pytest.fixture(autouse=True)
    def syntax_error(self, mocker):
        return mocker.patch.object(run_breaks, "_syntax_error", return_value=None)

    @pytest.fixture(autouse=True)
    def tool(self, mocker):
        return mocker.patch.object(run_breaks, "_tool", return_value="pytest")

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        "file",
        [
            pytest.param("missing.py", id="missing"),
            pytest.param("tests", id="folder"),
            pytest.param("../outside.py", id="outside"),
            pytest.param("tests/../source.py", id="inside_through_a_parent"),
            pytest.param("/source.py", id="from_the_root"),
            pytest.param("C:source.py", id="drive_without_a_root"),
        ],
    )
    @pytest.mark.usefixtures("parse")
    def test_returns_that_file_is_not_a_relative_path_in_the_folder(self, tmp_path, file):
        """The break could otherwise change a real file and not the one in the copy."""
        folder = tmp_path / "project"
        (folder / "tests").mkdir(parents=True)
        for path in [folder / "source.py", tmp_path / "outside.py"]:
            path.write_text("a = 1", encoding="utf-8")
        result = run_breaks._find_problem(build_break(file=file), folder)
        assert result == f"{file} isn't the relative path of a file in {folder}"

    @pytest.mark.doc_example
    @pytest.mark.usefixtures("parse")
    def test_returns_that_absolute_path_is_not_relative_even_inside_the_folder(self, tmp_path):
        """Joined to the copy's path, it would still be the path of the original file."""
        file = tmp_path / "source.py"
        file.write_text("a = 1", encoding="utf-8")
        result = run_breaks._find_problem(build_break(file=str(file)), tmp_path)
        assert result == f"{file} isn't the relative path of a file in {tmp_path}"

    @pytest.mark.parametrize(
        ("runs", "expected"),
        [
            pytest.param(-1, "runs must be at least 1", id="negative"),
            pytest.param(0, "runs must be at least 1", id="zero"),
            pytest.param(1, None, id="one"),
        ],
    )
    def test_returns_that_runs_are_too_few(self, parse, tmp_path, runs, expected):
        parse.side_effect = ["old", "new"]
        (tmp_path / "source.py").write_text("a = 1", encoding="utf-8")
        assert run_breaks._find_problem(build_break(runs=runs), tmp_path) == expected

    def test_calls_tool_with_test_file(self, tmp_path, tool):
        (tmp_path / "source.py").write_text("a = 1", encoding="utf-8")
        run_breaks._find_problem(build_break(), tmp_path)
        tool.assert_called_once_with("tests/unit/test_source.py")

    def test_returns_that_no_tool_runs_the_test_file(self, tmp_path, tool):
        tool.return_value = None
        (tmp_path / "source.py").write_text("a = 1", encoding="utf-8")
        result = run_breaks._find_problem(build_break(), tmp_path)
        assert result == "no test tool runs tests/unit/test_source.py"

    @pytest.mark.parametrize(
        ("name", "value", "expected"),
        [
            pytest.param("pytest", "a", "pytest tests can't have a filter", id="pytest"),
            pytest.param("node", "a", "node tests can't have a filter", id="node"),
            pytest.param("Pester", "a", None, id="pester"),
            pytest.param("bats", "a", None, id="bats"),
            pytest.param("pytest", "", None, id="empty_filter"),
        ],
    )
    def test_returns_that_a_filter_is_not_possible(self, tmp_path, tool, name, value, expected):
        tool.return_value = name
        (tmp_path / "source.py").write_text("a = 1", encoding="utf-8")
        assert run_breaks._find_problem(build_break(filter=value), tmp_path) == expected

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("text", "old", "count"),
        [
            pytest.param("a = 2", "1", 0, id="missing"),
            pytest.param("a = 1", "A", 0, id="in_a_different_letter_case"),
            pytest.param("a = 1", "1 ", 0, id="without_its_trailing_space"),
            pytest.param("a = 1", ".", 0, id="matching_only_as_a_pattern"),
            pytest.param("a = 1 + 1", "1", 2, id="repeated"),
            pytest.param("a = 1", "", 6, id="empty"),
        ],
    )
    def test_returns_count_of_old_text_before_any_error_from_parse(
        self, parse, tmp_path, text, old, count
    ):
        parse.side_effect = SyntaxError
        (tmp_path / "source.py").write_text(text, encoding="utf-8")
        result = run_breaks._find_problem(build_break(old=old), tmp_path)
        assert result == f"the old text is in the file {count} times, not once"

    @pytest.mark.usefixtures("parse")
    def test_calls_break_text_with_break_and_folder(self, break_text, tmp_path):
        (tmp_path / "source.py").write_text("a = 1", encoding="utf-8")
        run_breaks._find_problem(build_break(), tmp_path)
        break_text.assert_called_once_with(build_break(), tmp_path)

    def test_calls_parse_with_file_and_its_text_before_and_after_the_break(
        self, parse, break_text, tmp_path
    ):
        (tmp_path / "source").mkdir()
        (tmp_path / "source" / "notes.txt").write_text("é = 1\n", encoding="utf-8")
        run_breaks._find_problem(build_break(file="source/notes.txt"), tmp_path)
        assert parse.call_args_list == [
            call("source/notes.txt", "é = 1\n"),
            call("source/notes.txt", break_text.return_value),
        ]

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("file", "results"),
        [
            pytest.param("source.py", ["old", SyntaxError("cause")], id="syntax_error"),
            pytest.param("settings.json", ["old", ValueError("cause")], id="value_error"),
            pytest.param("settings.json", ValueError("cause"), id="already_before_the_break"),
        ],
    )
    def test_returns_error_from_parse(self, parse, tmp_path, file, results):
        parse.side_effect = results
        (tmp_path / file).write_text("a = 1", encoding="utf-8")
        result = run_breaks._find_problem(build_break(file=file), tmp_path)
        assert result == "the broken file isn't valid: cause"

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("file", "new"),
        [
            pytest.param("source.py", "(1)", id="python_layout"),
            pytest.param("settings.json", " 1 ", id="json_layout"),
            pytest.param("notes.txt", "1", id="same_text"),
        ],
    )
    def test_returns_that_nothing_changes_when_parse_results_are_equal(
        self, parse, tmp_path, file, new
    ):
        parse.side_effect = [["same"], ["same"]]
        (tmp_path / file).write_text("a = 1", encoding="utf-8")
        result = run_breaks._find_problem(build_break(file=file, new=new), tmp_path)
        assert result == "it doesn't change what the file does"

    @pytest.mark.parametrize(
        ("file", "old"),
        [
            pytest.param("source.py", "1", id="python"),
            pytest.param("settings.json", "1", id="json"),
            pytest.param("notes.txt", "1", id="other"),
            pytest.param("source.py", "1\nb", id="several_lines_with_windows_line_endings"),
        ],
    )
    def test_returns_none_when_parse_results_differ(self, parse, tmp_path, file, old):
        parse.side_effect = ["old", "new"]
        (tmp_path / file).write_bytes(b"a = 1\r\nb = 2\r\n")
        assert run_breaks._find_problem(build_break(file=file, old=old), tmp_path) is None

    def test_calls_syntax_error_with_file_and_its_broken_text(
        self, break_text, parse, syntax_error, tmp_path
    ):
        parse.side_effect = ["old", "new"]
        (tmp_path / "source.ts").write_text("a = 1", encoding="utf-8")
        run_breaks._find_problem(build_break(file="source.ts"), tmp_path)
        syntax_error.assert_called_once_with("source.ts", break_text.return_value)

    def test_returns_error_from_syntax_error(self, parse, syntax_error, tmp_path):
        parse.side_effect = ["old", "new"]
        syntax_error.return_value = "Unexpected token"
        (tmp_path / "source.ts").write_text("a = 1", encoding="utf-8")
        result = run_breaks._find_problem(build_break(file="source.ts"), tmp_path)
        assert result == "the broken file isn't valid: Unexpected token"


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
                ["c", "a", "b"],
                ["c: no break has this name", "b: no break has this name"],
                id="unknown_names_beside_a_known_one",
            ),
            pytest.param(
                ["name", "Name", "name "],
                ["NAME", " name", "nam"],
                [
                    "NAME: no break has this name",
                    " name: no break has this name",
                    "nam: no break has this name",
                ],
                id="names_that_are_only_similar",
            ),
            pytest.param(
                ["b", "a", "c", "b", "a", "a"],
                [],
                ["a: used more than once", "b: used more than once"],
                id="repeated_names_beside_a_single_one",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                [*"hgfedcba", *"hgfedcba"],
                [],
                [f"{name}: used more than once" for name in "abcdefgh"],
                id="many_repeated_names_in_order",
            ),
        ],
    )
    def test_returns_a_line_for_each_unknown_and_repeated_name(self, known, names, expected):
        breaks = [build_break(name) for name in known]
        assert run_breaks._find_problems(breaks, [], names, Path("project")) == expected

    def test_returns_every_kind_of_problem_together(self, find_problem):
        find_problem.return_value = "is wrong"
        breaks = [build_break("b"), build_break("b")]
        result = run_breaks._find_problems(breaks, breaks[:1], ["a"], Path("project"))
        assert result == ["a: no break has this name", "b: used more than once", "b: is wrong"]

    def test_calls_find_problem_only_with_chosen_breaks(self, find_problem):
        first, second = build_break("first"), build_break("second")
        run_breaks._find_problems([first, second], [second], [], Path("project"))
        find_problem.assert_called_once_with(second, Path("project"))

    def test_returns_name_and_problem_only_of_breaks_with_one(self, find_problem):
        find_problem.side_effect = [None, "is wrong", "is broken"]
        breaks = [build_break("c"), build_break("b"), build_break("a")]
        result = run_breaks._find_problems(breaks, breaks, [], Path("project"))
        assert result == ["b: is wrong", "a: is broken"]


class TestMakeWorkers:
    @pytest.fixture
    def folder(self, tmp_path):
        folder = tmp_path / "project"
        for name in ["__empty__", "__pycache__", "tests/__pycache__"]:
            (folder / name).mkdir(parents=True)
        for name in [".hidden", "__pycache__.py", "__pycache__/a.pyc", "tests/__pycache__/b.pyc"]:
            (folder / name).touch()
        (folder / "tests" / "test_source.py").write_text("original", encoding="utf-8")
        return folder

    @pytest.fixture
    def root(self, tmp_path):
        (tmp_path / "root").mkdir()
        return tmp_path / "root"

    @pytest.mark.parametrize(
        "processes", [pytest.param(1, id="one"), pytest.param(3, id="several")]
    )
    def test_returns_a_folder_for_each_process(self, root, folder, processes):
        workers = run_breaks._make_workers(root, folder, processes)
        found = [workers.get_nowait() for _ in range(workers.qsize())]
        assert found == [root / str(number) for number in range(processes)]

    def test_copies_everything_except_python_caches(self, root, folder):
        run_breaks._make_workers(root, folder, 1)
        copy = root / "0" / "copy"
        assert {path.relative_to(copy).as_posix() for path in copy.rglob("*")} == {
            ".hidden",
            "__empty__",
            "__pycache__.py",
            "tests",
            "tests/test_source.py",
        }

    def test_copies_a_linked_file_instead_of_the_link(self, root, folder):
        """A break written to a link could change a file outside the copy."""
        (folder / "link.py").symlink_to(folder / "tests" / "test_source.py")
        run_breaks._make_workers(root, folder, 1)
        copied = root / "0" / "copy" / "link.py"
        assert (copied.is_file(), copied.is_symlink()) == (True, False)

    def test_keeps_permission_to_run_a_file(self, root, folder):
        """Windows has no such permission, so only Linux and macOS can fail this."""
        script = folder / "tests" / "test_source.py"
        script.chmod(0o755)
        run_breaks._make_workers(root, folder, 1)
        copied = root / "0" / "copy" / "tests" / "test_source.py"
        assert copied.stat().st_mode == script.stat().st_mode

    @pytest.mark.doc_example
    def test_leaves_folder_and_other_copies_unchanged_when_one_copy_changes(self, root, folder):
        run_breaks._make_workers(root, folder, 2)
        copies = [folder, root / "0" / "copy", root / "1" / "copy"]
        files = [copy / "tests" / "test_source.py" for copy in copies]
        files[1].write_text("changed", encoding="utf-8")
        assert [file.read_text(encoding="utf-8") for file in files] == [
            "original",
            "changed",
            "original",
        ]


class TestParse:
    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("file", "text", "error", "message"),
        [
            pytest.param("source.py", "a = (", SyntaxError, "never closed", id="python"),
            pytest.param(
                "source.py", "a = '\0'", SyntaxError, "null bytes", id="python_null_character"
            ),
            pytest.param(
                "source.py",
                "return 1",
                SyntaxError,
                "'return' outside function",
                id="python_that_cannot_be_compiled",
            ),
            pytest.param(
                "settings.json", "", json.JSONDecodeError, "Expecting value", id="json_empty"
            ),
            pytest.param(
                "settings.json",
                '{"a": 1,}',
                json.JSONDecodeError,
                "trailing comma",
                id="json_trailing_comma",
            ),
            pytest.param(
                "settings.json",
                '{"a": "\n"}',
                json.JSONDecodeError,
                "Invalid control character",
                id="json_line_break_in_string",
            ),
        ],
    )
    def test_propagates_error_from_parser_for_invalid_text(self, file, text, error, message):
        with pytest.raises(error, match=message):
            run_breaks._parse(file, text)

    @pytest.mark.parametrize(
        ("file", "first", "second", "expected"),
        [
            pytest.param("source.py", "a = 1", "a  =  1", True, id="python_layout"),
            pytest.param(
                "source.py", "a = 1", "a = 1  # type: int", True, id="python_type_comment"
            ),
            pytest.param("source.py", "", "# one", True, id="python_only_a_comment"),
            pytest.param("source.py", "a = 1", "a = 2", False, id="python_value"),
            pytest.param("source.py", "a = '# 1'", "a = '# 2'", False, id="python_hash_in_string"),
            pytest.param("source.py", "'one'", "'two'", False, id="python_docstring"),
            pytest.param(
                "source.py",
                "if a:\n    b\nc",
                "if a:\n    b\n    c",
                False,
                id="python_indentation",
            ),
            pytest.param("settings.json", '{"a": 1}', '{ "a":1 }', True, id="json_layout"),
            pytest.param(
                "settings.json", '{"a": 1, "b": 2}', '{"b": 2, "a": 1}', True, id="json_key_order"
            ),
            pytest.param("settings.json", '{"a": 1}', '{"a": 2}', False, id="json_value"),
            pytest.param("settings.json", '{"a": 1}', '{"a": true}', False, id="json_true_for_1"),
            pytest.param("settings.json", '{"a": 1}', '{"a": 1.0}', False, id="json_decimal"),
            pytest.param(
                "settings.json", '{"a": "b"}', '{"a": " b"}', False, id="json_space_in_string"
            ),
        ],
    )
    def test_returns_equal_results_only_for_the_same_meaning(self, file, first, second, expected):
        assert (run_breaks._parse(file, first) == run_breaks._parse(file, second)) is expected

    @pytest.mark.parametrize("file", [".pylintrc", "copy", "data.jsonl", "to_json"])
    def test_returns_text_unchanged_for_other_files(self, file):
        """A name can contain py or json without being a Python or JSON file."""
        assert run_breaks._parse(file, " a  = 1  # one\n") == " a  = 1  # one\n"


class TestParseArguments:
    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("field", "extra", "names", "final"),
        [
            pytest.param("caught_before", [], [], False, id="caught_before"),
            pytest.param("caught_after", [], [], False, id="caught_after"),
            pytest.param("caught_before", ["a", "b"], ["a", "b"], False, id="names"),
            pytest.param("caught_before", ["--final"], [], True, id="final"),
            pytest.param(
                "caught_before", ["--final", "a", "b"], ["a", "b"], True, id="final_before_names"
            ),
            pytest.param(
                "caught_before", ["a", "--final", "b"], ["a", "b"], True, id="final_between_names"
            ),
        ],
    )
    def test_returns_every_argument(self, mocker, field, extra, names, final):
        command = ["run_breaks.py", "breaks.json", "project", field, "2", *extra]
        mocker.patch.object(sys, "argv", command)
        assert vars(run_breaks._parse_arguments()) == {
            "breaks": Path("breaks.json"),
            "folder": Path("project"),
            "field": field,
            "processes": 2,
            "names": names,
            "final": final,
        }

    def test_returns_one_process(self, mocker):
        command = ["run_breaks.py", "breaks.json", "project", "caught_before", "1"]
        mocker.patch.object(sys, "argv", command)
        assert run_breaks._parse_arguments().processes == 1

    @pytest.mark.parametrize(
        ("arguments", "message"),
        [
            pytest.param([], "required: breaks, folder, field, processes", id="no_arguments"),
            pytest.param(
                ["breaks.json", "project", "caught", "2"],
                "invalid choice: 'caught'",
                id="unknown_field",
            ),
            pytest.param(
                ["breaks.json", "project", "caught_before", "1.5"],
                "invalid int value: '1.5'",
                id="processes_not_a_whole_number",
            ),
            pytest.param(
                ["breaks.json", "project", "caught_before", "2", "--finl"],
                "unrecognized arguments: --finl",
                id="unknown_option",
            ),
            pytest.param(
                ["breaks.json", "project", "caught_before", "0"],
                "argument processes: must be at least 1",
                id="no_processes",
            ),
            pytest.param(
                ["breaks.json", "project", "caught_before", "-1"],
                "argument processes: must be at least 1",
                id="negative_processes",
            ),
        ],
    )
    def test_prints_error_that_names_the_cause(self, mocker, capsys, arguments, message):
        mocker.patch.object(sys, "argv", ["run_breaks.py", *arguments])
        with contextlib.suppress(SystemExit):
            run_breaks._parse_arguments()
        assert message in capsys.readouterr().err


class TestPrintResults:
    @pytest.mark.parametrize(
        ("field", "breaks", "expected"),
        [
            pytest.param("caught_before", [], "0 of 0 breaks caught\n", id="no_breaks"),
            pytest.param(
                "caught_after",
                [
                    build_break("new", caught_after=["test_a", "test_b"]),
                    build_break("gained", caught_before=[], caught_after=["time limit"]),
                ],
                "2 of 2 breaks caught\n",
                id="all_caught",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                "caught_before",
                [
                    build_break("missed", caught_before=[]),
                    build_break("caught", caught_before=["test"]),
                ],
                "missed: missed\n1 of 2 breaks caught\n",
                id="before",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                "caught_before",
                [build_break("gained", caught_before=[], caught_after=["test"])],
                "gained: missed\n0 of 1 breaks caught\n",
                id="before_again_when_after_is_saved",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                "caught_after",
                [
                    build_break("missed", caught_before=[], caught_after=[]),
                    build_break("lost", caught_before=["test"], caught_after=[]),
                    build_break("new", caught_after=[]),
                    build_break("kept", caught_before=["test"], caught_after=["test"]),
                ],
                "missed: missed\nlost: LOST, it was caught before\nnew: missed\n"
                "1 of 4 breaks caught\n",
                id="after",
                marks=pytest.mark.doc_example,
            ),
        ],
    )
    def test_prints_each_uncaught_break_and_the_total(self, capsys, field, breaks, expected):
        run_breaks._print_results(breaks, field)
        assert capsys.readouterr().out == expected


class TestRunBreak:
    @pytest.fixture(autouse=True)
    def break_text(self, mocker):
        return mocker.patch.object(run_breaks, "_break_text", return_value="é = 2\n")

    @pytest.fixture
    def item(self):
        return build_break(file="src/source.py")

    @pytest.fixture(autouse=True)
    def targets(self, mocker):
        targets = [PYTEST_FILE, PYTEST_TREE]
        return mocker.patch.object(run_breaks, "_targets", return_value=targets)

    @pytest.fixture(autouse=True)
    def run_tests(self, mocker):
        return mocker.patch.object(run_breaks, "_run_tests", return_value=["test"])

    @pytest.fixture(autouse=True)
    def source(self, worker):
        source = worker / "copy" / "src" / "source.py"
        source.parent.mkdir()
        source.write_bytes("é = 1\r\n".encode())
        return source

    def test_calls_run_tests_while_worker_is_out_of_the_queue(self, run_tests, item, workers):
        """Another thread could otherwise take the worker and test two breaks at once."""
        empty = []
        run_tests.side_effect = lambda *_: empty.append(workers.empty()) or ["test"]
        run_breaks._run_break(item, workers, 45, False)
        assert empty == [True]

    def test_calls_break_text_with_break_and_copy(self, break_text, item, worker, workers):
        run_breaks._run_break(item, workers, 45, False)
        break_text.assert_called_once_with(item, worker / "copy")

    def test_calls_run_tests_with_the_break_in_the_file_every_time(
        self, run_tests, source, item, workers
    ):
        seen = set()
        run_tests.side_effect = lambda *_: seen.add(source.read_bytes()) or []
        run_breaks._run_break(item | {"runs": 2}, workers, 45, True)
        assert seen == {"é = 2\n".encode()}

    def test_propagates_error_from_write_text(self, break_text, item, workers):
        break_text.return_value = "\ud800"
        with pytest.raises(UnicodeEncodeError):
            run_breaks._run_break(item, workers, 45, False)

    @pytest.mark.parametrize(
        "final", [pytest.param(False, id="normal"), pytest.param(True, id="final")]
    )
    def test_calls_targets_with_break_and_final(self, targets, item, workers, final):
        run_breaks._run_break(item, workers, 45, final)
        targets.assert_called_once_with(item, final)

    @pytest.mark.doc_example
    def test_calls_run_tests_for_every_run_of_each_target(self, run_tests, item, worker, workers):
        run_tests.side_effect = [["a"], ["a"], [], ["b"], ["b"], ["b"]]
        run_breaks._run_break(item | {"runs": 3}, workers, 45, True)
        first = call(worker, PYTEST_FILE, 45, True)
        second = call(worker, PYTEST_TREE, 45, True)
        assert run_tests.call_args_list == [first] * 3 + [second] * 3

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        "final", [pytest.param(False, id="normal"), pytest.param(True, id="final")]
    )
    def test_calls_run_tests_once_when_the_first_target_catches_the_break(
        self, run_tests, item, worker, workers, final
    ):
        run_breaks._run_break(item, workers, 45, final)
        run_tests.assert_called_once_with(worker, PYTEST_FILE, 45, final)

    def test_propagates_error_from_run_tests(self, run_tests, item, workers):
        run_tests.side_effect = OSError("cannot start pytest")
        with pytest.raises(OSError, match="cannot start pytest"):
            run_breaks._run_break(item, workers, 45, False)

    @pytest.mark.parametrize(
        ("used", "runs", "results", "expected"),
        [
            pytest.param(
                ["first"],
                1,
                [["b", "a", "c"]],
                ["b", "a", "c"],
                id="caught",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(["first"], 1, [[]], [], id="missed"),
            pytest.param(
                ["first"],
                2,
                [["a"], ["b"]],
                ["a"],
                id="caught_every_time",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                ["first"],
                2,
                [["a"], []],
                [],
                id="missed_last_time",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                ["first"],
                3,
                [["a"], [], ["a"]],
                [],
                id="missed_between_catches",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                ["first", "second"],
                1,
                [[], ["c"]],
                ["c"],
                id="caught_only_by_second_target",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(["first", "second"], 1, [[], []], [], id="missed_by_both_targets"),
            pytest.param(
                ["first", "second"],
                2,
                [[], ["a"], ["c"], ["d"]],
                ["c"],
                id="missed_first_time_then_caught_by_second_target",
                marks=pytest.mark.doc_example,
            ),
        ],
    )
    def test_returns_failed_tests_of_the_first_target_that_catches_the_break_every_time(
        self, targets, run_tests, item, workers, used, runs, results, expected
    ):
        targets.return_value, run_tests.side_effect = used, results
        assert run_breaks._run_break(item | {"runs": runs}, workers, 45, True) == expected

    @pytest.mark.parametrize(
        ("text", "error"),
        [
            pytest.param("é = 2\n", None, id="success"),
            pytest.param("é = 2\n", OSError, id="error_from_run_tests"),
            pytest.param("\ud800", None, id="error_from_write_text"),
        ],
    )
    def test_puts_worker_back_once_with_the_original_file_whether_or_not_it_fails(
        self, break_text, run_tests, source, item, worker, text, error
    ):
        """Another thread can take the worker as soon as it is back in the queue."""
        put_back = []
        workers = Mock()
        workers.get.return_value = worker
        workers.put.side_effect = lambda used: put_back.append((used, source.read_bytes()))
        break_text.return_value, run_tests.side_effect = text, error
        with contextlib.suppress(OSError, UnicodeEncodeError):
            run_breaks._run_break(item, workers, 45, False)
        assert put_back == [(worker, "é = 1\r\n".encode())]

    def test_puts_worker_back_when_the_file_cannot_be_restored(self, mocker, item, worker, workers):
        """Another break would otherwise wait for a worker for ever, and hide the error."""
        mocker.patch.object(run_breaks.Path, "write_bytes", side_effect=OSError)
        with contextlib.suppress(OSError):
            run_breaks._run_break(item, workers, 45, False)
        assert workers.get_nowait() == worker

    def test_propagates_error_from_write_bytes(self, mocker, item, workers):
        """The next break would otherwise run with this one still in the file."""
        mocker.patch.object(run_breaks.Path, "write_bytes", side_effect=OSError("read-only"))
        with pytest.raises(OSError, match="read-only"):
            run_breaks._run_break(item, workers, 45, False)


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

    @pytest.fixture
    def write_output(self, run):
        def write(code, output):
            def fake_run(*_, stdout, **__):
                stdout.buffer.write(output)
                return Mock(returncode=code)

            run.side_effect = fake_run

        return write

    def test_calls_mkdtemp_in_worker_folder(self, mkdtemp, worker):
        run_breaks._run_tests(worker, PYTEST_TREE, 30, False)
        mkdtemp.assert_called_once_with(dir=worker)

    @pytest.mark.parametrize(
        "stop_at_first", [pytest.param(False, id="every_test"), pytest.param(True, id="first")]
    )
    def test_calls_run_with_command_for_the_target(self, mocker, run, worker, stop_at_first):
        command = mocker.patch.object(run_breaks, "_command")
        run_breaks._run_tests(worker, PYTEST_TREE, 30, stop_at_first)
        command.assert_called_once_with(PYTEST_TREE, worker, worker / "run", stop_at_first)
        run.assert_called_once_with(command.return_value, **run.call_args.kwargs)

    def test_calls_run_with_users_environment_without_their_pytest_options(
        self, run, worker, mocker
    ):
        mocker.patch.dict(os.environ, {"PYTEST_ADDOPTS": "-q", "OTHER": "kept"}, clear=True)
        run_breaks._run_tests(worker, PYTEST_TREE, 30, False)
        assert run.call_args.kwargs["env"] == {
            "PYTEST_ADDOPTS": "",
            "OTHER": "kept",
            "PYTHONDONTWRITEBYTECODE": "1",
        }

    def test_calls_run_with_output_file_in_temp_folder(self, run, worker):
        """A process left behind by one run must not write to the output of the next."""
        run_breaks._run_tests(worker, PYTEST_TREE, 30, False)
        assert Path(run.call_args.kwargs["stdout"].name).parent == worker / "run"

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        "limit", [pytest.param(None, id="no_limit"), pytest.param(30.5, id="limit")]
    )
    def test_calls_run_once_in_copy_with_limit_no_input_and_errors_in_output(
        self, run, worker, limit
    ):
        run_breaks._run_tests(worker, PYTEST_TREE, limit, False)
        run.assert_called_once_with(
            ANY,
            cwd=worker / "copy",
            env=ANY,
            stdin=run_breaks.subprocess.DEVNULL,
            stdout=ANY,
            stderr=run_breaks.subprocess.STDOUT,
            timeout=limit,
        )

    @pytest.mark.usefixtures("stop_processes")
    def test_propagates_error_from_run(self, run, worker):
        run.side_effect = OSError("cannot start")
        with pytest.raises(OSError, match="cannot start"):
            run_breaks._run_tests(worker, PYTEST_TREE, 30, False)

    @pytest.mark.doc_example
    def test_calls_stop_processes_with_worker_folder_when_time_runs_out(
        self, run, stop_processes, worker
    ):
        """The text ends in a separator, so that worker 1 doesn't also match worker 10."""
        run.side_effect = subprocess.TimeoutExpired("pytest", 30)
        run_breaks._run_tests(worker, PYTEST_TREE, 30, False)
        stop_processes.assert_called_once_with(f"{worker.parent.name}{os.sep}0{os.sep}")

    @pytest.mark.doc_example
    @pytest.mark.usefixtures("stop_processes")
    def test_returns_time_limit_when_time_runs_out(self, run, worker):
        run.side_effect = subprocess.TimeoutExpired("pytest", 30)
        assert run_breaks._run_tests(worker, PYTEST_TREE, 30, False) == ["time limit"]

    @pytest.mark.parametrize(
        ("code", "output", "expected"),
        [
            pytest.param(0, b"FAILED tests/a.py::test_a\n", [], id="passed"),
            pytest.param(
                1,
                b"FAILED tests/a.py::test_a\r\n",
                ["tests/a.py::test_a"],
                id="windows_line_ending",
            ),
            pytest.param(
                1,
                b"FAILED tests/\xc3\xa9 b.py::test_a\n",
                ["tests/é b.py::test_a"],
                id="accent_and_space_in_path",
            ),
            pytest.param(
                1,
                b"\xff\nFAILED tests/a.py::test_a\n",
                ["tests/a.py::test_a"],
                id="not_valid_utf_8",
            ),
            pytest.param(
                1,
                b"FAILED tests/a.py::test_a[x y]\n1 failed\n",
                ["tests/a.py::test_a[x y]"],
                id="failed",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                1,
                b"FAILED tests/a.py::test_a - assert [1]\n",
                ["tests/a.py::test_a"],
                id="failed_with_message",
            ),
            pytest.param(
                1,
                b"FAILED tests/a.py::test_a[b - c] - no - d\n",
                ["tests/a.py::test_a[b - c]"],
                id="failed_with_dash_in_id",
            ),
            pytest.param(
                1,
                b"FAILED tests/a.py::test_a[b[0]] - assert [1]\n",
                ["tests/a.py::test_a[b[0]]"],
                id="failed_with_brackets_in_id",
            ),
            pytest.param(
                1,
                b"FAILED tests/a.py::test_a\nERROR tests/a.py::test_b\n",
                ["tests/a.py::test_a", "tests/a.py::test_b"],
                id="failed_and_error",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                1,
                b"".join(b"FAILED tests/a.py::test_%d\n" % number for number in range(20)),
                [f"tests/a.py::test_{number}" for number in range(20)],
                id="many_failed_in_order",
            ),
            pytest.param(
                1,
                b"FAILED tests/a.py::test_b\nFAILED tests/a.py::test_a\nERROR tests/a.py::test_b\n",
                ["tests/a.py::test_b", "tests/a.py::test_a"],
                id="same_test_failed_and_error",
            ),
            pytest.param(2, b"ERROR tests/a.py\n", ["tests/a.py"], id="file_cannot_load"),
            pytest.param(
                3,
                b"a test printed FAILED\nit FAILED here\nFAILED \nerror again\n",
                ["exit code 3"],
                id="no_line_with_an_id",
            ),
        ],
    )
    def test_returns_each_id_in_the_summary_once_or_exit_code(
        self, write_output, worker, code, output, expected
    ):
        write_output(code, b"FAILED tests/a.py::test_logged\n" + SUMMARY_HEADER + output)
        assert run_breaks._run_tests(worker, PYTEST_TREE, 30, False) == expected

    @pytest.mark.parametrize(
        ("code", "output"),
        [
            pytest.param(
                4, b"ERROR: file or directory not found: tests/a.py\n", id="file_not_found"
            ),
            pytest.param(5, b"no tests ran in 0.07s\n", id="no_tests"),
            pytest.param(3, b"FAILED tests/a.py::test_logged\n", id="crash"),
            pytest.param(-11, b"", id="stopped_by_signal"),
        ],
    )
    def test_returns_exit_code_when_there_is_no_summary(self, write_output, worker, code, output):
        write_output(code, output)
        assert run_breaks._run_tests(worker, PYTEST_TREE, 30, False) == [f"exit code {code}"]

    @pytest.mark.parametrize(
        ("target", "output", "expected"),
        [
            pytest.param(
                NODE_FILE,
                b"    ok 1 - a\n    not ok 2 - b - c\nnot ok 1 - group\n# not ok 3 - d\n",
                ["b - c", "group"],
                id="node",
            ),
            pytest.param(
                PESTER_FILE,
                b"WARNING: FAILED x\r\nFAILED get-a.gives a\r\nFAILED get-a.gives [b] - c\r\n",
                ["get-a.gives a", "get-a.gives [b] - c"],
                id="pester",
            ),
            pytest.param(
                BATS_FILE,
                b"1..3\nok 1 a\nnot ok 2 get-a: b\n# not ok 9 c\nnot ok 10 get-a: d\n",
                ["get-a: b", "get-a: d"],
                id="bats",
            ),
            pytest.param(NODE_FILE, b"not ok 1 - a\nnot ok 1 - a\n", ["a"], id="same_name_twice"),
            pytest.param(NODE_FILE, b"cannot start\n", ["exit code 1"], id="no_line_with_an_id"),
        ],
    )
    def test_returns_failed_tests_of_other_tools(
        self, write_output, worker, target, output, expected
    ):
        write_output(1, output)
        assert run_breaks._run_tests(worker, target, 30, False) == expected


class TestStopProcesses:
    @pytest.fixture(autouse=True)
    def run(self, mocker):
        return mocker.patch.object(run_breaks, "subprocess").run

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("platform", "text"),
        [
            pytest.param("linux", "run_breaks_1", id="linux_whole_folder"),
            pytest.param("darwin", "run_breaks_1/0/", id="macos_worker_folder"),
        ],
    )
    def test_calls_run_with_pkill_outside_windows(self, run, mocker, platform, text):
        mocker.patch.object(run_breaks, "sys", platform=platform)
        run_breaks._stop_processes(text)
        run.assert_called_once_with(["pkill", "-KILL", "-f", text], capture_output=True)

    def test_propagates_error_from_run_when_pkill_is_not_installed(self, run, mocker):
        """Processes would otherwise be left running without any warning."""
        mocker.patch.object(run_breaks, "sys", platform="linux")
        run.side_effect = FileNotFoundError("no pkill")
        with pytest.raises(FileNotFoundError, match="no pkill"):
            run_breaks._stop_processes("run_breaks_1")

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        "text",
        [
            pytest.param("run_breaks_1", id="whole_folder"),
            pytest.param("run_breaks_1\\0\\", id="worker_folder"),
        ],
    )
    def test_calls_run_with_powershell_script_on_windows(self, run, mocker, text):
        """The whole script is compared, because a small mistake could stop unrelated processes."""
        mocker.patch.object(run_breaks, "sys", platform="win32")
        run_breaks._stop_processes(text)
        script = (
            "Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and "
            "$_.CommandLine -and $_.CommandLine.Contains('" + text + "') } | ForEach-Object "
            "{ Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
        )
        command = ["powershell", "-NoProfile", "-Command", script]
        run.assert_called_once_with(command, capture_output=True)


class TestSuffix:
    @pytest.mark.parametrize(
        ("file", "expected"),
        [
            pytest.param("src/source.py", "py", id="one_dot"),
            pytest.param("tests/source.test.mjs", "mjs", id="two_dots"),
            pytest.param("my.project/source", "project/source", id="only_in_the_folder"),
            pytest.param("source", "source", id="none"),
        ],
    )
    def test_returns_text_after_the_last_dot(self, file, expected):
        assert run_breaks._suffix(file) == expected


class TestSyntaxError:
    @pytest.fixture(autouse=True)
    def run(self, mocker):
        run = mocker.patch.object(run_breaks, "subprocess").run
        run.return_value = Mock(returncode=0, stderr="")
        return run

    @pytest.mark.parametrize("file", ["source.py", "settings.json", "notes.txt", "profile.bats"])
    def test_does_not_call_run_for_files_without_a_checker(self, run, file):
        run_breaks._syntax_error(file, "text")
        run.assert_not_called()

    @pytest.mark.parametrize(
        ("file", "command"),
        [
            pytest.param("a.ps1", [run_breaks.POWERSHELL, "-NoProfile"], id="powershell"),
            pytest.param("a.sh", ["bash", "-n"], id="shell"),
            pytest.param("a.js", ["node", "--no-warnings"], id="js"),
            pytest.param("a.mjs", ["node", "--no-warnings"], id="mjs"),
            pytest.param("a.cjs", ["node", "--no-warnings"], id="cjs"),
            pytest.param("a.ts", ["node", "--no-warnings"], id="ts"),
            pytest.param("a.mts", ["node", "--no-warnings"], id="mts"),
            pytest.param("a.cts", ["node", "--no-warnings"], id="cts"),
        ],
    )
    def test_calls_run_with_the_checker_of_the_language(self, run, file, command):
        run_breaks._syntax_error(file, "text")
        assert run.call_args.args[0][:2] == command

    @pytest.mark.parametrize(
        ("file", "expected"),
        [
            pytest.param("a.js", False, id="js"),
            pytest.param("a.mjs", False, id="mjs"),
            pytest.param("a.cjs", False, id="cjs"),
            pytest.param("a.ts", True, id="ts"),
            pytest.param("a.mts", True, id="mts"),
            pytest.param("a.cts", True, id="cts"),
        ],
    )
    def test_calls_run_with_typescript_only_for_typescript_files(self, run, file, expected):
        run_breaks._syntax_error(file, "text")
        assert (run.call_args.args[0][-1] == "typescript") is expected

    def test_calls_run_without_byte_order_mark(self, run):
        run_breaks._syntax_error("a.ps1", "\ufefftext")
        assert run.call_args.kwargs["input"] == "text"

    def test_calls_run_with_text_as_input(self, run):
        run_breaks._syntax_error("a.sh", "é")
        run.assert_called_once_with(
            ["bash", "-n"], input="é", capture_output=True, text=True, encoding="utf-8"
        )

    @pytest.mark.parametrize(
        ("code", "stderr", "expected"),
        [
            pytest.param(0, "", None, id="valid"),
            pytest.param(0, "a warning", None, id="valid_with_a_warning"),
            pytest.param(2, "line 1: syntax error\n", "line 1: syntax error", id="invalid"),
        ],
    )
    def test_returns_what_the_checker_prints_when_it_fails(self, run, code, stderr, expected):
        run.return_value = Mock(returncode=code, stderr=stderr)
        assert run_breaks._syntax_error("a.sh", "text") == expected


class TestTargets:
    @pytest.fixture(autouse=True)
    def tool(self, mocker):
        return mocker.patch.object(run_breaks, "_tool", return_value="pytest")

    def test_calls_tool_with_test_file(self, tool):
        run_breaks._targets(build_break(), True)
        tool.assert_called_once_with("tests/unit/test_source.py")

    def test_leaves_the_break_unchanged(self):
        """The same breaks are written back to breaks.json after they run."""
        item = build_break()
        run_breaks._targets(item, True)
        assert item == build_break()

    @pytest.mark.parametrize(
        ("item", "final", "expected"),
        [
            pytest.param(
                {"test_file": "tests/unit/test_source.py"},
                False,
                [PYTEST_FILE],
                id="normal_without_tree",
            ),
            pytest.param(
                build_break(), False, [PYTEST_FILE], id="normal", marks=pytest.mark.doc_example
            ),
            pytest.param(
                build_break(),
                True,
                [PYTEST_FILE, PYTEST_TREE],
                id="final_unit",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                build_break(
                    tree="integration", test_file="tests/integration/my_package/test_source.py"
                ),
                True,
                [
                    Target("pytest", "tests/integration/my_package/test_source.py"),
                    Target("pytest", "tests/integration"),
                ],
                id="final_integration_in_subfolder",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                build_break(filter="get-a.*"),
                False,
                [Target("pytest", "tests/unit/test_source.py", "get-a.*")],
                id="normal_with_filter",
            ),
            pytest.param(
                build_break(filter="get-a.*"),
                True,
                [Target("pytest", "tests/unit/test_source.py", "get-a.*")],
                id="final_with_filter",
                marks=pytest.mark.doc_example,
            ),
        ],
    )
    def test_returns_own_tests_then_tree_only_for_final_run_without_filter(
        self, item, final, expected
    ):
        """The setup check runs a break of its own, which has no tree."""
        assert run_breaks._targets(item, final) == expected

    def test_raises_key_error_when_final_break_has_no_tree(self):
        """Guessing a tree could run the wrong tests."""
        with pytest.raises(KeyError, match="tree"):
            run_breaks._targets({"test_file": "tests/unit/test_source.py"}, True)


class TestTool:
    @pytest.mark.parametrize(
        ("test_file", "expected"),
        [
            pytest.param("tests/get.Tests.ps1", "Pester", id="pester"),
            pytest.param("tests/get.ps1", None, id="powershell_without_tests_in_its_name"),
            pytest.param("tests/get.test.js", "node", id="js"),
            pytest.param("tests/get.test.mjs", "node", id="mjs"),
            pytest.param("tests/get.test.cjs", "node", id="cjs"),
            pytest.param("tests/get.test.ts", "node", id="ts"),
            pytest.param("tests/get.test.mts", "node", id="mts"),
            pytest.param("tests/get.test.cts", "node", id="cts"),
            pytest.param("tests/get.test.tsx", None, id="tsx"),
            pytest.param("tests/get.mjs", None, id="javascript_without_test_in_its_name"),
            pytest.param("tests/test_get.py", "pytest", id="pytest"),
            pytest.param("tests/get.bats", "bats", id="bats"),
            pytest.param("tests/get", None, id="no_suffix"),
        ],
    )
    def test_returns_tool_for_the_name_of_the_file(self, test_file, expected):
        assert run_breaks._tool(test_file) == expected
