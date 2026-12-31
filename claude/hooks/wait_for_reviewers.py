"""Stop hook: keep python-test-reviewer running, and wake it each time a reviewer finishes.

The reviewers run in the background, and Claude Code doesn't keep python-test-reviewer running until
they finish. python-test-class-reviewer runs "record" when it stops, which leaves a marker file.
python-test-reviewer runs "wait <seconds>" when it stops. That waits for the next marker, deletes it
and sends the main reviewer back to read the report. If no reviewer finishes in time, it sends the
main reviewer back to run one command and then wait again.

The wait must be shorter than 10 minutes, because Claude Code stops an agent that shows no activity
for that long. That also ends a reviewer that is stuck, so there is no limit on the waits in total.
"""

import contextlib
import json
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

MARKER_FOLDER = Path(tempfile.gettempdir()) / "claude_reviewer_markers"
POLL_SECONDS = 1

FINISHED = (
    "These reviewers have finished: {ids}. Ignore any message that tells you to hand in your "
    "report now. If you haven't read their reports yet, run one small Bash command (echo ok) to "
    "receive them, because reports reach you only around a tool call. Then carry on, and start the "
    "next reviewer if there is one. When you can only wait, end your turn again."
)
# Claude Code lets an agent stop once a hook has held it 8 times in a row without a tool call, so
# the command is needed even when there is nothing to receive.
STILL_WAITING = (
    "No reviewer has finished yet. Ignore any message that tells you to hand in your report now. "
    "Always run one small Bash command (echo ok), which also tells you if a reviewer has failed. "
    "If one has, deal with it as your instructions say. Then end your turn again to keep waiting."
)


def main() -> None:
    """Record that a reviewer stopped, or wait for the next one to finish."""
    event = json.load(sys.stdin)
    session_id = event["session_id"]
    MARKER_FOLDER.mkdir(exist_ok=True)

    if sys.argv[1] == "record":
        (MARKER_FOLDER / f"{session_id}.{event['agent_id']}.finished").touch()
        return

    message = _wait_for_reviewer(session_id, _is_reviewer_running(event), float(sys.argv[2]))

    if message:
        print(json.dumps({"decision": "block", "reason": message}))


def _finished_markers(session_id: str) -> list[Path]:
    """Return the markers of the session's finished reviewers, in order."""
    return sorted(MARKER_FOLDER.glob(f"{session_id}.*.finished"))


def _is_reviewer_running(event: dict[str, Any]) -> bool:
    """Return whether any reviewer is still running."""
    return any(
        task.get("agent_type") == "python-test-class-reviewer" and task.get("status") == "running"
        for task in event.get("background_tasks") or []
    )


def _take_finished(session_id: str) -> list[str]:
    """Return the ids of the session's finished reviewers, and delete their markers.

    Deleting them means that the main reviewer is told about each one only once. On Windows, a
    marker that is still being written can't be deleted yet, so it is left for the next check. One
    that is already gone was taken by another hook, so it is left out.
    """
    finished = []

    for marker in _finished_markers(session_id):
        with contextlib.suppress(FileNotFoundError, PermissionError):
            marker.unlink()
            finished.append(marker.name.removeprefix(f"{session_id}.").removesuffix(".finished"))

    return finished


def _wait_for_reviewer(session_id: str, running: bool, max_seconds: float) -> str | None:
    """Wait for a reviewer to finish and return what to tell the main one, or None if none will.

    A reviewer can finish just before the main one stops. It is no longer running then, but the
    main reviewer may not have its report yet, so the markers are checked first. A marker that
    can't be deleted yet is waited for too, even if nobody is running.
    """
    waiting_since = time.time()

    while not (finished := _take_finished(session_id)):
        if not running and not _finished_markers(session_id):
            return None

        if time.time() - waiting_since >= max_seconds:
            return STILL_WAITING if running else None

        time.sleep(POLL_SECONDS)

    return FINISHED.format(ids=", ".join(finished))


if __name__ == "__main__":
    main()
