import contextlib
import json
import os
import re
import subprocess
import sys

import pytest

from claude.scripts import run_breaks
from tests.helpers import build_break
from tests.integration.claude.scripts.helpers import SOURCES, UNUSABLE_BREAK, run_main


class TestMainProblems:
    @pytest.fixture
    def run(self, mocker):
        result = subprocess.CompletedProcess([], 1, "", "first line\nsecond line\n")
        return mocker.patch("claude.scripts.run_breaks.subprocess.run", return_value=result)

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("item", "message"),
        [
            pytest.param(
                build_break("bad", file="missing.py"),
                "bad: missing.py isn't the relative path of a file in",
                id="file_missing",
            ),
            pytest.param(
                build_break("bad", file="../source.py"),
                "bad: ../source.py isn't the relative path of a file in",
                id="file_outside_the_folder",
            ),
            pytest.param(
                build_break("bad", file="copy"),
                "bad: copy isn't the relative path of a file in",
                id="file_is_a_folder",
            ),
            pytest.param(
                build_break("bad", test_file="tests/unit/test_source.txt", filter="test_a"),
                "bad: no test tool runs tests/unit/test_source.txt",
                id="no_test_tool_with_filter",
            ),
            pytest.param(
                build_break("bad", test_file="tests/unit/test_sorce.py"),
                "bad: tests/unit/test_sorce.py isn't a file in",
                id="test_file_missing",
            ),
            pytest.param(
                build_break("bad", tree="unti"),
                "bad: tests/unti isn't a folder in",
                id="tree_missing",
            ),
            pytest.param(
                build_break("bad", old="missing"),
                "bad: the old text is in the file 0 times, not once",
                id="old_text_missing",
            ),
            pytest.param(
                build_break("bad", old="NUMBER + 1"),
                "bad: the old text is in the file 0 times, not once",
                id="old_text_in_another_case",
            ),
            pytest.param(
                build_break("bad", old="+ 1 "),
                "bad: the old text is in the file 0 times, not once",
                id="old_text_with_extra_space",
            ),
            pytest.param(
                build_break("bad", old="number"),
                "bad: the old text is in the file 2 times, not once",
                id="old_text_repeated",
            ),
            pytest.param(
                build_break("bad", old="number + 1", new="("),
                "bad: the broken file isn't valid: '\\(' was never closed",
                id="invalid_python",
            ),
            pytest.param(
                build_break("bad", old="def add_one(number):\n    ", new=""),
                "bad: the broken file isn't valid: 'return' outside function",
                id="python_that_cannot_be_compiled",
            ),
            pytest.param(
                build_break("bad", file="source.json", old="}", new=""),
                "bad: the broken file isn't valid: Expecting ',' delimiter",
                id="invalid_json",
            ),
            pytest.param(
                build_break("bad", file="source.json", new="1" * 5000),
                "bad: the broken file isn't valid: Exceeds the limit",
                id="json_number_with_too_many_digits",
            ),
            pytest.param(
                build_break("bad", old="number + 1", new="(number + 1)"),
                "bad: it doesn't change",
                id="same_meaning",
            ),
            pytest.param(
                build_break("bad", file="source.json", old=": 1", new=":1"),
                "bad: it doesn't change",
                id="same_meaning_in_json",
            ),
            pytest.param(
                build_break(
                    "bad",
                    file="source.json",
                    old='"number": 1, "text": "a"',
                    new='"text": "a", "number": 1',
                ),
                "bad: it doesn't change",
                id="same_meaning_in_json_in_another_order",
            ),
            pytest.param(
                build_break("bad", file="source.txt", old="é", new="é"),
                "bad: it doesn't change",
                id="same_non_ascii_text",
            ),
        ],
    )
    def test_exits_with_problem_of_unusable_break(self, tmp_path, item, message):
        with pytest.raises(SystemExit, match=message):
            run_main(tmp_path, build_break(), item)

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        "test_file",
        [
            pytest.param("tests/unit/test_source.txt", id="text_file"),
            pytest.param("tests/source.sh", id="shell_script"),
            pytest.param("tests/source.ps1", id="powershell_script"),
            pytest.param("tests/source.Tests.ps1.txt", id="text_after_powershell_ending"),
            pytest.param("tests/source.js", id="javascript"),
            pytest.param("tests/latest.js", id="javascript_name_that_ends_in_test"),
            pytest.param("tests/source.test.tsx", id="tsx"),
        ],
    )
    def test_exits_with_problem_of_test_file_that_no_tool_runs(self, tmp_path, test_file):
        message = re.escape(f"bad: no test tool runs {test_file}")
        with pytest.raises(SystemExit, match=message):
            run_main(tmp_path, build_break("bad", test_file=test_file))

    @pytest.mark.parametrize("runs", [pytest.param(0, id="zero"), pytest.param(-1, id="negative")])
    def test_exits_with_problem_of_too_few_runs(self, tmp_path, runs):
        with pytest.raises(SystemExit, match="bad: runs must be at least 1"):
            run_main(tmp_path, build_break("bad", runs=runs))

    @pytest.mark.parametrize(
        ("file_name", "tool"),
        [
            pytest.param("test_source.py", "pytest", id="py"),
            pytest.param("source.test.js", "node", id="js"),
            pytest.param("source.test.mjs", "node", id="mjs"),
            pytest.param("source.test.cjs", "node", id="cjs"),
            pytest.param("source.test.ts", "node", id="ts"),
            pytest.param("source.test.mts", "node", id="mts"),
            pytest.param("source.test.cts", "node", id="cts"),
        ],
    )
    def test_exits_with_problem_of_filter_for_tool_without_one(self, tmp_path, file_name, tool):
        item = build_break("bad", test_file=f"tests/{file_name}", filter="a")
        with pytest.raises(SystemExit, match=f"bad: {tool} tests can't have a filter"):
            run_main(tmp_path, item)

    @pytest.mark.parametrize(
        ("file", "command"),
        [
            pytest.param("source.sh", ["bash", "-n"], id="sh"),
            pytest.param(
                "source.ps1",
                [
                    run_breaks.POWERSHELL,
                    "-NoProfile",
                    "-Command",
                    run_breaks.POWERSHELL_CHECK,
                ],
                id="ps1",
            ),
            pytest.param("source.min.js", run_breaks.NODE_COMMAND, id="js"),
            pytest.param("source.mjs", run_breaks.NODE_COMMAND, id="mjs"),
            pytest.param("source.cjs", run_breaks.NODE_COMMAND, id="cjs"),
            pytest.param("source.ts", [*run_breaks.NODE_COMMAND, "typescript"], id="ts"),
            pytest.param("source.mts", [*run_breaks.NODE_COMMAND, "typescript"], id="mts"),
            pytest.param("source.cts", [*run_breaks.NODE_COMMAND, "typescript"], id="cts"),
        ],
    )
    def test_sends_broken_text_to_syntax_checker_once(self, tmp_path, run, file, command):
        """The mark at the start of the file must not be sent, because PowerShell can refuse it."""
        (tmp_path / file).write_text("\ufeffcafé 1", encoding="utf-8")
        with contextlib.suppress(SystemExit):
            run_main(tmp_path, build_break("bad", file=file))
        run.assert_called_once_with(
            command, input="café 2", capture_output=True, text=True, encoding="utf-8"
        )

    @pytest.mark.doc_example
    def test_exits_with_every_line_that_syntax_checker_prints(self, tmp_path, run):
        (tmp_path / "source.sh").write_text("1", encoding="utf-8")
        message = "bad: the broken file isn't valid: first line\nsecond line"
        with pytest.raises(SystemExit, match=rf"{message}\Z"):
            run_main(tmp_path, build_break("bad", file="source.sh"))

    def test_exits_without_problem_of_break_that_syntax_checker_accepts(self, tmp_path, run):
        """A checker can print a warning about code that is valid."""
        run.return_value.returncode = 0
        (tmp_path / "source.sh").write_text("1", encoding="utf-8")
        message = "Fix these first:\nbad: it doesn't change what the file does"
        with pytest.raises(SystemExit, match=f"{message}$"):
            run_main(tmp_path, build_break(file="source.sh"), UNUSABLE_BREAK)

    @pytest.mark.parametrize(
        ("breaks", "arguments", "problems"),
        [
            pytest.param(
                [
                    build_break(),
                    build_break("json", file="source.json"),
                    build_break("json_type", file="source.json", new="true"),
                    build_break("one_run", runs=1),
                    build_break("several_runs", runs=2),
                    build_break("text_case", file="source.txt", old="café", new="Café"),
                    build_break("text_layout", file="source.txt", new="1 "),
                    build_break("whole_tests_folder", tree="."),
                    UNUSABLE_BREAK,
                ],
                ["caught_before", "2"],
                ["bad: it doesn't change what the file does"],
                id="usable_breaks",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                [build_break(file="copy/[...name].jsonl"), UNUSABLE_BREAK],
                ["caught_before", "2"],
                ["bad: it doesn't change what the file does"],
                id="usable_break_in_path_with_dots_and_parts_of_other_endings",
            ),
            pytest.param(
                [
                    build_break("bats", test_file="tests/source.bats", filter="^a: "),
                    build_break("node", test_file="tests/source.test.mjs"),
                    build_break("Pester", test_file="tests/source.Tests.ps1", filter="a.*"),
                    build_break("pytest", filter=""),
                    UNUSABLE_BREAK,
                ],
                ["caught_before", "2"],
                ["bad: it doesn't change what the file does"],
                id="usable_breaks_of_every_tool",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                [UNUSABLE_BREAK],
                ["caught_before", "1"],
                ["bad: it doesn't change what the file does"],
                id="one_process",
            ),
            pytest.param(
                [UNUSABLE_BREAK],
                ["caught_after", "2", "--final"],
                ["bad: it doesn't change what the file does"],
                id="final",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                [build_break("other", new="1"), UNUSABLE_BREAK],
                ["caught_after", "12", "--final", "bad"],
                ["bad: it doesn't change what the file does"],
                id="name_after_final",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                [build_break("other", new="1"), UNUSABLE_BREAK, build_break("worse", new="1")],
                ["caught_after", "2", "bad", "--final", "worse"],
                [
                    "bad: it doesn't change what the file does",
                    "worse: it doesn't change what the file does",
                ],
                id="names_around_final",
            ),
            pytest.param(
                [
                    build_break("worse", new="1"),
                    UNUSABLE_BREAK,
                    build_break("ba", new="1"),
                    build_break("bad_2", new="1"),
                ],
                ["caught_before", "2", "bad", "worse", "bad"],
                [
                    "worse: it doesn't change what the file does",
                    "bad: it doesn't change what the file does",
                ],
                id="each_named_break_checked_once",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                [build_break(new="1")],
                ["caught_before", "2", "First", "fir", " first ", ""],
                [f"{name}: no break has this name" for name in ("First", "fir", " first ", "")],
                id="names_that_are_only_similar",
            ),
            pytest.param(
                [build_break(), build_break("second"), build_break("second")],
                ["caught_before", "2", "first"],
                ["second: used more than once"],
                id="repeated_name_of_break_that_is_not_named",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                [build_break(name) for name in "fffeeddccbbaa"],
                ["caught_before", "2"],
                [f"{name}: used more than once" for name in "abcdef"],
                id="several_repeated_names",
                marks=pytest.mark.doc_example,
            ),
            pytest.param(
                [UNUSABLE_BREAK, build_break(), build_break()],
                ["caught_before", "2", "bad", "first", "unknown"],
                [
                    "unknown: no break has this name",
                    "first: used more than once",
                    "bad: it doesn't change what the file does",
                ],
                id="every_kind_of_problem",
            ),
        ],
    )
    def test_exits_with_only_the_problems_found(self, tmp_path, breaks, arguments, problems):
        message = "\n".join(["Nothing was run. Fix these first:", *problems])
        with pytest.raises(SystemExit, match=f"^{re.escape(message)}$"):
            run_main(tmp_path, *breaks, arguments=arguments)

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        "path",
        [
            pytest.param("{folder}/source.py", id="absolute"),
            pytest.param("../{folder.name}/source.py", id="through_the_parent"),
        ],
    )
    def test_exits_with_problem_of_other_path_to_a_file_in_the_folder(self, tmp_path, path):
        """The break would change the original file and not the one in the copy."""
        item = build_break(file=path.format(folder=tmp_path), new="1")
        message = re.escape(f"isn't the relative path of a file in {tmp_path}")
        with pytest.raises(SystemExit, match=f"{message}$"):
            run_main(tmp_path, item)

    @pytest.mark.doc_example
    def test_leaves_files_unchanged_when_one_break_is_unusable(self, tmp_path):
        breaks = [build_break(), UNUSABLE_BREAK]
        with contextlib.suppress(SystemExit):
            run_main(tmp_path, *breaks)
        paths = [path for path in tmp_path.rglob("*") if path.is_file()]
        files = {
            path.relative_to(tmp_path).as_posix(): path.read_text(encoding="utf-8")
            for path in paths
        }
        assert files == SOURCES | {"breaks.json": json.dumps(breaks)}

    def test_makes_no_temporary_folder_when_one_break_is_unusable(
        self, tmp_path, tmp_path_factory, mocker
    ):
        folder = tmp_path_factory.mktemp("temporary")
        mocker.patch("claude.scripts.run_breaks.tempfile.tempdir", str(folder))
        with contextlib.suppress(SystemExit):
            run_main(tmp_path, build_break(), UNUSABLE_BREAK)
        assert not list(folder.iterdir())

    @pytest.mark.parametrize(
        ("arguments", "message"),
        [
            pytest.param(["caught_before"], "are required: processes", id="processes_missing"),
            pytest.param(["caught", "2"], "argument field: invalid choice", id="unknown_field"),
            pytest.param(
                ["caught_before", "1.5"],
                "argument processes: invalid int value",
                id="processes_not_a_whole_number",
            ),
            pytest.param(
                ["caught_before", "0"],
                "argument processes: must be at least 1",
                id="no_processes",
            ),
            pytest.param(
                ["caught_before", "-1"],
                "argument processes: must be at least 1",
                id="negative_processes",
            ),
            pytest.param(
                ["caught_before", "2", "--finl"],
                "unrecognized arguments: --finl",
                id="unknown_option",
            ),
        ],
    )
    def test_prints_what_is_wrong_with_the_arguments(self, tmp_path, capsys, arguments, message):
        with contextlib.suppress(SystemExit):
            run_main(tmp_path, UNUSABLE_BREAK, arguments=arguments)
        assert message in capsys.readouterr().err


