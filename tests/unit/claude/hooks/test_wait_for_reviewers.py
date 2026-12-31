import tempfile
from pathlib import Path
from unittest.mock import call

import pytest

from claude.hooks import wait_for_reviewers
from claude.hooks.wait_for_reviewers import MARKER_FOLDER
from tests.helpers import SHELL_TASK, START, FakeClock, build_reviewer_task


@pytest.fixture
def clock(mocker):
    return mocker.patch.object(wait_for_reviewers, "time", FakeClock())


@pytest.fixture
def finished_markers(mocker):
    return mocker.patch.object(wait_for_reviewers, "_finished_markers", return_value=[])


@pytest.fixture
def marker_folder(mocker, tmp_path):
    return mocker.patch.object(wait_for_reviewers, "MARKER_FOLDER", tmp_path / "markers")


class TestMain:
    @pytest.fixture(autouse=True)
    def json(self, marker_folder, mocker):
        return mocker.patch.object(wait_for_reviewers, "json")

    @pytest.fixture
    def is_running(self, mocker):
        return mocker.patch.object(wait_for_reviewers, "_is_reviewer_running")

    @pytest.fixture
    def wait(self, mocker):
        return mocker.patch.object(wait_for_reviewers, "_wait_for_reviewer", return_value=None)

    @pytest.fixture
    def record_mode(self, json, mocker):
        json.load.return_value = {"session_id": "s1", "agent_id": "a1"}
        mocker.patch.object(wait_for_reviewers, "sys", argv=["hook", "record"])

    @pytest.fixture
    def wait_mode(self, json, is_running, wait, mocker):
        json.load.return_value = {"session_id": "s1"}
        mocker.patch.object(wait_for_reviewers, "sys", argv=["hook", "wait", "540"])

    @pytest.mark.usefixtures("record_mode")
    def test_calls_json_load_with_stdin(self, json):
        wait_for_reviewers.main()
        json.load.assert_called_once_with(wait_for_reviewers.sys.stdin)

    @pytest.mark.usefixtures("record_mode")
    def test_propagates_error_from_json_load(self, json):
        json.load.side_effect = ValueError("not JSON")
        with pytest.raises(ValueError, match="not JSON"):
            wait_for_reviewers.main()

    def test_marker_folder_is_in_system_temp_folder(self):
        assert MARKER_FOLDER == Path(tempfile.gettempdir(), "claude_reviewer_markers")

    @pytest.mark.parametrize(
        ("agent_id", "earlier", "expected"),
        [
            pytest.param("a1", [], ["s1.a1.finished"], id="new_folder"),
            pytest.param(" Agent.2 ", [], ["s1. Agent.2 .finished"], id="capital_dot_and_spaces"),
            pytest.param(
                "a1",
                ["s1.a2.finished"],
                ["s1.a1.finished", "s1.a2.finished"],
                id="beside_another_marker",
            ),
            pytest.param("a1", ["s1.a1.finished"], ["s1.a1.finished"], id="same_marker_again"),
        ],
    )
    @pytest.mark.usefixtures("record_mode")
    def test_leaves_marker_named_after_session_and_agent_when_recording(
        self, json, marker_folder, agent_id, earlier, expected
    ):
        json.load.return_value["agent_id"] = agent_id
        for name in earlier:
            marker_folder.mkdir(exist_ok=True)
            (marker_folder / name).touch()
        wait_for_reviewers.main()
        assert sorted(marker.name for marker in marker_folder.iterdir()) == expected

    @pytest.mark.parametrize("method", ["mkdir", "touch"])
    @pytest.mark.usefixtures("record_mode")
    def test_propagates_error_from_mkdir_and_touch(self, marker_folder, mocker, method):
        """A hidden failure would leave the main reviewer without this reviewer's report."""
        mocker.patch.object(type(marker_folder), method, side_effect=OSError("disk full"))
        with pytest.raises(OSError, match="disk full"):
            wait_for_reviewers.main()

    @pytest.mark.parametrize(
        "mode", [pytest.param("record_mode", id="record"), pytest.param("wait_mode", id="wait")]
    )
    def test_prints_nothing_when_there_is_no_message(self, request, capsys, mode):
        request.getfixturevalue(mode)
        wait_for_reviewers.main()
        assert capsys.readouterr().out == ""

    @pytest.mark.usefixtures("wait_mode")
    def test_calls_is_reviewer_running_with_event_when_waiting(self, json, is_running):
        wait_for_reviewers.main()
        is_running.assert_called_once_with(json.load.return_value)

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        "details",
        [
            pytest.param({}, id="without_agent_id"),
            pytest.param({"agent_id": "a1"}, id="with_agent_id"),
        ],
    )
    @pytest.mark.usefixtures("wait_mode")
    def test_calls_wait_for_reviewer_once_the_folder_is_there_and_empty(
        self, json, marker_folder, wait, details
    ):
        """The main reviewer has an agent id only as a subagent, and must never be recorded."""
        json.load.return_value.update(details)
        found = []
        wait.side_effect = lambda *_: found.append(list(marker_folder.iterdir()))
        wait_for_reviewers.main()
        assert found == [[]]

    @pytest.mark.parametrize(
        ("argument", "seconds"),
        [
            pytest.param("0", 0, id="zero"),
            pytest.param("0.5", 0.5, id="fraction"),
            pytest.param("540", 540, id="whole_number", marks=pytest.mark.doc_example),
        ],
    )
    @pytest.mark.usefixtures("wait_mode")
    def test_calls_wait_for_reviewer_with_session_running_and_seconds(
        self, is_running, wait, mocker, argument, seconds
    ):
        mocker.patch.object(wait_for_reviewers.sys, "argv", ["hook", "wait", argument])
        wait_for_reviewers.main()
        wait.assert_called_once_with("s1", is_running.return_value, seconds)

    @pytest.mark.parametrize("name", ["_is_reviewer_running", "_wait_for_reviewer"])
    @pytest.mark.usefixtures("wait_mode")
    def test_propagates_error_from_the_functions_it_calls(self, mocker, name):
        """A hidden failure would look as if no reviewer were left to wait for."""
        mocker.patch.object(wait_for_reviewers, name, side_effect=OSError("disk full"))
        with pytest.raises(OSError, match="disk full"):
            wait_for_reviewers.main()

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        "details",
        [
            pytest.param({}, id="first_stop"),
            pytest.param({"agent_id": "a1", "stop_hook_active": True}, id="later_stop_as_subagent"),
        ],
    )
    @pytest.mark.usefixtures("wait_mode")
    def test_calls_json_dumps_with_block_decision_and_message(self, json, wait, details):
        """The main reviewer must be held every time it stops, not only the first."""
        json.load.return_value.update(details)
        wait.return_value = "Carry on"
        wait_for_reviewers.main()
        json.dumps.assert_called_once_with({"decision": "block", "reason": "Carry on"})

    @pytest.mark.doc_example
    @pytest.mark.usefixtures("wait_mode")
    def test_prints_result_of_json_dumps_when_there_is_a_message(self, json, wait, capsys):
        json.dumps.return_value = "block decision"
        wait.return_value = "Carry on"
        wait_for_reviewers.main()
        assert capsys.readouterr().out == "block decision\n"


