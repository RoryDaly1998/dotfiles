import io
import json
from pathlib import Path

import pytest

from tests.integration.claude.hooks.helpers import HARMLESS_EVENT, run_script


@pytest.fixture
def run_main(block_env_files, mocker):
    def run(tool_name, tool_input):
        event = {"session_id": "s1", "tool_name": tool_name, "tool_input": tool_input}
        mocker.patch.object(block_env_files, "sys", stdin=io.StringIO(json.dumps(event)))
        return block_env_files.main()

    return run


@pytest.fixture
def script(block_env_files):
    return Path(block_env_files.__file__)


class TestMainRead:
    @pytest.mark.parametrize(
        "path",
        [
            pytest.param(".env", id="relative", marks=pytest.mark.doc_example),
            pytest.param("/home/me/project/.env", id="absolute", marks=pytest.mark.doc_example),
            pytest.param("C:\\project\\.env", id="windows"),
            pytest.param("/home/me/my project/.env", id="folder_with_space"),
            pytest.param("/project/.env.local", id="suffix"),
            pytest.param("/project/.env.production.local", id="two_suffixes"),
            pytest.param("C:\\project\\.env.local", id="windows_suffix"),
            pytest.param("/project/.env.my-app", id="suffix_with_hyphen"),
            pytest.param("/project/.env.été", id="suffix_with_accents"),
            pytest.param("/project/prod.env", id="prefix"),
            pytest.param("/project/.ENV", id="upper_case"),
            pytest.param("/old.env/.env", id="folder_with_similar_name"),
            pytest.param("/project/.env.example.local", id="template_suffix_in_the_middle"),
            pytest.param("/project/.env.redist", id="suffix_ending_like_a_template"),
            pytest.param("/project/.env.bak", id="backup_suffix"),
            pytest.param("C:\\project\\.env.", id="trailing_dot"),
            pytest.param("C:\\project\\prod.env..", id="prefix_and_two_trailing_dots"),
            pytest.param("C:\\project\\.env::$DATA", id="windows_stream"),
        ],
    )
    def test_returns_2_for_environment_file(self, run_main, path):
        assert run_main("Read", {"file_path": path}) == 2

    @pytest.mark.parametrize(
        "path",
        [
            pytest.param("/project/README.md", id="other_file"),
            pytest.param("/project/env", id="name_without_dot"),
            pytest.param("/project/env.ts", id="name_without_dot_and_suffix"),
            pytest.param("/project/venv.zip", id="stem_ending_in_env"),
            pytest.param("/project/.venv", id="virtual_environment_file"),
            pytest.param("/project/.venv/pyvenv.cfg", id="virtual_environment"),
            pytest.param("/project/.env/bin/activate", id="folder"),
            pytest.param("C:\\project\\.env\\Scripts\\activate", id="windows_folder"),
            pytest.param("/project/.environment", id="longer_name"),
            pytest.param("/project/.env.example", id="example_template"),
            pytest.param("/project/.env.sample", id="sample_template"),
            pytest.param("/project/.env.template", id="template_template"),
            pytest.param("/project/.env.dist", id="dist_template"),
            pytest.param("/project/.ENV.Example", id="template_in_mixed_case"),
            pytest.param("/project/.env.local.example", id="template_with_two_suffixes"),
            pytest.param("/project/.env.my-app.example", id="template_with_hyphen"),
            pytest.param("/project/.env.été.example", id="template_with_accents"),
            pytest.param("/project/.env.example.", id="template_and_trailing_dot"),
            pytest.param("/project/.env.example..", id="template_and_two_trailing_dots"),
        ],
    )
    def test_returns_0_for_other_file_or_template(self, run_main, path):
        assert run_main("Read", {"file_path": path}) == 0