class TestMainSyntax:
    @pytest.mark.parametrize(
        ("file", "new"),
        [
            pytest.param("source.js", "const é = '😀'\nexport default é", id="javascript_module"),
            pytest.param(
                "source.js", "\ufeff#!/usr/bin/env node\nlet a", id="javascript_byte_order_mark"
            ),
            pytest.param("source.js", "module.exports = require('fs')", id="javascript_commonjs"),
            pytest.param(
                "source.ts", "const a: number = 1\nexport type { B } from 'b'", id="typescript"
            ),
            pytest.param("source.ps1", "param($a)\nif ($a) { 'é' }", id="powershell"),
            pytest.param(
                "source.ps1",
                "\ufeff# it's\nfunction get-a { 'é' }",
                id="powershell_byte_order_mark",
            ),
        ],
    )
    def test_exits_without_problem_of_valid_code(self, tmp_path, file, new):
        (tmp_path / file).write_text("1", encoding="utf-8")
        message = "Fix these first:\nbad: it doesn't change what the file does"
        with pytest.raises(SystemExit, match=f"{message}$"):
            run_main(tmp_path, build_break(file=file, new=new), UNUSABLE_BREAK)

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("file", "new", "message"),
        [
            pytest.param("source.js", "const a = ;", "Unexpected token ';'", id="javascript"),
            pytest.param("source.js", "const a: number = 1", "Missing init", id="types_in_js"),
            pytest.param(
                "source.ts", "const a: number = ;", "Expression expected", id="typescript"
            ),
            pytest.param(
                "source.ts",
                "let a: B\nlet a: B",
                "already been declared",
                id="typescript_name_declared_twice",
            ),
            pytest.param("source.ps1", "'a'\n'b' é", "Unexpected token 'é'", id="powershell"),
        ],
    )
    def test_exits_with_what_is_wrong_with_the_syntax(self, tmp_path, file, new, message):
        (tmp_path / file).write_text("1", encoding="utf-8")
        message = f"bad: the broken file isn't valid: .*{re.escape(message)}"
        with pytest.raises(SystemExit, match=message):
            run_main(tmp_path, build_break("bad", file=file, new=new))


