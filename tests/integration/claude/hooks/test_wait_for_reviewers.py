import io
import json
import os

import pytest

from claude.hooks import wait_for_reviewers
from tests.helpers import SHELL_TASK, START, build_reviewer_task
from tests.integration.claude.hooks.helpers import ScheduledClock, run_script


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
    def run(*agent_ids, seconds="540"):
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

    def test_prints_nothing(self, record, capsys):
        record("a1")
        assert capsys.readouterr().out == ""

    def test_renews_marker_of_reviewer_that_stops_again(self, record, add_marker, marker_folder):
        add_marker("s1.a1.finished", 3600)
        record("a1")
        assert (marker_folder / "s1.a1.finished").stat().st_mtime > START


class TestMainWaitForNobody:
    @pytest.mark.parametrize(
        "event",
        [
            pytest.param({}, id="no_task_list"),
            pytest.param({"background_tasks": None}, id="null_task_list"),
            pytest.param({"background_tasks": []}, id="no_tasks"),
            pytest.param({"background_tasks": [SHELL_TASK]}, id="shell_command"),
            pytest.param(
                {"background_tasks": [build_reviewer_task("a1", agent_type="Explore")]},
                id="other_agent",
            ),
            pytest.param(
                {"background_tasks": [build_reviewer_task("a1", agent_type="code-reviewer")]},
                id="other_reviewer",
            ),
            pytest.param(
                {"background_tasks": [build_reviewer_task("a1", status="completed")]},
                id="finished_reviewer",
            ),
            pytest.param(
                {"background_tasks": [build_reviewer_task("a1", status="failed")]},
                id="failed_reviewer",
            ),
            pytest.param(
                {"background_tasks": [{"id": "a1", "agent_type": "python-test-class-reviewer"}]},
                id="reviewer_without_status",
            ),
        ],
    )
    def test_prints_nothing_when_no_reviewer_is_running(self, run_main, capsys, event):
        run_main(event, "wait", "540")
        assert capsys.readouterr().out == ""

    def test_does_not_sleep_when_no_reviewer_is_running(self, run_main, clock):
        tasks = [build_reviewer_task("a1", status="completed"), SHELL_TASK]
        run_main({"background_tasks": tasks}, "wait", "540")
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
        [
            pytest.param(
                "Ignore any message that tells you to hand in your report", id="ignore_hand_in"
            ),
            pytest.param(
                "If you haven't read their reports yet, run one small Bash command (echo ok)",
                id="receive_reports",
            ),
            pytest.param("start the next reviewer if there is one", id="start_next"),
            pytest.param("When you can only wait, end your turn again", id="wait_again"),
        ],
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

    def test_names_finished_reviewers_in_order(self, record, wait):
        """Windows lists these files in order by itself, all but the underscore."""
        for agent_id in "jihgfedcba_":
            record(agent_id)
        assert "have finished: _, a, b, c, d, e, f, g, h, i, j." in wait()["reason"]

    @pytest.mark.parametrize(
        "event",
        [
            pytest.param(
                {"background_tasks": [SHELL_TASK, build_reviewer_task("a1")]}, id="shell_command"
            ),
            pytest.param(
                {
                    "background_tasks": [
                        build_reviewer_task("a2", status="completed"),
                        build_reviewer_task("a1"),
                    ]
                },
                id="finished_reviewer",
            ),
            pytest.param(
                {"background_tasks": [build_reviewer_task("a1")], "stop_hook_active": True},
                id="hook_has_already_blocked",
                marks=pytest.mark.doc_example,
            ),
        ],
    )
    def test_waits_for_reviewer_whatever_else_the_event_holds(self, record, run_main, clock, event):
        clock.actions = {START + 3: lambda: record("a1")}
        run_main(event, "wait", "540")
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

    @pytest.mark.parametrize(
        "running",
        [
            pytest.param(["a1"], id="reviewer_still_listed"),
            pytest.param([], id="nobody_running"),
        ],
    )
    def test_names_reviewer_once_its_marker_can_be_deleted(
        self, record, wait, marker_folder, mocker, running
    ):
        """Windows can't delete a marker that the finished reviewer is still writing."""
        record("a1")
        mocker.patch.object(type(marker_folder), "unlink", side_effect=[PermissionError, None])
        assert "have finished: a1." in wait(*running)["reason"]

    @pytest.mark.parametrize(
        "error",
        [
            pytest.param(PermissionError, id="still_being_written"),
            pytest.param(FileNotFoundError, id="deleted_by_another_hook"),
        ],
    )
    def test_names_other_reviewer_when_one_marker_cannot_be_deleted(
        self, record, wait, marker_folder, mocker, error
    ):
        record("a1")
        record("a2")
        mocker.patch.object(type(marker_folder), "unlink", side_effect=[error, None])
        assert "have finished: a2." in wait("a1", "a2")["reason"]


