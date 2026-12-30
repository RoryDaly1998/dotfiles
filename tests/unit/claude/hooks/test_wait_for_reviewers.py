import tempfile
from pathlib import Path, PurePosixPath
from unittest.mock import Mock, call

import pytest

from claude.hooks import wait_for_reviewers
from tests.helpers import SHELL_TASK, START, FakeClock, build_reviewer_task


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
        return mocker.patch.object(wait_for_reviewers, "json")

    @pytest.fixture
    def calls(self, get_marker, marker_folder, wait):
        calls = Mock()
        get_marker.side_effect = lambda *key: getattr(calls, "_".join(key))
        calls.attach_mock(marker_folder.mkdir, "mkdir")
        calls.attach_mock(wait, "wait")
        return calls

    @pytest.fixture
    def running_reviewers(self, mocker):
        return mocker.patch.object(wait_for_reviewers, "_running_reviewers")

    @pytest.fixture
    def wait(self, mocker):
        return mocker.patch.object(wait_for_reviewers, "_wait_for_reviewer", return_value=None)

    @pytest.fixture
    def record_mode(self, get_marker, json, mocker):
        json.load.return_value = {"session_id": "s1", "agent_id": "a1"}
        mocker.patch.object(wait_for_reviewers, "sys", argv=["hook", "record"])

    @pytest.fixture
    def wait_mode(self, json, running_reviewers, wait, mocker):
        json.load.return_value = {"session_id": "s1"}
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

    @pytest.mark.usefixtures("record_mode")
    def test_calls_mkdir_then_touch_when_recording(self, calls):
        wait_for_reviewers.main()
        assert calls.mock_calls == [
            call.mkdir(exist_ok=True),
            call.s1_a1_finished.touch(),
        ]

    @pytest.mark.usefixtures("wait_mode")
    def test_calls_only_mkdir_then_wait_for_reviewer_when_waiting(self, calls, running_reviewers):
        """The main reviewer must not be recorded, as it may have no agent id."""
        wait_for_reviewers.main()
        assert calls.mock_calls == [
            call.mkdir(exist_ok=True),
            call.wait("s1", running_reviewers.return_value, 1800),
        ]

    @pytest.mark.parametrize(
        "name",
        [pytest.param("mkdir", id="mkdir"), pytest.param("s1_a1_finished.touch", id="touch")],
    )
    @pytest.mark.usefixtures("record_mode")
    def test_propagates_error_from_mkdir_and_touch(self, calls, name):
        """A hidden failure would leave the main reviewer waiting until its time runs out."""
        calls.configure_mock(**{f"{name}.side_effect": OSError("disk full")})
        with pytest.raises(OSError, match="disk full"):
            wait_for_reviewers.main()

    @pytest.mark.usefixtures("wait_mode")
    def test_calls_running_reviewers_with_event_when_waiting(self, json, running_reviewers):
        wait_for_reviewers.main()
        running_reviewers.assert_called_once_with(json.load.return_value)

    @pytest.mark.parametrize(
        ("argument", "seconds"),
        [pytest.param("0", 0, id="zero"), pytest.param("0.5", 0.5, id="fraction")],
    )
    @pytest.mark.usefixtures("wait_mode")
    def test_calls_wait_for_reviewer_with_session_ids_and_seconds_when_waiting(
        self, running_reviewers, wait, mocker, argument, seconds
    ):
        mocker.patch.object(wait_for_reviewers.sys, "argv", ["hook", "wait", argument])
        wait_for_reviewers.main()
        wait.assert_called_once_with("s1", running_reviewers.return_value, seconds)

    @pytest.mark.doc_example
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

    @pytest.mark.parametrize(
        "mode", [pytest.param("record_mode", id="record"), pytest.param("wait_mode", id="wait")]
    )
    def test_prints_nothing_when_there_is_no_message(self, request, capsys, mode):
        request.getfixturevalue(mode)
        wait_for_reviewers.main()
        assert capsys.readouterr().out == ""


class TestMarker:
    def test_returns_path_in_folder_in_system_temp_folder(self):
        marker = wait_for_reviewers._marker("s1", "a1", "finished")
        assert marker.parent == Path(tempfile.gettempdir(), "claude_reviewer_markers")

    @pytest.mark.parametrize(
        ("agent_id", "state", "name"),
        [
            pytest.param("a1", "finished", "s1.a1.finished", id="finished"),
            pytest.param("a1", "timed_out", "s1.a1.timed_out", id="timed_out"),
            pytest.param(
                " Agent.2 ",
                "finished",
                "s1. Agent.2 .finished",
                id="id_with_capital_dot_and_spaces",
            ),
        ],
    )
    def test_returns_path_in_marker_folder_named_after_session_agent_and_state(
        self, mocker, agent_id, state, name
    ):
        mocker.patch.object(wait_for_reviewers, "MARKER_FOLDER", PurePosixPath("markers"))
        result = wait_for_reviewers._marker("s1", agent_id, state)
        assert result == PurePosixPath("markers", name)