class TestFinishedMarkers:
    @pytest.mark.parametrize(
        ("names", "expected"),
        [
            pytest.param([], [], id="none"),
            pytest.param(["s1.a1.finished"], ["s1.a1.finished"], id="one"),
            pytest.param(["s1.a1.2.finished"], ["s1.a1.2.finished"], id="id_with_dot"),
            pytest.param(["s1.a1.timed_out", "s1.a2.finished.old"], [], id="other_files"),
            pytest.param(
                ["s2.a1.finished", "s12.a1.finished", "2s1.a1.finished"], [], id="other_sessions"
            ),
        ],
    )
    def test_returns_only_finished_markers_of_the_session(self, marker_folder, names, expected):
        marker_folder.mkdir()
        for name in names:
            (marker_folder / name).touch()
        markers = wait_for_reviewers._finished_markers("s1")
        assert markers == [marker_folder / name for name in expected]

    def test_returns_markers_in_order_when_glob_finds_them_out_of_order(
        self, marker_folder, mocker
    ):
        """Windows lists files in order by itself, which would hide a missing sort."""
        first, second = marker_folder / "s1.a1.finished", marker_folder / "s1.a2.finished"
        mocker.patch.object(type(marker_folder), "glob", return_value=[second, first])
        assert wait_for_reviewers._finished_markers("s1") == [first, second]