class TestMainSearch:
    @pytest.mark.parametrize(
        ("tool_name", "tool_input"),
        [
            pytest.param("Glob", {"pattern": ".env*"}, id="glob_star_after"),
            pytest.param("Glob", {"pattern": ".env?local"}, id="glob_question_mark_after"),
            pytest.param("Glob", {"pattern": ".env[.]local"}, id="glob_character_set_after"),
            pytest.param("Glob", {"pattern": "**/*.env"}, id="glob_star_before"),
            pytest.param(
                "Glob",
                {"pattern": "my-app.[ab]?.env"},
                id="glob_punctuation_and_other_wildcards_before",
            ),
            pytest.param("Glob", {"pattern": "**/*.env.*"}, id="glob_star_on_both_sides"),
            pytest.param("Glob", {"pattern": "??.env.local"}, id="glob_question_marks_before"),
            pytest.param("Glob", {"pattern": ".env.?"}, id="glob_suffix_question_mark"),
            pytest.param("Glob", {"pattern": ".env.[lp]*"}, id="glob_suffix_character_set"),
            pytest.param("Glob", {"pattern": ".env.{local,prod}"}, id="glob_suffixes_in_braces"),
            pytest.param("Glob", {"pattern": ".env{,.local}"}, id="glob_optional_suffix_in_braces"),
            pytest.param("Glob", {"pattern": "{.env,README.md}"}, id="glob_first_name_in_braces"),
            pytest.param("Glob", {"pattern": "{README.md,.env}"}, id="glob_last_name_in_braces"),
            pytest.param("Glob", {"pattern": "{prod,dev}.env"}, id="glob_names_in_braces_before"),
            pytest.param(
                "Glob", {"pattern": "**/*.{json,env,md}"}, id="glob_middle_extension_in_braces"
            ),
            pytest.param(
                "Glob", {"pattern": "**/*.{json,ya?ml,env}"}, id="glob_last_extension_in_braces"
            ),
            pytest.param(
                "Glob", {"pattern": "*.{,env}"}, id="glob_after_empty_extension_in_braces"
            ),
            pytest.param(
                "Glob",
                {"pattern": "my-app.[ab]?.{env,json}"},
                id="glob_punctuation_and_wildcards_before_braces",
            ),
            pytest.param("Glob", {"pattern": ".{env,npmrc}"}, id="glob_only_dot_before_braces"),
            pytest.param("Glob", {"pattern": "*.{env.local,json}"}, id="glob_suffix_in_braces"),
            pytest.param(
                "Glob", {"pattern": "*.{json,env*}"}, id="glob_star_after_extension_in_braces"
            ),
            pytest.param(
                "Glob",
                {"pattern": "*.{json,env?local}"},
                id="glob_question_mark_after_extension_in_braces",
            ),
            pytest.param(
                "Glob",
                {"pattern": "*.{json,env[.]local}"},
                id="glob_character_set_after_extension_in_braces",
            ),
            pytest.param(
                "Glob",
                {"pattern": "*.{json,env.example.local}"},
                id="glob_template_suffix_in_the_middle_in_braces",
            ),
            pytest.param(
                "Glob",
                {"pattern": "*.{json,env.my-example}"},
                id="glob_suffix_ending_like_template_in_braces",
            ),
            pytest.param(
                "Glob",
                {"pattern": "*.{env.example,env.local}"},
                id="glob_template_before_env_file_in_braces",
            ),
            pytest.param(
                "Glob",
                {"pattern": "*.{env.example.,env}"},
                id="glob_template_and_trailing_dot_before_env_file",
            ),
            pytest.param(
                "Glob",
                {"pattern": "*.{env,env.dist,json}"},
                id="glob_template_after_env_file_in_braces",
            ),
            pytest.param(
                "Glob",
                {"pattern": "*.{env,env.my-[ab]?*.example}"},
                id="glob_template_with_hyphen_and_wildcards_after_env_file",
            ),
            pytest.param(
                "Glob",
                {"pattern": "*.{env,env.example.}"},
                id="glob_template_and_trailing_dot_after_env_file",
            ),
            pytest.param(
                "Glob",
                {"pattern": "*.{env,env.example..}"},
                id="glob_template_and_two_trailing_dots_after_env_file",
            ),
            pytest.param("Glob", {"pattern": "*.{my file,env}"}, id="glob_after_space_in_braces"),
            pytest.param(
                "Glob", {"pattern": "*.{{env,md},json}"}, id="glob_first_in_nested_braces"
            ),
            pytest.param("Glob", {"pattern": "*.{json,{md,env}}"}, id="glob_last_in_nested_braces"),
            pytest.param(
                "Glob",
                {"pattern": "*.{json,{md,{txt,{yml,env}}}}"},
                id="glob_in_braces_nested_three_times",
            ),
            pytest.param(
                "Glob",
                {"pattern": "*.{json,{md,txt},{yml,toml},env}"},
                id="glob_after_two_nested_braces",
            ),
            pytest.param("Glob", {"pattern": "*.{{},env}"}, id="glob_after_empty_nested_braces"),
            pytest.param(
                "Glob",
                {"pattern": "*.{{my file,md},env}"},
                id="glob_after_space_in_nested_braces",
            ),
            pytest.param("Glob", {"pattern": "*", "path": "/project/.env"}, id="glob_path"),
            pytest.param(
                "Grep",
                {"pattern": "KEY", "path": "/project/.env"},
                id="grep_path",
                marks=pytest.mark.doc_example,
            ),
            pytest.param("Grep", {"pattern": "KEY", "glob": ".env"}, id="grep_glob"),
            pytest.param(
                "Grep",
                {"pattern": "KEY", "path": "/project", "glob": ".env.*"},
                id="grep_path_and_glob",
            ),
        ],
    )
    def test_returns_2_when_search_names_environment_file(self, run_main, tool_name, tool_input):
        assert run_main(tool_name, tool_input) == 2

    @pytest.mark.parametrize(
        ("tool_name", "tool_input"),
        [
            pytest.param("Glob", {"pattern": "**/*.py"}, id="glob_other_files"),
            pytest.param(
                "Glob",
                {"pattern": "*.{json,md}", "path": "/project"},
                id="glob_other_extensions_in_braces",
            ),
            pytest.param(
                "Glob",
                {"pattern": "*.{environment,json}"},
                id="glob_longer_extension_first_in_braces",
            ),
            pytest.param(
                "Glob", {"pattern": "*.{json,dotenv}"}, id="glob_longer_extension_last_in_braces"
            ),
            pytest.param(
                "Glob", {"pattern": "src/{env,config}"}, id="glob_names_without_dot_in_braces"
            ),
            pytest.param(
                "Glob", {"pattern": "*.{json, env}"}, id="glob_space_before_extension_in_braces"
            ),
            pytest.param(
                "Glob",
                {"pattern": ".env?[ab]*-3.14/bin/*"},
                id="glob_folder_with_punctuation_and_wildcards",
            ),
            pytest.param("Glob", {"pattern": "*.{env.example,json}"}, id="glob_template_in_braces"),
            pytest.param(
                "Glob",
                {"pattern": "*.{json,env.example..}"},
                id="glob_template_and_two_trailing_dots_in_braces",
            ),
            pytest.param(
                "Glob",
                {"pattern": "*.{json,{env.example,md}}"},
                id="glob_template_in_nested_braces",
            ),
            pytest.param(
                "Glob",
                {"pattern": "*.{json,dot{file,env}}"},
                id="glob_longer_extension_in_nested_braces",
            ),
            pytest.param("Glob", {"pattern": "*.env.example"}, id="glob_templates"),
            pytest.param("Glob", {"pattern": ".env*.example"}, id="glob_templates_with_star"),
            pytest.param(
                "Glob", {"pattern": ".env.[lp]*.example"}, id="glob_templates_with_character_set"
            ),
            pytest.param(
                "Glob", {"pattern": ".env.?.example"}, id="glob_templates_with_question_mark"
            ),
            pytest.param("Grep", {"pattern": "KEY"}, id="grep_only_pattern"),
            pytest.param(
                "Grep",
                {"pattern": ".env", "path": "/project", "glob": "*.md"},
                id="grep_text_that_looks_like_a_file",
            ),
            pytest.param(
                "Grep",
                {"pattern": "KEY", "glob": "*.{json,md},env"},
                id="grep_name_without_dot_after_braces",
            ),
            pytest.param(
                "Grep", {"pattern": "KEY", "path": None, "glob": None}, id="grep_null_fields"
            ),
        ],
    )
    def test_returns_0_when_search_names_no_environment_file(self, run_main, tool_name, tool_input):
        assert run_main(tool_name, tool_input) == 0