class TestRunningReviewers:
    @pytest.fixture(autouse=True)
    def markers(self, get_marker):
        markers = set()
        get_marker.side_effect = lambda *key: Mock(exists=lambda: key in markers)
        return markers

    @pytest.mark.parametrize(
        ("event", "expected"),
        [
            pytest.param({}, set(), id="no_task_list"),
            pytest.param({"background_tasks": None}, set(), id="null_task_list"),
            pytest.param({"background_tasks": []}, set(), id="no_tasks"),
            pytest.param(
                {"background_tasks": [build_reviewer_task("a1")]}, {"a1"}, id="one_reviewer"
            ),
            pytest.param(
                {"background_tasks": [build_reviewer_task("a1"), build_reviewer_task("a2")]},
                {"a1", "a2"},
                id="several_reviewers",
            ),
            pytest.param(
                {"background_tasks": [build_reviewer_task("a1", agent_type="Explore")]},
                set(),
                id="other_agent_type",
            ),
            pytest.param(
                {
                    "background_tasks": [
                        build_reviewer_task("a1", agent_type="my-python-test-class-reviewer")
                    ]
                },
                set(),
                id="agent_type_with_prefix",
            ),
            pytest.param(
                {
                    "background_tasks": [
                        build_reviewer_task("a1", agent_type="python-test-class-reviewer-2")
                    ]
                },
                set(),
                id="agent_type_with_suffix",
            ),
            pytest.param(
                {"background_tasks": [build_reviewer_task("a1", status="failed")]},
                set(),
                id="failed_reviewer",
            ),
            pytest.param(
                {"background_tasks": [{"id": "a1", "agent_type": "python-test-class-reviewer"}]},
                set(),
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
                {"a2"},
                id="reviewer_after_skipped_tasks",
            ),
        ],
    )
    def test_returns_ids_of_reviewers_still_running(self, event, expected):
        assert wait_for_reviewers._running_reviewers({"session_id": "s1"} | event) == expected

    def test_leaves_out_only_reviewers_with_timed_out_marker(self, markers):
        """Only its own time-out counts, in this session."""
        markers.update(
            {("s1", "a1", "timed_out"), ("s1", "a2", "finished"), ("s2", "a2", "timed_out")}
        )
        event = {
            "session_id": "s1",
            "background_tasks": [build_reviewer_task("a1"), build_reviewer_task("a2")],
        }
        assert wait_for_reviewers._running_reviewers(event) == {"a2"}


class TestTakeFinished:
    @pytest.fixture(autouse=True)
    def marker_folder(self, mocker, tmp_path):
        return mocker.patch.object(wait_for_reviewers, "MARKER_FOLDER", tmp_path)

    @pytest.mark.parametrize(
        ("names", "expected"),
        [
            pytest.param([], [], id="none"),
            pytest.param(["s1.a1.finished"], ["a1"], id="one"),
            pytest.param(
                ["s1.a2.finished", "s1.a1.finished", "s1.a3.finished"],
                ["a1", "a2", "a3"],
                id="several",
            ),
            pytest.param(
                ["s1. Agent.2.finished.finished"], [" Agent.2.finished"], id="id_with_dots"
            ),
            pytest.param(
                ["s1.a1.finished", "s1.a1.timed_out"], ["a1"], id="finished_after_timing_out"
            ),
            pytest.param(["s1.a1.timed_out"], [], id="timed_out"),
            pytest.param(["s2.a1.finished", "s12.a1.finished"], [], id="other_sessions"),
        ],
    )
    def test_returns_ids_of_finished_reviewers_in_order(self, marker_folder, names, expected):
        for name in names:
            (marker_folder / name).touch()
        assert wait_for_reviewers._take_finished("s1") == expected

    def test_deletes_only_the_markers_it_returns(self, marker_folder):
        for name in ["s1.a1.finished", "s1.a2.finished", "s1.a3.timed_out", "s2.a4.finished"]:
            (marker_folder / name).touch()
        wait_for_reviewers._take_finished("s1")
        left = {marker.name for marker in marker_folder.iterdir()}
        assert left == {"s1.a3.timed_out", "s2.a4.finished"}

    def test_leaves_out_marker_that_cannot_be_deleted_yet(self, marker_folder, mocker):
        """Returning it as well would announce it twice, because its marker is still there."""
        for name in ["s1.a1.finished", "s1.a2.finished"]:
            (marker_folder / name).touch()
        mocker.patch.object(type(marker_folder), "unlink", side_effect=[PermissionError, None])
        assert wait_for_reviewers._take_finished("s1") == ["a2"]


