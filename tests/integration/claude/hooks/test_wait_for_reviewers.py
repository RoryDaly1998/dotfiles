import contextlib
import io
import json
import os

import pytest

from claude.hooks import wait_for_reviewers
from tests.helpers import SHELL_TASK, START, build_reviewer_task
from tests.integration.claude.hooks.helpers import ScheduledClock, run_script

pytestmark = pytest.mark.integration


@pytest.fixture
def add_marker(marker_folder):
    def add(name, age):
        marker_folder.mkdir(exist_ok=True)
        (marker_folder / name).touch()
        os.utime(marker_folder / name, (START, START - age))

    return add


@pytest.fixture
def clock(mocker):
    return mocker.patch.object(wait_for_reviewers, "time", ScheduledClock())


@pytest.fixture
def marker_folder(mocker, tmp_path):
    return mocker.patch.object(wait_for_reviewers, "MARKER_FOLDER", tmp_path / "markers")


@pytest.fixture
def record(run_main):
    return lambda agent_id, session_id="s1": run_main(
        {"session_id": session_id, "agent_id": agent_id}, "record"
    )


@pytest.fixture
def run_main(clock, marker_folder, mocker):
    def run(event, *arguments):
        stdin = io.StringIO(json.dumps({"session_id": "s1"} | event))
        mocker.patch.object(
            wait_for_reviewers, "sys", argv=["wait_for_reviewers.py", *arguments], stdin=stdin
        )
        wait_for_reviewers.main()

    return run


@pytest.fixture
def wait(run_main, capsys):
    def run(*agent_ids, seconds="1800"):
        tasks = [build_reviewer_task(agent_id) for agent_id in agent_ids]
        run_main({"background_tasks": tasks}, "wait", seconds)
        return json.loads(capsys.readouterr().out or "{}")

    return run


class TestMainRecord:
    def test_leaves_one_marker_for_each_reviewer_in_new_folder(self, record, marker_folder):
        """An id with a dot in it must not be cut short, or two reviewers could share a marker."""
        record("a1")
        record("a1.2")
        names = {marker.name for marker in marker_folder.iterdir()}
        assert names == {"s1.a1.finished", "s1.a1.2.finished"}

    def test_leaves_marker_when_old_markers_cannot_be_deleted(self, record, marker_folder, mocker):
        """Without its marker, the main reviewer would wait for this one until the time runs out."""
        mocker.patch.object(type(marker_folder), "iterdir", side_effect=OSError)
        with contextlib.suppress(OSError):
            record("a1")
        assert (marker_folder / "s1.a1.finished").exists()

    def test_prints_nothing(self, record, capsys):
        record("a1")
        assert capsys.readouterr().out == ""

    def test_renews_marker_of_reviewer_that_stops_again(self, record, add_marker, marker_folder):
        add_marker("s1.a1.finished", 3600)
        record("a1")
        assert (marker_folder / "s1.a1.finished").stat().st_mtime > START

    def test_deletes_timed_out_marker_only_of_reviewer_that_stops(
        self, record, add_marker, marker_folder
    ):
        add_marker("s1.a1.timed_out", 60)
        add_marker("s1.a2.timed_out", 60)
        add_marker("s2.a1.timed_out", 60)
        record("a1")
        names = {marker.name for marker in marker_folder.iterdir()}
        assert names == {"s1.a1.finished", "s1.a2.timed_out", "s2.a1.timed_out"}

    @pytest.mark.parametrize(
        ("name", "age", "kept"),
        [
            ("old.finished", 86_399, True),
            ("old.finished", 86_400, True),
            ("old.finished", 86_401, False),
            ("old.timed_out", 86_400, True),
            ("old.timed_out", 86_401, False),
        ],
        ids=[
            "just_under_a_day",
            "exactly_a_day",
            "just_over_a_day",
            "timed_out_exactly_a_day",
            "timed_out_just_over_a_day",
        ],
    )
    def test_deletes_only_markers_older_than_a_day(
        self, record, add_marker, marker_folder, name, age, kept
    ):
        add_marker(name, age)
        record("a1")
        assert (marker_folder / name).exists() is kept

    def test_deletes_every_old_marker(self, record, add_marker, marker_folder):
        for number in range(10):
            add_marker(f"old{number}.finished", 100_000)
            add_marker(f"recent{number}.finished", 0)
            add_marker(f"timed_out{number}.timed_out", 100_000)
        record("a1")
        assert len(list(marker_folder.iterdir())) == 11

    @pytest.mark.parametrize("method", ["stat", "unlink"])
    @pytest.mark.parametrize(
        "error", [FileNotFoundError, PermissionError], ids=["already_deleted", "being_deleted"]
    )
    def test_deletes_every_other_old_marker_when_one_raises_an_error(
        self, record, add_marker, marker_folder, mocker, method, error
    ):
        """Two reviewers that stop at the same moment both try to delete the same markers."""
        add_marker("old1.finished", 100_000)
        add_marker("old2.finished", 100_000)
        old = [marker_folder / "old1.finished", marker_folder / "old2.finished"]
        busy = mocker.Mock(**{"stat.return_value.st_mtime": 0, f"{method}.side_effect": error})
        mocker.patch.object(type(marker_folder), "iterdir", return_value=[old[0], busy, old[1]])
        record("a1")
        assert [marker.exists() for marker in old] == [False, False]