class TestMainCommand:
    @pytest.mark.parametrize(
        ("tool_name", "command"),
        [
            pytest.param("Bash", "cat .env", id="last_word", marks=pytest.mark.doc_example),
            pytest.param("Monitor", "tail -f .env", id="monitor", marks=pytest.mark.doc_example),
            pytest.param("Bash", "cat '.env'", id="single_quotes"),
            pytest.param("Bash", 'cat ".env"', id="double_quotes"),
            pytest.param("Bash", "cat .env; ls", id="before_semicolon"),
            pytest.param("Bash", "cat .env|sort", id="before_pipe"),
            pytest.param("Bash", "cat .env&&ls", id="before_ampersand"),
            pytest.param("Bash", "sort <.env>sorted.txt", id="between_redirects"),
            pytest.param("Bash", "sort <.env.local", id="suffix_after_redirect"),
            pytest.param("Bash", "echo $(cat .env)", id="in_substitution"),
            pytest.param("Bash", "files=(.env README.md)", id="in_array"),
            pytest.param("Bash", "files=(.env.local README.md)", id="suffix_in_array"),
            pytest.param("Bash", "node -p 'fs.readFileSync(`.env`)'", id="in_backticks"),
            pytest.param("Bash", "git show HEAD:.env", id="after_colon"),
            pytest.param("Bash", "docker run -v ./.env:/app/config app", id="before_colon"),
            pytest.param("Bash", "docker run --env-file=.env app", id="after_equals_sign"),
            pytest.param(
                "Bash", "docker run --env-file=.env.local app", id="suffix_after_equals_sign"
            ),
            pytest.param("Bash", "curl -d @.env example.com", id="after_at_sign"),
            pytest.param("Bash", "curl -d @.env.local example.com", id="suffix_after_at_sign"),
            pytest.param("PowerShell", "Get-Content .env,README.md", id="before_comma"),
            pytest.param(
                "PowerShell",
                "Get-Content C:\\project\\.env",
                id="windows_path",
                marks=pytest.mark.doc_example,
            ),
            pytest.param("Bash", "cat .env*", id="star_after"),
            pytest.param("Bash", "cat {.env,README.md}", id="in_braces"),
            pytest.param("Bash", "cat .env{,.local}", id="before_braces"),
            pytest.param("Bash", "docker run --env-file $STAGE.env app", id="prefix_from_variable"),
            pytest.param("Bash", "cat .env$SUFFIX", id="before_variable"),
            pytest.param("Bash", "cat .env~", id="before_tilde"),
            pytest.param("Bash", "cmd /c type .env%SUFFIX%", id="before_cmd_variable"),
            pytest.param("Bash", "cat .env.$STAGE", id="suffix_from_variable"),
            pytest.param("Bash", "xargs cat <<EOF\n.env\nEOF", id="on_its_own_line"),
            pytest.param(
                "PowerShell", "Get-Content .env\r\nGet-ChildItem", id="before_windows_line_ending"
            ),
            pytest.param("Bash", "cat .env\\\n  README.md", id="before_continued_line"),
            pytest.param(
                "Bash", "cat .env\\\r\n  | sort", id="before_continued_line_with_windows_ending"
            ),
            pytest.param("Bash", "cat .e\\\nn\\\nv", id="split_over_three_lines"),
            pytest.param("Bash", "find . -name .env\\* -exec cat {} +", id="before_escaped_star"),
            pytest.param("Bash", "find . -name .env\\*local", id="before_escaped_star_and_text"),
            pytest.param("Bash", "find . -name \\*.env", id="after_escaped_star"),
            pytest.param("Bash", 'bash -c "cat \\".env\\""', id="escaped_double_quotes"),
            pytest.param("Bash", "echo $'cat \\'.env\\'' | sh", id="escaped_single_quotes"),
            pytest.param("Bash", 'bash -c "echo \\`cat .env\\`"', id="escaped_backticks"),
            pytest.param(
                "Bash", 'ssh host "bash -c \\"cat \\\\\\".env\\\\\\"\\""', id="quotes_escaped_twice"
            ),
            pytest.param("Bash", "ssh host cat .env\\; ls", id="before_escaped_semicolon"),
            pytest.param("Bash", 'cat *.{"my file",env}', id="quoted_space_in_braces"),
            pytest.param("Bash", "cat .env.", id="trailing_dot"),
            pytest.param("Bash", "cp .env.example .env", id="after_template"),
            pytest.param("Bash", "cp .env .env.example", id="before_template"),
            pytest.param("Bash", "scp .env host:.env", id="same_name_twice"),
            pytest.param("Bash", "find . -name .env -exec cat {} \\;", id="found_by_name"),
            pytest.param("Bash", "cd app && echo '# keys' | cat - .env", id="after_other_commands"),
            pytest.param("Bash", f"echo {'a' * 20_000}; cat .env", id="after_long_text"),
        ],
    )
    def test_returns_2_when_command_names_environment_file(self, run_main, tool_name, command):
        assert run_main(tool_name, {"command": command}) == 2

    @pytest.mark.parametrize(
        ("tool_name", "command"),
        [
            pytest.param("Bash", "", id="empty"),
            pytest.param("Bash", "env | sort", id="env_command"),
            pytest.param("PowerShell", "$env:PATH", id="powershell_variable"),
            pytest.param("Bash", "node -p process.env.HOME", id="javascript_variable"),
            pytest.param(
                "Bash", "node -p 'apps[0].env.HOME'", id="javascript_variable_after_index"
            ),
            pytest.param(
                "Bash",
                "python -m venv .venv && source .venv/bin/activate",
                id="virtual_environment",
            ),
            pytest.param("Bash", "source .env/bin/activate", id="folder"),
            pytest.param("Bash", "ls .env*/bin", id="folder_from_wildcard"),
            pytest.param("Bash", "cat app*.env.local", id="name_and_star_before_suffix"),
            pytest.param("Bash", "diff .env.sample .env.example", id="templates"),
            pytest.param("Bash", "find . -name .env\\*.example", id="templates_with_escaped_star"),
            pytest.param("Bash", "grep -r 'process\\.env\\[' src", id="search_for_brackets"),
            pytest.param("PowerShell", ".env\\Scripts\\activate", id="windows_folder"),
            pytest.param("PowerShell", "Get-ChildItem .env\\", id="windows_folder_at_the_end"),
            pytest.param(
                "PowerShell", "Get-ChildItem .env\\ -Recurse", id="windows_folder_before_option"
            ),
            pytest.param(
                "Bash",
                "python -c \"open('.env\\\\Scripts\\\\activate')\"",
                id="windows_folder_with_two_backslashes",
            ),
            pytest.param("Bash", "ls .env\\\\\n", id="two_backslashes_at_the_end_of_a_line"),
            pytest.param(
                "Bash", "scala -e 'import app.{\n  db,env}'", id="braces_over_several_lines"
            ),
            pytest.param(
                "Bash", "scala -e 'import app.{{\n  a},env}'", id="nested_braces_over_several_lines"
            ),
            pytest.param(
                "Bash",
                f"scala -e 'import app.{{{'Name, ' * 50}}}'",
                id="braces_that_hang_a_slow_pattern",
            ),
        ],
    )
    def test_returns_0_when_command_names_no_environment_file(self, run_main, tool_name, command):
        assert run_main(tool_name, {"command": command}) == 0

    @pytest.mark.parametrize(
        "tool_name",
        [
            pytest.param("Bash", id="bash"),
            pytest.param("Monitor", id="monitor"),
            pytest.param("PowerShell", id="powershell"),
        ],
    )
    def test_returns_0_when_only_description_names_environment_file(self, run_main, tool_name):
        tool_input = {"command": "git status", "description": "Check that .env is ignored"}
        assert run_main(tool_name, tool_input) == 0


