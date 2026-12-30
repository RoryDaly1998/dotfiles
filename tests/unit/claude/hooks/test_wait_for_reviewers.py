import contextlib
import tempfile
from pathlib import Path, PurePath
from unittest.mock import Mock

import pytest

from claude.hooks import wait_for_reviewers
from tests.helpers import SHELL_TASK, START, FakeClock, build_reviewer_task
from tests.unit.claude.hooks.helpers import build_marker

pytestmark = pytest.mark.unit


@pytest.fixture
def clock(mocker):
    return mocker.patch.object(wait_for_reviewers, "time", FakeClock())


@pytest.fixture
def get_marker(mocker):
    return mocker.patch.object(wait_for_reviewers, "_marker")


@pytest.fixture
def marker_folder(mocker):
    return mocker.patch.object(wait_for_reviewers, "MARKER_FOLDER")


class TestMain:
    @pytest.fixture(autouse=True)
    def json(self, marker_folder, mocker):
        json = mocker.patch.object(wait_for_reviewers, "json")
        json.load.return_value = {"agent_id": "a1"}
        return json

    @pytest.fixture
    def delete_old_markers(self, mocker):
        return mocker.patch.object(wait_for_reviewers, "_delete_old_markers")

    @pytest.fixture
    def running_reviewers(self, mocker):
        return mocker.patch.object(wait_for_reviewers, "_running_reviewers")

    @pytest.fixture
    def wait(self, mocker):
        return mocker.patch.object(wait_for_reviewers, "_wait_for_reviewers", return_value=None)

    @pytest.fixture
    def record_mode(self, delete_old_markers, get_marker, mocker):
        mocker.patch.object(wait_for_reviewers, "sys", argv=["hook", "record"])

    @pytest.fixture
    def wait_mode(self, running_reviewers, wait, mocker):
        mocker.patch.object(wait_for_reviewers, "sys", argv=["hook", "wait", "1800"])

    @pytest.mark.usefixtures("record_mode")
    def test_calls_json_load_with_stdin(self, json):
        wait_for_reviewers.main()
        json.load.assert_called_once_with(wait_for_reviewers.sys.stdin)

    @pytest.mark.usefixtures("record_mode")
    def test_propagates_error_from_json_load(self, json):
        json.load.side_effect = ValueError("not JSON")
        with pytest.raises(ValueError, match="not JSON"):
            wait_for_reviewers.main()

    @pytest.mark.parametrize("mode", ["record_mode", "wait_mode"], ids=["record", "wait"])
    def test_calls_mkdir_with_exist_ok(self, marker_folder, request, mode):
        request.getfixturevalue(mode)
        wait_for_reviewers.main()
        marker_folder.mkdir.assert_called_once_with(exist_ok=True)

    @pytest.mark.usefixtures("record_mode")
    def test_touches_marker_before_deleting_old_markers(self, delete_old_markers, get_marker):
        """A failure while deleting must not lose the marker the main reviewer is waiting for."""
        delete_old_markers.side_effect = PermissionError
        with contextlib.suppress(PermissionError):
            wait_for_reviewers.main()
        get_marker.return_value.touch.assert_called_once_with()

    @pytest.mark.usefixtures("record_mode")
    def test_calls_delete_old_markers_when_recording(self, delete_old_markers):
        wait_for_reviewers.main()
        delete_old_markers.assert_called_once_with()

    @pytest.mark.usefixtures("record_mode")
    def test_calls_marker_with_agent_id_and_finished_when_recording(self, get_marker):
        wait_for_reviewers.main()
        get_marker.assert_called_once_with("a1", "finished")

    @pytest.mark.usefixtures("record_mode")
    def test_touches_marker_when_recording(self, get_marker):
        wait_for_reviewers.main()
        get_marker.return_value.touch.assert_called_once_with()

    @pytest.mark.usefixtures("wait_mode")
    def test_calls_running_reviewers_with_event_when_waiting(self, json, running_reviewers):
        wait_for_reviewers.main()
        running_reviewers.assert_called_once_with(json.load.return_value)

    @pytest.mark.parametrize(
        ("argument", "seconds"),
        [("0", 0), ("1800", 1800), ("0.5", 0.5)],
        ids=["zero", "whole_number", "fraction"],
    )
    @pytest.mark.usefixtures("wait_mode")
    def test_calls_wait_for_reviewers_with_ids_and_seconds_when_waiting(
        self, running_reviewers, wait, mocker, argument, seconds
    ):
        mocker.patch.object(wait_for_reviewers.sys, "argv", ["hook", "wait", argument])
        wait_for_reviewers.main()
        wait.assert_called_once_with(running_reviewers.return_value, seconds)

    @pytest.mark.usefixtures("wait_mode")
    def test_calls_json_dumps_with_block_decision_and_message(self, json, wait):
        wait.return_value = "Carry on"
        wait_for_reviewers.main()
        json.dumps.assert_called_once_with({"decision": "block", "reason": "Carry on"})

    @pytest.mark.usefixtures("wait_mode")
    def test_prints_result_of_json_dumps_when_there_is_a_message(self, json, wait, capsys):
        json.dumps.return_value = "block decision"
        wait.return_value = "Carry on"
        wait_for_reviewers.main()
        assert capsys.readouterr().out == "block decision\n"

    @pytest.mark.parametrize("mode", ["record_mode", "wait_mode"], ids=["record", "wait"])
    def test_prints_nothing_when_there_is_no_message(self, request, capsys, mode):
        request.getfixturevalue(mode)
        wait_for_reviewers.main()
        assert capsys.readouterr().out == ""