class TestIsReviewerRunning:
    @pytest.mark.parametrize(
        ("event", "expected"),
        [
            pytest.param({}, False, id="no_task_list"),
            pytest.param({"background_tasks": None}, False, id="null_task_list"),
            pytest.param({"background_tasks": []}, False, id="no_tasks"),
            pytest.param({"background_tasks": [SHELL_TASK]}, False, id="shell_command"),
            pytest.param(
                {"background_tasks": [build_reviewer_task("a1")]}, True, id="one_reviewer"
            ),
            pytest.param(
                {"background_tasks": [build_reviewer_task("a1"), build_reviewer_task("a2")]},
                True,
                id="several_reviewers",
            ),
            pytest.param(
                {"background_tasks": [build_reviewer_task("a1", agent_type="Explore")]},
                False,
                id="other_agent_type",
            ),
            pytest.param(
                {
                    "background_tasks": [
                        build_reviewer_task("a1", agent_type="my-python-test-class-reviewer")
                    ]
                },
                False,
                id="agent_type_with_prefix",
            ),
            pytest.param(
                {
                    "background_tasks": [
                        build_reviewer_task("a1", agent_type="python-test-class-reviewer-2")
                    ]
                },
                False,
                id="agent_type_with_suffix",
            ),
            pytest.param(
                {"background_tasks": [build_reviewer_task("a1", status="completed")]},
                False,
                id="finished_reviewer",
            ),
            pytest.param(
                {"background_tasks": [build_reviewer_task("a1", status="failed")]},
                False,
                id="failed_reviewer",
            ),
            pytest.param(
                {"background_tasks": [{"id": "a1", "agent_type": "python-test-class-reviewer"}]},
                False,
                id="reviewer_without_status",
            ),
            pytest.param(
                {
                    "background_tasks": [
                        SHELL_TASK,
                        build_reviewer_task("a1", status="completed"),
                        build_reviewer_task("a2"),
                    ]
                },
                True,
                id="reviewer_after_other_tasks",
            ),
            pytest.param(
                {
                    "background_tasks": [
                        build_reviewer_task("a1", agent_type="Explore"),
                        build_reviewer_task("a2", status="completed"),
                    ]
                },
                False,
                id="other_agent_beside_finished_reviewer",
            ),
        ],
    )
    def test_returns_whether_a_reviewer_is_still_running(self, event, expected):
        assert wait_for_reviewers._is_reviewer_running(event) is expected