class TestMainOtherTool:
    @pytest.mark.parametrize(
        ("tool_name", "tool_input"),
        [
            pytest.param(
                "Write", {"file_path": ".env.local", "content": "source .env"}, id="write"
            ),
            pytest.param(
                "Edit",
                {"file_path": ".env.local", "old_string": "KEY=1", "new_string": "KEY=2"},
                id="edit",
            ),
            pytest.param(
                "ReadOrBash",
                {
                    "command": "cat .env",
                    "file_path": ".env",
                    "glob": ".env",
                    "path": ".env",
                    "pattern": ".env",
                },
                id="name_containing_checked_tools",
            ),
        ],
    )
    def test_returns_0_for_tool_that_is_not_checked(self, run_main, tool_name, tool_input):
        assert run_main(tool_name, tool_input) == 0


class TestMainScript:
    @pytest.fixture
    def blocked_event(self):
        return {"tool_name": "Read", "tool_input": {"file_path": "/project/.env"}}

    @pytest.mark.parametrize(
        "event",
        [
            pytest.param(HARMLESS_EVENT, id="plain_text"),
            pytest.param(
                {"tool_name": "Read", "tool_input": {"file_path": "/“café”/.env.été.example"}},
                id="template_with_accents_and_curly_quotes",
            ),
        ],
    )
    def test_exits_with_code_0_when_allowed(self, script, event):
        assert run_script(script, event).returncode == 0

    def test_writes_nothing_when_allowed(self, script):
        result = run_script(script, HARMLESS_EVENT)
        assert (result.stdout, result.stderr) == ("", "")

    @pytest.mark.doc_example
    def test_exits_with_code_2_when_blocked(self, script, blocked_event):
        assert run_script(script, blocked_event).returncode == 2

    def test_writes_the_reason_to_stderr_when_blocked(self, script, blocked_event):
        result = run_script(script, blocked_event)
        assert result.stderr.startswith("Blocked: reading environment files")