class TestDeleteOldMarkers:
    @pytest.mark.parametrize(
        ("ages", "deleted"),
        [
            ([], []),
            ([86_399], [False]),
            ([86_400], [False]),
            ([86_401], [True]),
            ([86_401, 0, 200_000], [True, False, True]),
        ],
        ids=["no_markers", "just_under_a_day", "exactly_a_day", "just_over_a_day", "several"],
    )
    @pytest.mark.usefixtures("clock")
    def test_unlinks_only_markers_older_than_a_day(self, marker_folder, ages, deleted):
        markers = [build_marker(START - age) for age in ages]
        marker_folder.iterdir.return_value = markers
        wait_for_reviewers._delete_old_markers()
        assert [marker.unlink.called for marker in markers] == deleted

    @pytest.mark.parametrize("error", [FileNotFoundError, PermissionError])
    @pytest.mark.parametrize("method", ["stat", "unlink"])
    @pytest.mark.usefixtures("clock")
    def test_unlinks_next_marker_when_one_is_being_deleted(self, marker_folder, method, error):
        """Windows reports a file that another process is deleting as a permission error."""
        gone, old = build_marker(0), build_marker(0)
        getattr(gone, method).side_effect = error
        marker_folder.iterdir.return_value = [gone, old]
        wait_for_reviewers._delete_old_markers()
        old.unlink.assert_called_once_with()


class TestHasFinished:
    def test_calls_marker_with_agent_id_and_finished(self, get_marker):
        get_marker.return_value = build_marker(START)
        wait_for_reviewers._has_finished("a1", START)
        get_marker.assert_called_once_with("a1", "finished")

    def test_returns_false_when_marker_does_not_exist(self, get_marker):
        get_marker.return_value.exists.return_value = False
        get_marker.return_value.stat.side_effect = FileNotFoundError
        assert wait_for_reviewers._has_finished("a1", START) is False

    @pytest.mark.parametrize(
        ("offset", "expected"),
        [(-11, False), (-10, True), (-9, True), (60, True)],
        ids=["11_seconds_before", "10_seconds_before", "9_seconds_before", "after"],
    )
    def test_returns_whether_marker_is_recent_or_newer_than_the_wait(
        self, get_marker, offset, expected
    ):
        get_marker.return_value = build_marker(START + offset)
        assert wait_for_reviewers._has_finished("a1", START) is expected


class TestMarker:
    @pytest.mark.parametrize("state", ["finished", "timed_out"])
    def test_returns_path_in_marker_folder_named_after_agent_and_state(self, mocker, state):
        mocker.patch.object(wait_for_reviewers, "MARKER_FOLDER", PurePath("markers"))
        assert wait_for_reviewers._marker("a1", state) == PurePath("markers", f"a1.{state}")

    def test_returns_path_in_folder_in_system_temp_folder(self):
        marker = wait_for_reviewers._marker("a1", "finished")
        assert marker.parent == Path(tempfile.gettempdir(), "claude_reviewer_markers")


