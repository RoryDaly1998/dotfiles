class FakeClock:
    def __init__(self):
        self.now = START

    def sleep(self, seconds):
        self.now += seconds

    def time(self):
        return self.now


def build_break(name="first", **changes):
    return {
        "name": name,
        "tree": "unit",
        "file": "source.py",
        "test_file": "tests/unit/test_source.py",
        "old": "1",
        "new": "2",
    } | changes


def build_reviewer_task(task_id, **changes):
    return {
        "id": task_id,
        "type": "subagent",
        "status": "running",
        "agent_type": "python-test-class-reviewer",
    } | changes


SHELL_TASK = {"id": "shell", "type": "shell", "status": "running", "command": "npm run dev"}
START = 1_000_000_000
