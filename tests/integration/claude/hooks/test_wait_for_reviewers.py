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
        os.utime(marker_folder / name, (START - age, START - age))

    return add


@pytest.fixture
def clock(mocker):
    return mocker.patch.object(wait_for_reviewers, "time", ScheduledClock())


@pytest.fixture
def marker_folder(mocker, tmp_path):
    return mocker.patch.object(wait_for_reviewers, "MARKER_FOLDER", tmp_path / "markers")


@pytest.fixture
def record(run_main):
    return lambda agent_id: run_main({"agent_id": agent_id}, "record")


@pytest.fixture
def run_main(clock, marker_folder, mocker):
    def run(event, *arguments):
        stdin = io.StringIO(json.dumps(event))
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
    def test_leaves_marker_in_new_folder(self, record, marker_folder):
        record("a1")
        assert [marker.name for marker in marker_folder.iterdir()] == ["a1.finished"]

    def test_leaves_one_marker_for_each_reviewer(self, record, marker_folder):
        record("a1")
        record("a2")
        assert {marker.name for marker in marker_folder.iterdir()} == {"a1.finished", "a2.finished"}

    def test_leaves_marker_when_old_markers_cannot_be_deleted(self, record, marker_folder, mocker):
        """Without its marker, the main reviewer would wait for this one until the time runs out."""
        mocker.patch.object(type(marker_folder), "iterdir", side_effect=OSError)
        with contextlib.suppress(OSError):
            record("a1")
        assert (marker_folder / "a1.finished").exists()

    def test_prints_nothing(self, record, capsys):
        record("a1")
        assert capsys.readouterr().out == ""

    def test_renews_marker_of_reviewer_that_stops_again(self, record, add_marker, marker_folder):
        add_marker("a1.finished", 3600)
        record("a1")
        assert (marker_folder / "a1.finished").stat().st_mtime > START

    @pytest.mark.parametrize(
        ("name", "age", "kept"),
        [
            ("old.finished", 86_399, True),
            ("old.finished", 86_400, True),
            ("old.finished", 86_401, False),
            ("old.timed_out", 86_401, False),
        ],
        ids=["just_under_a_day", "exactly_a_day", "just_over_a_day", "timed_out"],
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

    def test_deletes_next_old_marker_when_one_is_already_gone(
        self, record, add_marker, marker_folder, mocker
    ):
        """Two reviewers that stop at the same moment both try to delete the same markers."""
        add_marker("old.finished", 100_000)
        markers = [marker_folder / "gone.finished", marker_folder / "old.finished"]
        mocker.patch.object(type(marker_folder), "iterdir", return_value=markers)
        record("a1")
        assert not (marker_folder / "old.finished").exists()

    def test_leaves_marker_when_an_old_one_is_being_deleted(
        self, record, add_marker, marker_folder, mocker
    ):
        """Windows reports a file that another process is deleting as a permission error."""
        add_marker("old.finished", 100_000)
        mocker.patch.object(type(marker_folder), "unlink", side_effect=PermissionError)
        record("a1")
        assert (marker_folder / "a1.finished").exists()


class TestMainWaitForNobody:
    @pytest.mark.parametrize(
        "event",
        [
            {},
            {"background_tasks": None},
            {"background_tasks": []},
            {"background_tasks": [SHELL_TASK]},
            {"background_tasks": [build_reviewer_task("a1", agent_type="Explore")]},
            {"background_tasks": [build_reviewer_task("a1", status="completed")]},
            {"background_tasks": [build_reviewer_task("a1", status="failed")]},
            {"background_tasks": [{"id": "a1", "agent_type": "test-class-reviewer"}]},
        ],
        ids=[
            "no_task_list",
            "null_task_list",
            "no_tasks",
            "shell_command",
            "other_agent",
            "finished_reviewer",
            "failed_reviewer",
            "reviewer_without_status",
        ],
    )
    def test_prints_nothing_when_no_reviewer_is_running(self, run_main, capsys, event):
        run_main(event, "wait", "1800")
        assert capsys.readouterr().out == ""


class TestMainWait:
    @pytest.mark.doc_example
    def test_blocks_with_message_to_read_reports_when_reviewer_has_finished(self, record, wait):
        record("a1")
        assert wait("a1") == {"decision": "block", "reason": wait_for_reviewers.REPORTED}

    def test_does_not_sleep_when_every_reviewer_has_finished(self, record, wait, clock):
        record("a1")
        record("a2")
        wait("a1", "a2")
        assert clock.now == START

    @pytest.mark.doc_example
    def test_waits_until_last_reviewer_finishes(self, record, wait, clock):
        clock.actions = {START + 3: lambda: record("a2"), START + 7: lambda: record("a1")}
        wait("a1", "a2")
        assert clock.now == START + 7

    def test_waits_only_for_reviewer_when_other_task_is_running(self, record, run_main, clock):
        clock.actions = {START + 3: lambda: record("a1")}
        run_main({"background_tasks": [SHELL_TASK, build_reviewer_task("a1")]}, "wait", "1800")
        assert clock.now == START + 3

    @pytest.mark.parametrize(
        ("age", "waited"),
        [(9, 0), (10, 0), (11, 5)],
        ids=["9_seconds", "10_seconds", "11_seconds"],
    )
    def test_waits_again_for_reviewer_only_when_its_marker_is_over_10_seconds_old(
        self, record, wait, add_marker, clock, age, waited
    ):
        """An older marker is from before the reviewer was woken again."""
        add_marker("a1.finished", age)
        clock.actions = {START + 5: lambda: record("a1")}
        wait("a1")
        assert clock.now - START == waited


class TestMainTimeOut:
    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("finishes_after", "message"),
        [
            (1799, "Every reviewer you were waiting for has finished"),
            (1800, "Every reviewer you were waiting for has finished"),
            (1801, "did not finish in time"),
        ],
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

    @pytest.mark.parametrize(
        ("agent_ids", "expected"),
        [("ab", ": b."), ("abcdefghijkl", ": b, c, d, e, f, g, h, i, j, k, l.")],
        ids=["one", "many"],
    )
    def test_names_only_unfinished_reviewers_in_order(self, record, wait, agent_ids, expected):
        record("a")
        assert expected in wait(*agent_ids, seconds="5")["reason"]

    def test_does_not_wait_again_for_reviewers_that_timed_out(self, wait):
        wait("a1", "a2", seconds="5")
        assert wait("a1", "a2") == {}

    def test_waits_again_for_reviewer_that_finished_before_another_timed_out(
        self, record, wait, add_marker, clock
    ):
        record("a1")
        wait("a1", "a2", seconds="5")
        add_marker("a1.finished", 60)
        clock.actions = {clock.now + 3: lambda: record("a1")}
        wait("a1", "a2")
        assert clock.now == START + 8


class TestMainScript:
    @pytest.fixture
    def run_hook(self, tmp_path):
        temp_folder = {name: str(tmp_path) for name in ("TEMP", "TMP", "TMPDIR")}
        return lambda event, *arguments: run_script(
            wait_for_reviewers.__file__, event, *arguments, env=os.environ | temp_folder
        )

    def test_leaves_marker_in_system_temp_folder_when_recording(self, run_hook, tmp_path):
        run_hook({"agent_id": "a1"}, "record")
        assert (tmp_path / "claude_reviewer_markers" / "a1.finished").exists()

    @pytest.mark.parametrize(
        ("recorded", "message"),
        [("a1", "Every reviewer you were waiting for has finished"), ("a2", "won't be waited for")],
        ids=["finished", "timed_out"],
    )
    def test_prints_reason_for_outcome_when_waiting(self, run_hook, recorded, message):
        run_hook({"agent_id": recorded}, "record")
        result = run_hook({"background_tasks": [build_reviewer_task("a1")]}, "wait", "0")
        assert message in json.loads(result.stdout)["reason"]

    @pytest.mark.parametrize(
        ("event", "arguments"),
        [
            ({"agent_id": "a1"}, ["record"]),
            ({"background_tasks": []}, ["wait", "0"]),
            ({"background_tasks": [build_reviewer_task("a1")]}, ["wait", "0"]),
        ],
        ids=["record", "wait_for_nobody", "time_out"],
    )
    def test_exits_with_code_0(self, run_hook, event, arguments):
        """Claude Code reads the decision to block only when the exit code is 0."""
        assert run_hook(event, *arguments).returncode == 0
