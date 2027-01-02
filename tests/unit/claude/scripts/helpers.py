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


SUMMARY_HEADER = b"======= short test summary info =======\n"


### HELPERS FOR TestSyntaxError ###


NODE_SCRIPT = """
let text = require("fs").readFileSync(0, "utf8")
try {
  if (process.argv[1] === "typescript") text = require("module").stripTypeScriptTypes(text)
  new (require("vm").SourceTextModule)(text)
} catch (error) {
  console.error(error.message)
  process.exitCode = 1
}
"""
POWERSHELL_SCRIPT = """
$problems = $null
$text = [Console]::In.ReadToEnd()
[void][Management.Automation.Language.Parser]::ParseInput($text, [ref]$null, [ref]$problems)
$problems | ForEach-Object { [Console]::Error.WriteLine($_.Message) }
exit $problems.Count
"""
