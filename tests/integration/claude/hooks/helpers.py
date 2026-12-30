import json
import subprocess
import sys

from tests.helpers import FakeClock


def run_script(script, event, *arguments, env=None):
    text = event if isinstance(event, str) else json.dumps(event, ensure_ascii=False)
    return subprocess.run(
        [sys.executable, script, *arguments],
        input=text,
        capture_output=True,
        encoding="utf-8",
        timeout=30,
        env=env,
    )


###########################################
### HELPERS FOR test_block_env_files.py ###
###########################################


HARMLESS_EVENT = {"tool_name": "Read", "tool_input": {"file_path": "README.md"}}


##############################################
### HELPERS FOR test_wait_for_reviewers.py ###
##############################################


class ScheduledClock(FakeClock):
    def __init__(self):
        super().__init__()
        self.actions = {}

    def sleep(self, seconds):
        super().sleep(seconds)
        self.actions.pop(self.now, lambda: None)()
