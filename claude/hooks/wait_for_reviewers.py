"""Stop hook: keep python-test-reviewer running until the reviewers it woke have finished.

A reviewer woken with SendMessage runs in the background, and Claude Code doesn't wait for it.
python-test-class-reviewer runs "record" when it stops, which leaves a marker file.
python-test-reviewer runs "wait <seconds>" when it stops. That waits for the marker of every
reviewer still running, then sends the main reviewer back to read their reports. A reviewer that
doesn't finish in time isn't waited for again, unless it finishes later and is then woken again.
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

# Claude Code can still list a reviewer as running just after it stopped, so a marker this recent
# counts as finished. If the reviewer had in fact been woken again, the next stop waits for it.
RECENT_SECONDS = 10

REPORTED = (
    "Every reviewer you were waiting for has finished. Ignore any message that tells you to hand "
    "in your report now. First run one small Bash command (echo ok), because their reports reach "
    "you only around a tool call. Then read the reports and carry on. If a report still hasn't "
    "arrived, end your turn again to wait for it."
)
TIMED_OUT = (
    "These reviewers did not finish in time and won't be waited for again: {ids}. Run one small "
    "Bash command (echo ok) to receive any reports that did arrive. Then carry on, and say in "
    "your report which classes were not fully reviewed."
)


def main() -> None:
    """Record that a reviewer stopped, or wait for the ones still running."""
    event = json.load(sys.stdin)
    MARKER_FOLDER.mkdir(exist_ok=True)

    if sys.argv[1] == "record":
        _marker(event["agent_id"], "finished").touch()
        _marker(event["agent_id"], "timed_out").unlink(missing_ok=True)
        _delete_old_markers()
        return

    message = _wait_for_reviewers(_running_reviewers(event), float(sys.argv[2]))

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


def _has_finished(agent_id: str, waiting_since: float) -> bool:
    """Return whether a reviewer stopped after the wait began, or just before it."""
    marker = _marker(agent_id, "finished")
    return marker.exists() and marker.stat().st_mtime >= waiting_since - RECENT_SECONDS


def _marker(agent_id: str, state: str) -> Path:
    """Return the path of the marker file for a reviewer in the given state."""
    return MARKER_FOLDER / f"{agent_id}.{state}"


def _running_reviewers(event: dict[str, Any]) -> set[str]:
    """Return the ids of the reviewers still running, without any already given up on."""
    return {
        task["id"]
        for task in event.get("background_tasks") or []
        if task.get("agent_type") == "python-test-class-reviewer"
        and task.get("status") == "running"
        and not _marker(task["id"], "timed_out").exists()
    }


def _wait_for_reviewers(agent_ids: set[str], max_seconds: float) -> str | None:
    """Wait for the reviewers and return what to tell the main one, or None if there are none."""
    if not agent_ids:
        return None

    waiting_since = time.time()
    unfinished = agent_ids

    while unfinished := {i for i in unfinished if not _has_finished(i, waiting_since)}:
        if time.time() - waiting_since >= max_seconds:
            for agent_id in unfinished:
                _marker(agent_id, "timed_out").touch()

            return TIMED_OUT.format(ids=", ".join(sorted(unfinished)))

        time.sleep(POLL_SECONDS)

    return REPORTED


if __name__ == "__main__":
    main()
