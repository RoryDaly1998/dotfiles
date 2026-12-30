"""Stop hook: keep python-test-reviewer running, and wake it each time a reviewer finishes.

The reviewers run in the background, and Claude Code doesn't keep python-test-reviewer running until
they finish. python-test-class-reviewer runs "record" when it stops, which leaves a marker file.
python-test-reviewer runs "wait <seconds>" when it stops. That waits for the next marker, deletes it
and sends the main reviewer back to read the report. If no reviewer finishes in time, the ones still
running aren't waited for again, unless they finish later and are then woken again.
"""

import contextlib
import json
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

MARKER_FOLDER = Path(tempfile.gettempdir()) / "claude_reviewer_markers"
MARKER_LIFETIME_SECONDS = 24 * 60 * 60
POLL_SECONDS = 1

FINISHED = (
    "These reviewers have finished: {ids}. Ignore any message that tells you to hand in your "
    "report now. If you haven't read their reports yet, run one small Bash command (echo ok) to "
    "receive them, because reports reach you only around a tool call. Then carry on, and start the "
    "next reviewer if there is one. When you can only wait, end your turn again."
)
TIMED_OUT = (
    "These reviewers did not finish in time and won't be waited for again: {ids}. Run one small "
    "Bash command (echo ok) to receive any reports that did arrive. Then carry on, and say in "
    "your report which classes were not fully reviewed."
)


def main() -> None:
    """Record that a reviewer stopped, or wait for the next one to finish."""
    event = json.load(sys.stdin)
    session_id = event["session_id"]
    MARKER_FOLDER.mkdir(exist_ok=True)

    if sys.argv[1] == "record":
        _marker(session_id, event["agent_id"], "finished").touch()
        _marker(session_id, event["agent_id"], "timed_out").unlink(missing_ok=True)
        _delete_old_markers()
        return

    message = _wait_for_reviewer(session_id, _running_reviewers(event), float(sys.argv[2]))

    if message:
        print(json.dumps({"decision": "block", "reason": message}))


def _delete_old_markers() -> None:
    """Delete markers left by earlier reviews.

    Another reviewer that stops at the same moment may be deleting the same marker. Windows can
    report that as a permission error.
    """
    oldest = time.time() - MARKER_LIFETIME_SECONDS

    for marker in MARKER_FOLDER.iterdir():
        with contextlib.suppress(FileNotFoundError, PermissionError):
            if marker.stat().st_mtime < oldest:
                marker.unlink()


def _marker(session_id: str, agent_id: str, state: str) -> Path:
    """Return the path of the marker file for a reviewer in the given state."""
    return MARKER_FOLDER / f"{session_id}.{agent_id}.{state}"


def _running_reviewers(event: dict[str, Any]) -> set[str]:
    """Return the ids of the reviewers still running, without any already given up on."""
    return {
        task["id"]
        for task in event.get("background_tasks") or []
        if task.get("agent_type") == "python-test-class-reviewer"
        and task.get("status") == "running"
        and not _marker(event["session_id"], task["id"], "timed_out").exists()
    }


def _take_finished(session_id: str) -> list[str]:
    """Return the ids of the session's finished reviewers, and delete their markers.

    Deleting them means that the main reviewer is told about each one only once. On Windows, a
    marker that is still being written can't be deleted yet, so it is left for the next check.
    """
    finished = []

    for marker in sorted(MARKER_FOLDER.glob(f"{session_id}.*.finished")):
        with contextlib.suppress(PermissionError):
            marker.unlink()
            finished.append(marker.name.removeprefix(f"{session_id}.").removesuffix(".finished"))

    return finished


def _wait_for_reviewer(session_id: str, running: set[str], max_seconds: float) -> str | None:
    """Wait for a reviewer to finish and return what to tell the main one, or None if none will.

    A reviewer can finish just before the main one stops. It is no longer running then, but the
    main reviewer may not have its report yet, so the markers are checked first.
    """
    waiting_since = time.time()

    while not (finished := _take_finished(session_id)):
        if not running:
            return None

        if time.time() - waiting_since >= max_seconds:
            for agent_id in running:
                _marker(session_id, agent_id, "timed_out").touch()

            return TIMED_OUT.format(ids=", ".join(sorted(running)))

        time.sleep(POLL_SECONDS)

    return FINISHED.format(ids=", ".join(finished))


if __name__ == "__main__":
    main()