class TestWaitForReviewer:
    @pytest.fixture
    def finish_times(self):
        return {}

    @pytest.fixture(autouse=True)
    def markers(self, get_marker):
        markers = {}
        get_marker.side_effect = lambda *key: markers.setdefault(key, Mock())
        return markers

    @pytest.fixture(autouse=True)
    def take_finished(self, clock, finish_times, mocker):
        return mocker.patch.object(
            wait_for_reviewers,
            "_take_finished",
            side_effect=lambda session_id: [
                agent_id for agent_id, finished in finish_times.items() if clock.now >= finished
            ],
        )

    def test_calls_take_finished_with_session_id(self, take_finished):
        wait_for_reviewers._wait_for_reviewer("s1", set(), 5)
        take_finished.assert_called_once_with("s1")

    def test_returns_none_when_no_reviewer_is_running_or_finished(self):
        assert wait_for_reviewers._wait_for_reviewer("s1", set(), 5) is None

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("running", "finish_after", "ids"),
        [
            pytest.param(set(), {"a1": 0}, "a1", id="just_before_the_main_one_stopped"),
            pytest.param({"a1", "a2"}, {"a1": 0}, "a1", id="already_finished"),
            pytest.param({"a1", "a2"}, {"a1": 4}, "a1", id="before_the_limit"),
            pytest.param({"a1", "a2"}, {"a1": 5}, "a1", id="exactly_on_the_limit"),
            pytest.param(
                {"a1", "a2", "a3"}, {"a1": 2, "a2": 2, "a3": 3}, "a1, a2", id="two_at_once"
            ),
        ],
    )
    def test_returns_finished_message_as_soon_as_a_reviewer_finishes(
        self, finish_times, running, finish_after, ids
    ):
        finish_times.update({name: START + after for name, after in finish_after.items()})
        result = wait_for_reviewers._wait_for_reviewer("s1", running, 5)
        assert result == wait_for_reviewers.FINISHED.format(ids=ids)

    def test_calls_take_finished_only_once_when_one_check_uses_up_the_time(
        self, clock, take_finished
    ):
        """The limit is on the time that passes, not on the number of checks."""
        take_finished.side_effect = lambda _: clock.sleep(10)
        wait_for_reviewers._wait_for_reviewer("s1", {"a1"}, 5)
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
        wait_for_reviewers._wait_for_reviewer("s1", {"a1"}, max_seconds)
        assert clock.now - START == waited

    @pytest.mark.parametrize(
        ("finish_after", "touched"),
        [
            pytest.param(
                {}, {("s1", "a1", "timed_out"), ("s1", "a2", "timed_out")}, id="nobody_finished"
            ),
            pytest.param({"a1": 1}, set(), id="one_finished"),
        ],
    )
    def test_touches_timed_out_markers_only_when_nobody_finishes(
        self, finish_times, markers, finish_after, touched
    ):
        finish_times.update({name: START + after for name, after in finish_after.items()})
        wait_for_reviewers._wait_for_reviewer("s1", {"a1", "a2"}, 5)
        assert {key for key, marker in markers.items() if marker.touch.called} == touched

    def test_returns_message_with_running_reviewers_in_order_when_time_runs_out(self):
        result = wait_for_reviewers._wait_for_reviewer("s1", set("abcdefghijkl"), 5)
        assert "waited for again: a, b, c, d, e, f, g, h, i, j, k, l." in str(result)

    @pytest.mark.parametrize(
        "instruction",
        [
            pytest.param("(echo ok)", id="run_a_command", marks=pytest.mark.doc_example),
            pytest.param("carry on", id="carry_on"),
            pytest.param("start the next reviewer", id="start_next", marks=pytest.mark.doc_example),
            pytest.param("end your turn again", id="wait_again", marks=pytest.mark.doc_example),
        ],
    )
    def test_returns_finished_message_that_says_what_to_do_next(self, finish_times, instruction):
        """Without this, reviewers would run in waves, or the report would come too early."""
        finish_times.update(a1=START)
        assert instruction in str(wait_for_reviewers._wait_for_reviewer("s1", {"a1"}, 5))

    @pytest.mark.parametrize(
        "instruction",
        [
            pytest.param("(echo ok)", id="run_a_command"),
            pytest.param("carry on", id="carry_on"),
        ],
    )
    def test_returns_timed_out_message_that_says_what_to_do_next(self, instruction):
        assert instruction in str(wait_for_reviewers._wait_for_reviewer("s1", {"a1"}, 5))

    def test_sleeps_one_second_between_checks(self, clock, finish_times, mocker):
        finish_times.update(a1=START + 3)
        sleep = mocker.spy(clock, "sleep")
        wait_for_reviewers._wait_for_reviewer("s1", {"a1", "a2"}, 5)
        assert [call.args for call in sleep.call_args_list] == [(1,)] * 3