class TestMainWaitForNobody:
    @pytest.mark.parametrize(
        "event",
        [
            {},
            {"background_tasks": None},
            {"background_tasks": []},
            {"background_tasks": [SHELL_TASK]},
            {"background_tasks": [build_reviewer_task("a1", agent_type="Explore")]},
            {"background_tasks": [build_reviewer_task("a1", agent_type="code-reviewer")]},
            {"background_tasks": [build_reviewer_task("a1", status="completed")]},
            {"background_tasks": [build_reviewer_task("a1", status="failed")]},
            {"background_tasks": [{"id": "a1", "agent_type": "python-test-class-reviewer"}]},
        ],
        ids=[
            "no_task_list",
            "null_task_list",
            "no_tasks",
            "shell_command",
            "other_agent",
            "other_reviewer",
            "finished_reviewer",
            "failed_reviewer",
            "reviewer_without_status",
        ],
    )
    def test_prints_nothing_when_no_reviewer_is_running(self, run_main, capsys, event):
        run_main(event, "wait", "1800")
        assert capsys.readouterr().out == ""

    def test_does_not_sleep_when_no_reviewer_is_running(self, run_main, clock):
        tasks = [build_reviewer_task("a1", status="completed"), SHELL_TASK]
        run_main({"background_tasks": tasks}, "wait", "1800")
        assert clock.now == START


class TestMainWait:
    @pytest.mark.doc_example
    def test_blocks_with_ids_of_reviewers_that_have_finished(self, record, wait):
        record("a2")
        record("a1.2")
        reason = wait_for_reviewers.FINISHED.format(ids="a1.2, a2")
        assert wait("a1.2", "a2", "a3") == {"decision": "block", "reason": reason}

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        "instruction",
        ["echo ok", "start the next reviewer", "end your turn again"],
        ids=["receive_reports", "start_next", "wait_again"],
    )
    def test_reason_tells_main_reviewer_how_to_continue(self, record, wait, instruction):
        record("a1")
        assert instruction in wait("a1")["reason"]

    def test_does_not_sleep_when_a_reviewer_has_finished(self, record, wait, clock):
        record("a1")
        wait("a1", "a2")
        assert clock.now == START

    def test_blocks_when_last_reviewer_finished_and_is_no_longer_listed(self, record, wait):
        """The main reviewer would otherwise be able to stop without the last report."""
        record("a1")
        assert "have finished: a1." in wait()["reason"]

    def test_blocks_when_reviewer_finished_long_before_the_main_one_stopped(self, wait, add_marker):
        add_marker("s1.a1.finished", 3600)
        assert "have finished: a1." in wait("a2")["reason"]

    @pytest.mark.doc_example
    def test_waits_only_until_next_reviewer_finishes(self, record, wait, clock):
        clock.actions = {START + 3: lambda: record("a2"), START + 7: lambda: record("a1")}
        wait("a1", "a2")
        assert clock.now == START + 3

    def test_names_each_reviewer_only_once(self, record, wait, clock):
        clock.actions = {START + 3: lambda: record("a2"), START + 7: lambda: record("a1")}
        wait("a1", "a2")
        assert "have finished: a1." in wait("a1")["reason"]

    @pytest.mark.doc_example
    def test_waits_again_for_reviewer_that_was_woken_again(self, record, wait, clock):
        record("a1")
        wait("a1")
        clock.actions = {START + 5: lambda: record("a1")}
        wait("a1")
        assert clock.now == START + 5

    def test_waits_only_for_reviewer_when_other_task_is_running(self, record, run_main, clock):
        clock.actions = {START + 3: lambda: record("a1")}
        run_main({"background_tasks": [SHELL_TASK, build_reviewer_task("a1")]}, "wait", "1800")
        assert clock.now == START + 3

    def test_does_not_name_reviewer_of_another_session(self, record, wait, clock):
        """Two reviews can run at once, and each main reviewer must get only its own."""
        record("b1", "s2")
        clock.actions = {START + 3: lambda: record("a1")}
        assert "have finished: a1." in wait("a1")["reason"]

    def test_leaves_marker_of_another_session(self, record, wait, marker_folder):
        record("a1")
        record("b1", "s12")
        wait("a1")
        assert [marker.name for marker in marker_folder.iterdir()] == ["s12.b1.finished"]

    def test_waits_until_marker_can_be_deleted(self, record, wait, marker_folder, clock, mocker):
        """Windows can't delete a marker that the finished reviewer is still writing."""
        record("a1")
        mocker.patch.object(type(marker_folder), "unlink", side_effect=[PermissionError, None])
        wait("a1")
        assert clock.now == START + 1