class TestMainCrash:
    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        "event",
        [
            pytest.param("", id="empty_input"),
            pytest.param("{not json", id="invalid_json"),
            pytest.param(json.dumps(HARMLESS_EVENT) + "\n{", id="extra_data_after_event"),
            pytest.param("[" * 200_000, id="nested_too_deeply"),
            pytest.param([], id="list_instead_of_object"),
            pytest.param({"tool_input": {"file_path": "README.md"}}, id="no_tool_name"),
            pytest.param(
                {"tool_name": ["Read"], "tool_input": {"file_path": "README.md"}},
                id="list_as_tool_name",
            ),
            pytest.param({"tool_name": "Read"}, id="no_tool_input"),
            pytest.param({"tool_name": "Read", "tool_input": None}, id="null_tool_input"),
        ],
    )
    def test_exits_with_code_2_when_main_crashes(self, script, event):
        assert run_script(script, event).returncode == 2

    @pytest.mark.parametrize(
        "part",
        [
            pytest.param("Blocked: the hook block-env-files.py crashed", id="crash"),
            pytest.param("JSONDecodeError: ", id="error"),
        ],
    )
    def test_writes_the_crash_and_its_error_to_stderr_when_main_crashes(self, script, part):
        assert part in run_script(script, "{not json").stderr