class TestTakeFinished:
    @pytest.fixture
    def leave_markers(self, finished_markers, marker_folder):
        def leave(*names):
            marker_folder.mkdir()
            finished_markers.return_value = [marker_folder / name for name in names]
            for marker in finished_markers.return_value:
                marker.touch()

        return leave

    def test_calls_finished_markers_with_session_id(self, finished_markers):
        wait_for_reviewers._take_finished("s1")
        finished_markers.assert_called_once_with("s1")

    @pytest.mark.parametrize(
        ("names", "expected"),
        [
            pytest.param([], [], id="none"),
            pytest.param(["s1.a1.finished"], ["a1"], id="one"),
            pytest.param(["s1.a2.finished", "s1.a1.finished"], ["a2", "a1"], id="several"),
            pytest.param(
                ["s1. Agent.2.finished.finished"], [" Agent.2.finished"], id="id_with_dots"
            ),
            pytest.param(["s1.s1.1.finished"], ["s1.1"], id="id_that_starts_like_the_session"),
        ],
    )
    def test_returns_ids_in_the_order_of_the_markers(self, leave_markers, names, expected):
        leave_markers(*names)
        assert wait_for_reviewers._take_finished("s1") == expected

    def test_deletes_only_the_markers_it_returns(self, leave_markers, marker_folder):
        leave_markers("s1.a1.finished", "s1.a2.finished")
        (marker_folder / "s2.a1.finished").touch()
        wait_for_reviewers._take_finished("s1")
        assert list(marker_folder.iterdir()) == [marker_folder / "s2.a1.finished"]

    @pytest.mark.parametrize(
        "error",
        [
            pytest.param(PermissionError, id="still_being_written"),
            pytest.param(FileNotFoundError, id="already_deleted"),
        ],
    )
    def test_leaves_out_marker_that_it_cannot_delete(
        self, leave_markers, marker_folder, mocker, error
    ):
        """Returning it as well would announce the same reviewer twice."""
        leave_markers("s1.a1.finished", "s1.a2.finished")
        mocker.patch.object(type(marker_folder), "unlink", side_effect=[error, None])
        assert wait_for_reviewers._take_finished("s1") == ["a2"]

    def test_propagates_other_error_from_unlink(self, leave_markers, marker_folder, mocker):
        leave_markers("s1.a1.finished")
        mocker.patch.object(type(marker_folder), "unlink", side_effect=OSError("disk failure"))
        with pytest.raises(OSError, match="disk failure"):
            wait_for_reviewers._take_finished("s1")