class TestMainScript:
    @pytest.fixture
    def run_script(self, tmp_path):
        breaks = json.dumps([build_break("café", old="missing")], ensure_ascii=False)
        (tmp_path / "breaks.json").write_text(breaks, encoding="utf-8")
        (tmp_path / "copy" / "tests" / "unit").mkdir(parents=True)
        (tmp_path / "copy" / "source.py").touch()
        (tmp_path / "copy" / "tests" / "unit" / "test_source.py").touch()
        return lambda *arguments: subprocess.run(
            [sys.executable, run_breaks.__file__, *arguments],
            cwd=tmp_path,
            env=os.environ | {"NO_COLOR": "1"},
            capture_output=True,
            encoding="utf-8",
        )

    def test_prints_help_with_both_fields(self, run_script):
        assert "{caught_before,caught_after}" in run_script("--help").stdout

    def test_prints_problem_of_unusable_break(self, run_script):
        assert run_script("breaks.json", "copy", "caught_before", "2").stderr.splitlines() == [
            "Nothing was run. Fix these first:",
            "café: the old text is in the file 0 times, not once",
        ]

    @pytest.mark.parametrize(
        ("breaks", "folder"),
        [
            pytest.param("not_there", "copy", id="breaks_file"),
            pytest.param("breaks.json", "not_there", id="folder"),
        ],
    )
    def test_prints_path_that_does_not_exist(self, run_script, breaks, folder):
        assert "not_there" in run_script(breaks, folder, "caught_before", "2").stderr

    @pytest.mark.parametrize(
        ("processes", "code"),
        [
            pytest.param("2", 1, id="unusable_break"),
            pytest.param("two", 2, id="wrong_argument"),
        ],
    )
    def test_exits_with_code_that_shows_failure(self, run_script, processes, code):
        assert run_script("breaks.json", "copy", "caught_before", processes).returncode == code