class TestMainTimeOut:
    def test_blocks_with_message_that_nobody_has_finished(self, wait):
        assert wait("a1") == {"decision": "block", "reason": wait_for_reviewers.STILL_WAITING}

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        "instruction",
        [
            pytest.param(
                "Ignore any message that tells you to hand in your report", id="ignore_hand_in"
            ),
            pytest.param("Always run one small Bash command (echo ok)", id="run_a_command"),
            pytest.param("deal with it as your instructions say", id="failed_reviewer"),
            pytest.param("end your turn again to keep waiting", id="wait_again"),
        ],
    )
    def test_reason_tells_main_reviewer_how_to_continue(self, wait, instruction):
        assert instruction in wait("a1")["reason"]

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("finishes_after", "message"),
        [
            pytest.param(539, "have finished: a1.", id="just_under"),
            pytest.param(540, "have finished: a1.", id="exactly"),
            pytest.param(541, "No reviewer has finished yet", id="just_over"),
        ],
    )
    def test_wakes_main_reviewer_after_9_minutes(
        self, record, wait, clock, finishes_after, message
    ):
        clock.actions = {START + finishes_after: lambda: record("a1")}
        assert message in wait("a1")["reason"]

    @pytest.mark.parametrize(
        ("seconds", "waited"),
        [
            pytest.param("0", 0, id="no_time"),
            pytest.param("0.5", 1, id="fraction"),
            pytest.param("5", 5, id="whole_seconds"),
        ],
    )
    def test_stops_at_first_check_after_time_runs_out(self, wait, clock, seconds, waited):
        wait("a1", seconds=seconds)
        assert clock.now - START == waited

    @pytest.mark.doc_example
    def test_waits_for_same_reviewer_again_after_time_ran_out(self, record, wait, clock):
        """A reviewer can take much longer than one wait, and its report must not be missed."""
        for _ in range(20):
            wait("a1")
        clock.actions = {clock.now + 3: lambda: record("a1")}
        assert "have finished: a1." in wait("a1")["reason"]

    def test_blocks_when_reviewer_finishes_between_two_waits(self, record, wait):
        wait("a1", seconds="5")
        record("a1")
        assert "have finished: a1." in wait()["reason"]

    def test_prints_nothing_when_last_marker_can_never_be_deleted(
        self, record, wait, marker_folder, mocker
    ):
        """The main reviewer must not be held for ever by a broken file."""
        record("a1")
        mocker.patch.object(type(marker_folder), "unlink", side_effect=PermissionError)
        assert wait() == {}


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

    @pytest.mark.parametrize(
        ("recorded", "message"),
        [
            pytest.param("s1", "have finished: a1.", id="finished", marks=pytest.mark.doc_example),
            pytest.param("s2", "No reviewer has finished yet", id="time_out"),
        ],
    )
    def test_prints_reason_for_outcome_when_waiting(self, run_hook, recorded, message):
        run_hook({"session_id": recorded, "agent_id": "a1"}, "record")
        result = run_hook({"background_tasks": [build_reviewer_task("a1")]}, "wait", "0")
        assert message in json.loads(result.stdout)["reason"]

    @pytest.mark.parametrize(
        ("event", "arguments"),
        [
            pytest.param({"agent_id": "a1"}, ["record"], id="record"),
            pytest.param(
                {"agent_id": "a1", "last_assistant_message": "“café”"},
                ["record"],
                id="accents_and_curly_quotes",
            ),
            pytest.param({"background_tasks": []}, ["wait", "0"], id="wait_for_nobody"),
            pytest.param(
                {"background_tasks": [build_reviewer_task("a1")]}, ["wait", "0"], id="time_out"
            ),
        ],
    )
    def test_exits_with_code_0(self, run_hook, event, arguments):
        """Claude Code reads the decision to block only when the exit code is 0."""
        assert run_hook(event, *arguments).returncode == 0

    def test_exits_with_code_0_when_reviewer_has_finished(self, run_hook):
        run_hook({"agent_id": "a1"}, "record")
        result = run_hook({"background_tasks": [build_reviewer_task("a1")]}, "wait", "0")
        assert result.returncode == 0