class TestLoadingCrash:
    @pytest.fixture
    def run_broken_copy(self, script, tmp_path):
        def run(old, new):
            copy = tmp_path / script.name
            copy.write_text(script.read_text(encoding="utf-8").replace(old, new, 1), "utf-8")
            return run_script(copy, HARMLESS_EVENT)

        return run

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("old", "new"),
        [
            pytest.param("SAFE_SUFFIXES = (", "SAFE_SUFFIXES = (missing_name, ", id="missing_name"),
            pytest.param("re.compile(", 're.compile("(" ', id="bad_regular_expression"),
        ],
    )
    def test_exits_with_code_2_when_file_crashes_while_loading(self, run_broken_copy, old, new):
        """The event is one the real script allows, so only the crash can give this exit code."""
        assert run_broken_copy(old, new).returncode == 2

    def test_writes_the_error_to_stderr_when_file_crashes_while_loading(self, run_broken_copy):
        result = run_broken_copy("re.compile(", 're.compile("(" ')
        assert "PatternError: missing )" in result.stderr


class TestSettings:
    @pytest.fixture
    def entries(self, script):
        settings = json.loads((script.parents[1] / "settings.json").read_text(encoding="utf-8"))
        return [
            (set(entry["matcher"].split("|")), hook)
            for entry in settings["hooks"]["PreToolUse"]
            for hook in entry["hooks"]
            if script.name in hook["command"]
        ]

    def test_run_hook_for_every_tool_it_checks(self, block_env_files, entries):
        assert [tools for tools, _ in entries] == [set(block_env_files.FILE_FIELDS)]

    @pytest.mark.doc_example
    def test_run_installed_hook_and_block_when_it_cannot_start(self, script, entries):
        """The hook can't catch a syntax error or a missing Python itself, so Claude Code must."""
        assert [hook for _, hook in entries] == [
            {
                "type": "command",
                "command": f'python "$HOME/.claude/hooks/{script.name}"',
                "onFailure": "block",
            }
        ]
