import tempfile
from pathlib import Path
from unittest.mock import call

import pytest

from claude.hooks import wait_for_reviewers
from claude.hooks.wait_for_reviewers import MARKER_FOLDER
from tests.helpers import SHELL_TASK, START, FakeClock, build_reviewer_task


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
    def leave_markers(self, marker_folder):
        def leave(names):
            for name in names:
                marker_folder.mkdir(exist_ok=True)
                (marker_folder / name).touch()

        return leave

    @pytest.fixture
    def record_mode(self, json, mocker):
        json.load.return_value = {"session_id": "s1", "agent_id": "a1"}
        mocker.patch.object(wait_for_reviewers.sys, "argv", ["hook", "record"])

    @pytest.fixture
    def wait_mode(self, json, is_running, wait, mocker):
        json.load.return_value = {"session_id": "s1"}
        mocker.patch.object(wait_for_reviewers.sys, "argv", ["hook", "wait", "540"])

    def test_marker_folder_is_in_system_temp_folder(self):
        assert MARKER_FOLDER == Path(tempfile.gettempdir(), "claude_reviewer_markers")

    @pytest.mark.usefixtures("record_mode")
    def test_calls_json_load_with_stdin(self, json):
        wait_for_reviewers.main()
        json.load.assert_called_once_with(wait_for_reviewers.sys.stdin)

    @pytest.mark.usefixtures("record_mode")
    def test_propagates_error_from_json_load(self, json):
        json.load.side_effect = ValueError("not JSON")
        with pytest.raises(ValueError, match="not JSON"):
            wait_for_reviewers.main()

    @pytest.mark.parametrize(
        ("details", "earlier", "expected"),
        [
            pytest.param({}, [], ["s1.a1.finished"], id="new_folder"),
            pytest.param(
                {"session_id": " Session.2 "},
                [],
                [" Session.2 .a1.finished"],
                id="session_with_capital_dot_and_spaces",
            ),
            pytest.param(
                {"agent_id": " Agent.2 "},
                [],
                ["s1. Agent.2 .finished"],
                id="agent_with_capital_dot_and_spaces",
            ),
            pytest.param({"stop_hook_active": True}, [], ["s1.a1.finished"], id="later_stop"),
            pytest.param(
                {},
                ["s1.a2.finished"],
                ["s1.a1.finished", "s1.a2.finished"],
                id="beside_another_marker",
            ),
            pytest.param({}, ["s1.a1.finished"], ["s1.a1.finished"], id="same_marker_again"),
        ],
    )
    @pytest.mark.usefixtures("record_mode")
    def test_leaves_marker_named_after_session_and_agent_when_recording(
        self, json, leave_markers, marker_folder, details, earlier, expected
    ):
        json.load.return_value.update(details)
        leave_markers(earlier)
        wait_for_reviewers.main()
        assert sorted(marker.name for marker in marker_folder.iterdir()) == expected

    @pytest.mark.parametrize("method", ["mkdir", "touch"])
    @pytest.mark.usefixtures("record_mode")
    def test_propagates_error_from_mkdir_and_touch(self, marker_folder, mocker, method):
        """A hidden failure would leave the main reviewer without this reviewer's report."""
        mocker.patch.object(type(marker_folder), method, side_effect=OSError("disk full"))
        with pytest.raises(OSError, match="disk full"):
            wait_for_reviewers.main()

    @pytest.mark.usefixtures("wait_mode")
    def test_propagates_error_from_mkdir_when_a_file_has_the_name_of_the_folder(
        self, marker_folder
    ):
        """No marker could be left, so the main reviewer would wait for nothing."""
        marker_folder.touch()
        with pytest.raises(FileExistsError):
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
        ("details", "earlier"),
        [
            pytest.param({}, [], id="without_agent_id"),
            pytest.param({"agent_id": "a1"}, [], id="with_agent_id"),
            pytest.param({}, ["s1.a1.finished"], id="earlier_marker"),
        ],
    )
    @pytest.mark.usefixtures("wait_mode")
    def test_calls_wait_for_reviewer_once_the_folder_holds_only_earlier_markers(
        self, json, leave_markers, marker_folder, wait, details, earlier
    ):
        """The main reviewer must never be recorded, and must still be told of earlier markers."""
        json.load.return_value.update(details)
        leave_markers(earlier)
        found = []
        wait.side_effect = lambda *_: found.append([path.name for path in marker_folder.iterdir()])
        wait_for_reviewers.main()
        assert found == [earlier]

    @pytest.mark.parametrize(
        ("session_id", "argument", "seconds"),
        [
            pytest.param(" Session.2 ", "540", 540, id="session_with_capital_dot_and_spaces"),
            pytest.param("s1", "0", 0, id="zero"),
            pytest.param("s1", "0.5", 0.5, id="fraction"),
            pytest.param("s1", "540", 540, id="whole_number", marks=pytest.mark.doc_example),
        ],
    )
    @pytest.mark.usefixtures("wait_mode")
    def test_calls_wait_for_reviewer_with_session_running_and_seconds(
        self, json, is_running, wait, mocker, session_id, argument, seconds
    ):
        json.load.return_value["session_id"] = session_id
        mocker.patch.object(wait_for_reviewers.sys, "argv", ["hook", "wait", argument])
        wait_for_reviewers.main()
        wait.assert_called_once_with(session_id, is_running.return_value, seconds)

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
        message = wait_for_reviewers.FINISHED.format(ids="a1")
        wait.return_value = message
        wait_for_reviewers.main()
        json.dumps.assert_called_once_with({"decision": "block", "reason": message})

    @pytest.mark.doc_example
    @pytest.mark.usefixtures("wait_mode")
    def test_prints_result_of_json_dumps_when_there_is_a_message(self, json, wait, capsys):
        json.dumps.return_value = "block decision"
        wait.return_value = "Carry on"
        wait_for_reviewers.main()
        assert capsys.readouterr().out == "block decision\n"