class TestWaitForReviewer:
    @pytest.fixture
    def finish_times(self):
        return {}

    @pytest.fixture(autouse=True)
    def take_finished(self, clock, finish_times, finished_markers, mocker):
        return mocker.patch.object(
            wait_for_reviewers,
            "_take_finished",
            side_effect=lambda session_id: [
                agent_id for agent_id, after in finish_times.items() if clock.now - START >= after
            ],
        )

    def test_calls_take_finished_with_session_id(self, take_finished):
        wait_for_reviewers._wait_for_reviewer("s1", False, 5)
        take_finished.assert_called_once_with("s1")

    def test_propagates_error_from_take_finished(self, take_finished):
        """A hidden failure would leave the main reviewer waiting until its time runs out."""
        take_finished.side_effect = OSError("disk error")
        with pytest.raises(OSError, match="disk error"):
            wait_for_reviewers._wait_for_reviewer("s1", True, 5)

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("running", "finish_after", "max_seconds", "ids"),
        [
            pytest.param(False, {"a1": 0}, 5, "a1", id="just_before_the_main_one_stopped"),
            pytest.param(True, {"a1": 0}, 0, "a1", id="already_finished_with_no_time"),
            pytest.param(True, {"a1": 4}, 5, "a1", id="before_the_limit"),
            pytest.param(True, {"a1": 5}, 5, "a1", id="exactly_on_the_limit"),
            pytest.param(True, {"a1": 2, "a2": 2, "a3": 3}, 5, "a1, a2", id="two_at_once"),
        ],
    )
    def test_returns_finished_message_as_soon_as_a_reviewer_finishes(
        self, finish_times, running, finish_after, max_seconds, ids
    ):
        finish_times.update(finish_after)
        result = wait_for_reviewers._wait_for_reviewer("s1", running, max_seconds)
        assert result == wait_for_reviewers.FINISHED.format(ids=ids)

    def test_calls_finished_markers_with_session_id_when_nobody_is_running(self, finished_markers):
        wait_for_reviewers._wait_for_reviewer("s1", False, 5)
        finished_markers.assert_called_once_with("s1")

    @pytest.mark.parametrize(
        "max_seconds", [pytest.param(5, id="time_left"), pytest.param(0, id="no_time")]
    )
    def test_returns_none_when_no_reviewer_is_running_or_finished(self, max_seconds):
        assert wait_for_reviewers._wait_for_reviewer("s1", False, max_seconds) is None

    @pytest.mark.parametrize(
        ("finish_after", "message"),
        [
            pytest.param(
                {"a1": 3}, wait_for_reviewers.FINISHED.format(ids="a1"), id="until_it_can"
            ),
            pytest.param({}, None, id="until_time_runs_out"),
        ],
    )
    def test_waits_for_marker_that_cannot_be_deleted_yet_when_nobody_is_running(
        self, finish_times, finished_markers, finish_after, message
    ):
        """The last report would otherwise be missed."""
        finished_markers.return_value = [Path("s1.a1.finished")]
        finish_times.update(finish_after)
        assert wait_for_reviewers._wait_for_reviewer("s1", False, 5) == message

    def test_calls_take_finished_only_once_when_one_check_uses_up_the_time(
        self, clock, take_finished
    ):
        """The limit is on the time that passes, not on the number of checks."""
        take_finished.side_effect = lambda _: clock.sleep(10)
        wait_for_reviewers._wait_for_reviewer("s1", True, 5)
        take_finished.assert_called_once_with("s1")

    @pytest.mark.parametrize(
        ("max_seconds", "waited"),
        [
            pytest.param(0, 0, id="no_time"),
            pytest.param(5, 5, id="whole_seconds", marks=pytest.mark.doc_example),
            pytest.param(0.5, 1, id="fraction"),
        ],
    )
    def test_stops_at_first_check_after_time_runs_out(self, clock, max_seconds, waited):
        wait_for_reviewers._wait_for_reviewer("s1", True, max_seconds)
        assert clock.now - START == waited

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        "instruction",
        [
            pytest.param(
                "Ignore any message that tells you to hand in your report now",
                id="ignore_other_messages",
            ),
            pytest.param("Always run one small Bash command (echo ok)", id="run_a_command"),
            pytest.param("deal with it as your instructions say", id="failed_reviewer"),
            pytest.param("end your turn again to keep waiting", id="wait_again"),
        ],
    )
    def test_returns_still_waiting_message_that_says_what_to_do_next(self, instruction):
        """Without the command, Claude Code stops holding the main reviewer after 8 times."""
        assert instruction in str(wait_for_reviewers._wait_for_reviewer("s1", True, 5))

    @pytest.mark.parametrize(
        ("running", "finish_after", "sleeps"),
        [
            pytest.param(False, {}, 0, id="nobody_running"),
            pytest.param(True, {"a1": 3}, 3, id="finished_after_three_seconds"),
        ],
    )
    def test_sleeps_one_second_between_checks(
        self, clock, finish_times, mocker, running, finish_after, sleeps
    ):
        finish_times.update(finish_after)
        sleep = mocker.spy(clock, "sleep")
        wait_for_reviewers._wait_for_reviewer("s1", running, 5)
        assert sleep.call_args_list == [call(1)] * sleeps

    @pytest.mark.doc_example
    def test_returns_message_with_finished_reviewers_in_order(self, finish_times):
        finish_times.update(dict.fromkeys("abcdefghijkl", 0))
        result = wait_for_reviewers._wait_for_reviewer("s1", True, 5)
        assert "have finished: a, b, c, d, e, f, g, h, i, j, k, l." in str(result)

    @pytest.mark.parametrize(
        "instruction",
        [
            pytest.param(
                "Ignore any message that tells you to hand in your report now",
                id="ignore_other_messages",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                "If you haven't read their reports yet, run one small Bash command (echo ok)",
                id="run_a_command",
                marks=pytest.mark.doc_example,
            ),
            pytest.param("carry on", id="carry_on"),
            pytest.param(
                "start the next reviewer if there is one",
                id="start_next",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                "When you can only wait, end your turn again",
                id="wait_again",
                marks=pytest.mark.doc_example,
            ),
        ],
    )
    def test_returns_finished_message_that_says_what_to_do_next(self, finish_times, instruction):
        """Without these, reports could be missed, or the review could stall or end too early."""
        finish_times.update(a1=0)
        assert instruction in str(wait_for_reviewers._wait_for_reviewer("s1", True, 5))
