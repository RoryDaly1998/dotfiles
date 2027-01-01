from claude.scripts.run_breaks import Target

######################################
### HELPERS FOR test_run_breaks.py ###
######################################


BATS_FILE = Target("bats", "tests/get.bats", "^get-a:")
NODE_FILE = Target("node", "tests/unit/get.test.mjs")
PESTER_FILE = Target("Pester", "tests/get.Tests.ps1", "get-a.*")
PYTEST_FILE = Target("pytest", "tests/unit/test_source.py")
PYTEST_TREE = Target("pytest", "tests/unit")


### HELPERS FOR TestRunTests ###


SUMMARY_HEADER = (
    b"=========================== short test summary info ===========================\n"
)
