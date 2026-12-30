######################################
### HELPERS FOR test_run_breaks.py ###
######################################


def build_break(name="first", **changes):
    return {
        "name": name,
        "tree": "unit",
        "file": "source.py",
        "test_file": "tests/unit/test_source.py",
        "old": "1",
        "new": "2",
    } | changes