class TestMainTimeOut:
    @pytest.mark.doc_example
    def test_blocks_with_message_that_time_ran_out(self, wait):
        reason = wait_for_reviewers.TIMED_OUT.format(ids="a1")
        assert wait("a1") == {"decision": "block", "reason": reason}

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        "instruction",
        ["echo ok", "carry on", "say in your report which classes were not fully reviewed"],
        ids=["receive_reports", "carry_on", "report_classes"],
    )
    def test_reason_tells_main_reviewer_how_to_continue(self, wait, instruction):
        assert instruction in wait("a1")["reason"]

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("finishes_after", "message"),
        [(1799, "have finished"), (1800, "have finished"), (1801, "did not finish in time")],
        ids=["just_under", "exactly", "just_over"],
    )
    def test_gives_up_only_after_30_minutes(self, record, wait, clock, finishes_after, message):
        clock.actions = {START + finishes_after: lambda: record("a1")}
        assert message in wait("a1")["reason"]

    @pytest.mark.parametrize(
        ("seconds", "waited"),
        [("0", 0), ("5", 5), ("0.5", 1)],
        ids=["no_time", "whole_seconds", "fraction"],
    )
    def test_stops_at_first_check_after_time_runs_out(self, wait, clock, seconds, waited):
        wait("a1", seconds=seconds)
        assert clock.now - START == waited

    def test_names_every_running_reviewer_in_order(self, wait):
        assert ": a, b, c, d, e, f, g, h, i, j." in wait(*"jihgfedcba", seconds="5")["reason"]

    @pytest.mark.doc_example
    def test_does_not_wait_again_for_reviewers_that_timed_out(self, wait):
        wait("a1", "a2", seconds="5")
        assert wait("a1", "a2") == {}

    def test_waits_for_other_reviewer_after_one_timed_out(self, record, wait, clock):
        wait("a1", seconds="5")
        clock.actions = {START + 8: lambda: record("a2")}
        wait("a1", "a2")
        assert clock.now == START + 8

    def test_blocks_when_reviewer_that_timed_out_finishes_later(self, record, wait):
        wait("a1", seconds="5")
        record("a1")
        assert "have finished: a1." in wait()["reason"]

    @pytest.mark.doc_example
    def test_waits_again_for_reviewer_that_timed_out_finished_and_was_woken_again(
        self, record, wait, clock
    ):
        wait("a1", seconds="5")
        record("a1")
        wait("a1")
        clock.actions = {START + 8: lambda: record("a1")}
        wait("a1")
        assert clock.now == START + 8


class TestMainScript:
    @pytest.fixture
    def run_hook(self, tmp_path):
        temp_folder = {name: str(tmp_path) for name in ("TEMP", "TMP", "TMPDIR")}
        return lambda event, *arguments: run_script(
            wait_for_reviewers.__file__,
            {"session_id": "s1"} | event,
            *arguments,
            env=os.environ | temp_folder,
        )

    def test_leaves_marker_in_system_temp_folder_when_recording(self, run_hook, tmp_path):
        run_hook({"agent_id": "a1"}, "record")
        assert (tmp_path / "claude_reviewer_markers" / "s1.a1.finished").exists()

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("recorded", "message"),
        [("s1", "have finished: a1."), ("s2", "won't be waited for")],
        ids=["finished", "timed_out"],
    )
    def test_prints_reason_for_outcome_when_waiting(self, run_hook, recorded, message):
        run_hook({"session_id": recorded, "agent_id": "a1"}, "record")
        result = run_hook({"background_tasks": [build_reviewer_task("a1")]}, "wait", "0")
        assert message in json.loads(result.stdout)["reason"]

    @pytest.mark.parametrize(
        ("event", "arguments"),
        [
            ({"agent_id": "a1"}, ["record"]),
            ({"agent_id": "a1", "last_assistant_message": "“café”"}, ["record"]),
            ({"background_tasks": []}, ["wait", "0"]),
            ({"background_tasks": [build_reviewer_task("a1")]}, ["wait", "0"]),
        ],
        ids=["record", "accents_and_curly_quotes", "wait_for_nobody", "time_out"],
    )
    def test_exits_with_code_0(self, run_hook, event, arguments):
        """Claude Code reads the decision to block only when the exit code is 0."""
        assert run_hook(event, *arguments).returncode == 0

    def test_exits_with_code_0_when_reviewer_has_finished(self, run_hook):
        run_hook({"agent_id": "a1"}, "record")
        result = run_hook({"background_tasks": [build_reviewer_task("a1")]}, "wait", "0")
        assert result.returncode == 0