class TestRunningReviewers:
    @pytest.fixture(autouse=True)
    def timed_out(self, get_marker):
        timed_out = set()
        get_marker.side_effect = lambda agent_id, state: Mock(
            exists=lambda: agent_id in timed_out and state == "timed_out"
        )
        return timed_out

    @pytest.mark.parametrize(
        ("event", "expected"),
        [
            ({}, set()),
            ({"background_tasks": None}, set()),
            ({"background_tasks": []}, set()),
            ({"background_tasks": [build_reviewer_task("a1")]}, {"a1"}),
            (
                {"background_tasks": [build_reviewer_task("a1"), build_reviewer_task("a2")]},
                {"a1", "a2"},
            ),
            ({"background_tasks": [SHELL_TASK]}, set()),
            ({"background_tasks": [build_reviewer_task("a1", agent_type="Explore")]}, set()),
            ({"background_tasks": [build_reviewer_task("a1", status="completed")]}, set()),
            (
                {"background_tasks": [{"id": "a1", "agent_type": "test-class-reviewer"}]},
                set(),
            ),
            ({"background_tasks": [SHELL_TASK, build_reviewer_task("a1")]}, {"a1"}),
        ],
        ids=[
            "no_task_list",
            "null_task_list",
            "no_tasks",
            "one_reviewer",
            "several_reviewers",
            "task_without_agent_type",
            "other_agent_type",
            "finished_reviewer",
            "reviewer_without_status",
            "reviewer_after_other_task",
        ],
    )
    def test_returns_ids_of_reviewers_still_running(self, event, expected):
        assert wait_for_reviewers._running_reviewers(event) == expected

    def test_leaves_out_reviewers_with_timed_out_marker(self, timed_out):
        timed_out.add("a1")
        tasks = [build_reviewer_task("a1"), build_reviewer_task("a2")]
        assert wait_for_reviewers._running_reviewers({"background_tasks": tasks}) == {"a2"}


class TestWaitForReviewers:
    @pytest.fixture
    def finish_times(self):
        return {}

    @pytest.fixture(autouse=True)
    def has_finished(self, clock, finish_times, mocker):
        return mocker.patch.object(
            wait_for_reviewers,
            "_has_finished",
            side_effect=lambda agent_id, since: clock.now >= finish_times.get(agent_id, 10**10),
        )

    @pytest.fixture(autouse=True)
    def markers(self, get_marker):
        markers = {}
        get_marker.side_effect = lambda *key: markers.setdefault(key, Mock())
        return markers

    def test_returns_none_when_there_are_no_reviewers(self):
        assert wait_for_reviewers._wait_for_reviewers(set(), 5) is None

    def test_calls_has_finished_with_start_of_wait_every_time(self, has_finished):
        wait_for_reviewers._wait_for_reviewers({"a1"}, 2)
        assert [call.args for call in has_finished.call_args_list] == [("a1", START)] * 3

    def test_does_not_call_has_finished_again_for_finished_reviewer(
        self, finish_times, has_finished
    ):
        finish_times.update(a1=START, a2=START + 2)
        wait_for_reviewers._wait_for_reviewers({"a1", "a2"}, 5)
        assert [call.args[0] for call in has_finished.call_args_list].count("a1") == 1

    @pytest.mark.parametrize(
        ("max_seconds", "waited"),
        [(0, 0), (5, 5), (0.5, 1)],
        ids=["no_time", "whole_seconds", "fraction"],
    )
    def test_stops_at_first_check_after_time_runs_out(self, clock, max_seconds, waited):
        wait_for_reviewers._wait_for_reviewers({"a1"}, max_seconds)
        assert clock.now - START == waited

    def test_touches_timed_out_marker_only_for_unfinished_reviewers(self, finish_times, markers):
        finish_times.update(a1=START + 1)
        wait_for_reviewers._wait_for_reviewers({"a1", "a2", "a3"}, 5)
        touched = {key for key, marker in markers.items() if marker.touch.called}
        assert touched == {("a2", "timed_out"), ("a3", "timed_out")}

    @pytest.mark.parametrize(
        ("agent_ids", "expected"),
        [
            ({"a1", "a2"}, "a2"),
            (set("abcdefghijkl"), "a, b, c, d, e, f, g, h, i, j, k, l"),
        ],
        ids=["one_of_two", "many"],
    )
    def test_returns_message_with_unfinished_reviewers_in_order_when_time_runs_out(
        self, finish_times, agent_ids, expected
    ):
        finish_times.update(a1=START + 1)
        result = wait_for_reviewers._wait_for_reviewers(agent_ids, 5)
        assert f"won't be waited for again: {expected}." in str(result)

    def test_sleeps_one_second_between_checks(self, clock, finish_times, mocker):
        finish_times.update(a1=START + 3)
        sleep = mocker.spy(clock, "sleep")
        wait_for_reviewers._wait_for_reviewers({"a1"}, 5)
        assert [call.args for call in sleep.call_args_list] == [(1,)] * 3

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        "finish_after",
        [{"a1": 0}, {"a1": 4}, {"a1": 5}, {"a1": 0, "a2": 2, "a3": 3}],
        ids=["already_finished", "before_the_limit", "exactly_on_the_limit", "one_after_another"],
    )
    def test_returns_reported_message_when_every_reviewer_finishes(
        self, finish_times, finish_after
    ):
        finish_times.update({name: START + after for name, after in finish_after.items()})
        result = wait_for_reviewers._wait_for_reviewers(set(finish_after), 5)
        assert result == wait_for_reviewers.REPORTED