class TestFinishedMarkers:
    def test_leaves_the_markers_in_place(self, marker_folder):
        """The report would be missed if a marker were deleted before anyone is told about it."""
        marker_folder.mkdir()
        (marker_folder / "s1.a1.finished").touch()
        wait_for_reviewers._finished_markers("s1")
        assert list(marker_folder.iterdir()) == [marker_folder / "s1.a1.finished"]

    @pytest.mark.usefixtures("marker_folder")
    def test_returns_empty_list_when_marker_folder_is_missing(self):
        """The system can clear its temporary folder while the main reviewer waits."""
        assert wait_for_reviewers._finished_markers("s1") == []

    def test_returns_markers_in_order_when_glob_finds_them_out_of_order(
        self, marker_folder, mocker
    ):
        """Windows lists files in order by itself, which would hide a missing sort."""
        first, second, third = (marker_folder / f"s1.a{number}.finished" for number in (1, 2, 3))
        mocker.patch.object(type(marker_folder), "glob", return_value=[second, third, first])
        assert wait_for_reviewers._finished_markers("s1") == [first, second, third]

    @pytest.mark.parametrize(
        ("session_id", "names", "expected"),
        [
            pytest.param("s1", [], [], id="none"),
            pytest.param("s1", ["s1.a1.finished"], ["s1.a1.finished"], id="one"),
            pytest.param("s1", ["s1.a1.2.finished"], ["s1.a1.2.finished"], id="id_with_dot"),
            pytest.param(
                "s1",
                ["s1. Agent.2 .finished"],
                ["s1. Agent.2 .finished"],
                id="id_with_capital_dot_and_spaces",
            ),
            pytest.param(
                "s1",
                ["s1.a1.timed_out", "s1.a2.finished.old", "s1.a3_finished"],
                [],
                id="other_files",
            ),
            pytest.param(
                "s1",
                ["s2.a1.finished", "s12.a1.finished", "2s1.a1.finished", "s2.s1.1.finished"],
                [],
                id="other_sessions",
            ),
            pytest.param(
                "1234abcd-12-1",
                [
                    "1234abcd-12-1.a1.finished",
                    "1234abcd-12-1.a2.finished",
                    "1234abcd-12-1.a3.timed_out",
                    "1234abcd-12-2.a1.finished",
                ],
                ["1234abcd-12-1.a1.finished", "1234abcd-12-1.a2.finished"],
                id="several_beside_other_files_and_a_similar_session",
            ),
        ],
    )
    def test_returns_only_finished_markers_of_the_session(
        self, marker_folder, session_id, names, expected
    ):
        marker_folder.mkdir()
        for name in names:
            (marker_folder / name).touch()
        markers = wait_for_reviewers._finished_markers(session_id)
        assert markers == [marker_folder / name for name in expected]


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
                {"background_tasks": [build_reviewer_task("a1", agent_type="test-reviewer")]},
                False,
                id="main_reviewer",
            ),
            pytest.param(
                {"background_tasks": [build_reviewer_task("a1", agent_type="Test-Sub-Reviewer")]},
                False,
                id="agent_type_in_other_case",
            ),
            pytest.param(
                {
                    "background_tasks": [
                        build_reviewer_task("a1", agent_type="my-test-sub-reviewer")
                    ]
                },
                False,
                id="agent_type_with_prefix",
            ),
            pytest.param(
                {"background_tasks": [build_reviewer_task("a1", agent_type="test-sub-reviewer-2")]},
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
                {"background_tasks": [build_reviewer_task("a1", status="killed")]},
                False,
                id="stopped_reviewer",
            ),
            pytest.param(
                {"background_tasks": [build_reviewer_task("a1", status="pending")]},
                False,
                id="pending_reviewer",
            ),
            pytest.param(
                {"background_tasks": [{"id": "a1", "agent_type": "test-sub-reviewer"}]},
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
                        SHELL_TASK,
                        build_reviewer_task("a1"),
                        build_reviewer_task("a2", status="completed"),
                    ]
                },
                True,
                id="reviewer_between_other_tasks",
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
            pytest.param(
                {
                    "agent_id": "a1",
                    "stop_hook_active": True,
                    "background_tasks": [
                        build_reviewer_task("a1", agent_type="test-reviewer"),
                        build_reviewer_task("a2"),
                    ],
                },
                True,
                id="later_stop_of_main_reviewer_as_subagent",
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

    def test_propagates_error_from_finished_markers(self, finished_markers):
        finished_markers.side_effect = PermissionError("folder is locked")
        with pytest.raises(PermissionError, match="folder is locked"):
            wait_for_reviewers._take_finished("s1")

    @pytest.mark.parametrize(
        ("session_id", "names", "expected"),
        [
            pytest.param("s1", [], [], id="none"),
            pytest.param("s1", ["s1.a1.finished"], ["a1"], id="one"),
            pytest.param(
                "s1",
                ["s1.a2.finished", "s1.a3.finished", "s1.a1.finished"],
                ["a2", "a3", "a1"],
                id="several",
            ),
            pytest.param("s1", ["s1.a1 .finished"], ["a1 "], id="id_that_ends_in_space"),
            pytest.param(
                "s1", ["s1. Agent.2.finished.finished"], [" Agent.2.finished"], id="id_with_dots"
            ),
            pytest.param(
                "s1", ["s1.s1.1.finished"], ["s1.1"], id="id_that_starts_like_the_session"
            ),
            pytest.param("s.1", ["s.1.a1.finished"], ["a1"], id="session_id_with_dot"),
        ],
    )
    def test_returns_ids_in_the_order_of_the_markers(
        self, leave_markers, session_id, names, expected
    ):
        leave_markers(*names)
        assert wait_for_reviewers._take_finished(session_id) == expected

    @pytest.mark.parametrize(
        "other",
        [
            pytest.param("s2.a1.finished", id="other_session"),
            pytest.param("s1.a3.finished", id="finished_after_the_check"),
        ],
    )
    def test_deletes_only_the_markers_it_returns(self, leave_markers, marker_folder, other):
        leave_markers("s1.a1.finished", "s1.a2.finished")
        (marker_folder / other).touch()
        wait_for_reviewers._take_finished("s1")
        assert list(marker_folder.iterdir()) == [marker_folder / other]

    @pytest.mark.parametrize(
        ("deleted", "expected"),
        [
            pytest.param(["s1.a1.finished"], ["a2", "a3"], id="first"),
            pytest.param(["s1.a2.finished"], ["a1", "a3"], id="middle"),
            pytest.param(["s1.a1.finished", "s1.a2.finished", "s1.a3.finished"], [], id="all"),
        ],
    )
    def test_leaves_out_marker_that_is_already_deleted(
        self, leave_markers, marker_folder, deleted, expected
    ):
        """Another hook took it, so returning it would announce the same reviewer twice."""
        leave_markers("s1.a1.finished", "s1.a2.finished", "s1.a3.finished")
        for name in deleted:
            (marker_folder / name).unlink()
        assert wait_for_reviewers._take_finished("s1") == expected

    @pytest.mark.parametrize(
        ("results", "expected"),
        [
            pytest.param([PermissionError, None, None], ["a2", "a3"], id="first"),
            pytest.param([None, PermissionError, None], ["a1", "a3"], id="middle"),
            pytest.param([PermissionError] * 3, [], id="all"),
        ],
    )
    def test_leaves_out_marker_that_is_still_being_written(
        self, leave_markers, marker_folder, mocker, results, expected
    ):
        """The next check returns it, so returning it now would announce the same reviewer twice."""
        leave_markers("s1.a1.finished", "s1.a2.finished", "s1.a3.finished")
        mocker.patch.object(type(marker_folder), "unlink", side_effect=results)
        assert wait_for_reviewers._take_finished("s1") == expected

    def test_propagates_other_error_from_unlink(self, leave_markers, marker_folder, mocker):
        leave_markers("s1.a1.finished")
        mocker.patch.object(type(marker_folder), "unlink", side_effect=OSError("disk failure"))
        with pytest.raises(OSError, match="disk failure"):
            wait_for_reviewers._take_finished("s1")


class TestWaitForReviewer:
    @pytest.fixture
    def clock(self, mocker):
        return mocker.patch.object(wait_for_reviewers, "time", FakeClock())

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

    @pytest.mark.parametrize(
        ("name", "running"),
        [
            pytest.param("_take_finished", True, id="take_finished"),
            pytest.param("_finished_markers", False, id="finished_markers"),
        ],
    )
    def test_propagates_error_from_the_functions_it_calls(self, mocker, name, running):
        """A hidden failure would look as if no reviewer had finished."""
        mocker.patch.object(wait_for_reviewers, name, side_effect=OSError("disk error"))
        with pytest.raises(OSError, match="disk error"):
            wait_for_reviewers._wait_for_reviewer("s1", running, 5)

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("running", "finish_after", "max_seconds", "ids"),
        [
            pytest.param(False, {"a1": 0}, 5, "a1", id="just_before_the_main_one_stopped"),
            pytest.param(True, {"a1": 0}, 0, "a1", id="already_finished_with_no_time"),
            pytest.param(True, {"a1": 4}, 5, "a1", id="before_the_limit"),
            pytest.param(True, {"a1": 5}, 5, "a1", id="exactly_on_the_limit"),
            pytest.param(True, {"a1": 1}, 0.5, "a1", id="during_the_last_sleep"),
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
        ("gone_after", "waited"),
        [pytest.param(2, 2, id="marker_gone"), pytest.param(9, 5, id="time_runs_out")],
    )
    def test_stops_waiting_for_marker_once_it_is_gone_or_time_runs_out_when_nobody_is_running(
        self, clock, finished_markers, gone_after, waited
    ):
        """Another hook can take the marker, and then nothing is left to wait for."""
        finished_markers.side_effect = lambda _: (
            [Path("s1.a1.finished")] if clock.now - START < gone_after else []
        )
        wait_for_reviewers._wait_for_reviewer("s1", False, 5)
        assert clock.now - START == waited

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

    @pytest.mark.parametrize(
        "part",
        [
            pytest.param("No reviewer has finished yet.", id="what_happened"),
            pytest.param(
                "Ignore any message that tells you to hand in your report now",
                id="ignore_other_messages",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                "now. Always run one small Bash command (echo ok)",
                id="run_a_command",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                "which also tells you if a reviewer has failed. If one has, deal with it as your "
                "instructions say",
                id="failed_reviewer",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                "Then end your turn again to keep waiting",
                id="wait_again",
                marks=pytest.mark.doc_example,
            ),
        ],
    )
    def test_returns_still_waiting_message_that_says_what_happened_and_what_to_do(self, part):
        """Without these, the review could end too early, or miss a reviewer that failed."""
        assert part in str(wait_for_reviewers._wait_for_reviewer("s1", True, 5))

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
    def test_returns_message_with_ids_in_the_order_of_take_finished(self, finish_times):
        finish_times.update(dict.fromkeys("lakbjcidhegf", 0))
        result = wait_for_reviewers._wait_for_reviewer("s1", True, 5)
        assert str(result).startswith(
            "These reviewers have finished: l, a, k, b, j, c, i, d, h, e, g, f."
        )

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
            pytest.param(
                "to receive them, because reports reach you only around a tool call",
                id="reason_for_the_command",
                marks=pytest.mark.doc_example,
            ),
            pytest.param("Then carry on", id="carry_on"),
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
