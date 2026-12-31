import contextlib
import importlib
import io
import sys
import types

import pytest


class TestBlockOnCrash:
    @pytest.fixture
    def exit_process(self, block_env_files, mocker):
        return mocker.patch.object(block_env_files, "os")._exit

    @pytest.mark.parametrize(
        "part",
        [
            pytest.param(b"Blocked", id="decision"),
            pytest.param(b"block-env-files.py crashed", id="hook_name"),
            pytest.param(b"ValueError: bad input", id="error"),
        ],
    )
    def test_writes_decision_hook_name_and_error_to_stderr_before_exiting(
        self, block_env_files, exit_process, mocker, part
    ):
        """os._exit throws away any output that is still waiting to be written."""
        output = io.BytesIO()
        written = []
        mocker.patch.object(block_env_files, "sys", stderr=io.TextIOWrapper(output))
        exit_process.side_effect = lambda code: written.append(output.getvalue())
        block_env_files._block_on_crash(ValueError, ValueError("bad input"), None)
        assert part in written[0]

    @pytest.mark.doc_example
    @pytest.mark.parametrize(
        ("error", "traceback"),
        [
            pytest.param(
                ValueError("bad input"),
                types.TracebackType(None, sys._getframe(), 0, 1),
                id="error_with_traceback",
            ),
            pytest.param(KeyboardInterrupt(), None, id="interrupt_without_message_or_traceback"),
        ],
    )
    def test_exits_with_code_2(self, block_env_files, exit_process, error, traceback):
        block_env_files._block_on_crash(type(error), error, traceback)
        exit_process.assert_called_once_with(2)

    @pytest.mark.doc_example
    def test_is_set_as_excepthook_before_rest_of_file_loads(self, block_env_files, mocker):
        mocker.patch.object(block_env_files.re, "escape", side_effect=RuntimeError)
        with contextlib.suppress(RuntimeError):
            importlib.reload(block_env_files)
        assert sys.excepthook is block_env_files._block_on_crash


class TestMain:
    @pytest.fixture
    def load_event(self, block_env_files, mocker):
        return mocker.patch.object(block_env_files, "json").load

    @pytest.fixture
    def names_env_file(self, block_env_files, mocker):
        return mocker.patch.object(block_env_files, "_names_env_file", return_value=False)

    @pytest.mark.usefixtures("names_env_file")
    def test_calls_json_load_with_stdin(self, block_env_files, load_event):
        load_event.return_value = {"tool_name": "Read", "tool_input": {}}
        block_env_files.main()
        load_event.assert_called_once_with(sys.stdin)

    def test_propagates_error_from_json_load(self, block_env_files, load_event):
        load_event.side_effect = ValueError("not JSON")
        with pytest.raises(ValueError, match="not JSON"):
            block_env_files.main()

    @pytest.mark.parametrize(
        ("event", "error", "message"),
        [
            pytest.param(None, TypeError, "NoneType", id="null_event"),
            pytest.param(
                {"tool_input": {"file_path": "README.md"}}, KeyError, "tool_name", id="no_tool_name"
            ),
            pytest.param({"tool_name": "Read"}, KeyError, "tool_input", id="no_tool_input"),
            pytest.param(
                {"tool_name": "Read", "tool_input": None},
                AttributeError,
                "NoneType",
                id="null_tool_input",
            ),
        ],
    )
    def test_raises_error_for_malformed_event(
        self, block_env_files, load_event, event, error, message
    ):
        """An event that can't be understood must reach the crash handler, not be allowed."""
        load_event.return_value = event
        with pytest.raises(error, match=message):
            block_env_files.main()

    @pytest.mark.parametrize(
        ("tool_name", "tool_input", "checked"),
        [
            pytest.param("Bash", {"command": "ls", "description": "List files"}, ["ls"], id="bash"),
            pytest.param("Glob", {"pattern": "*.py"}, ["", "*.py"], id="glob_without_path"),
            pytest.param(
                "Glob",
                {"pattern": "*.py", "path": "src"},
                ["src", "*.py"],
                id="glob_with_every_field",
            ),
            pytest.param("Grep", {"pattern": "text"}, ["", ""], id="grep_without_optional_fields"),
            pytest.param(
                "Grep",
                {"pattern": "text", "path": "src", "glob": "*.md"},
                ["src", "*.md"],
                id="grep_with_every_field",
            ),
            pytest.param(
                "Monitor", {"command": "ls", "description": "List files"}, ["ls"], id="monitor"
            ),
            pytest.param(
                "PowerShell",
                {"command": "dir", "description": "List files"},
                ["dir"],
                id="powershell",
            ),
            pytest.param("Read", {"file_path": "README.md", "limit": 5}, ["README.md"], id="read"),
            pytest.param(
                "Write", {"file_path": "README.md", "content": "text"}, [], id="other_tool"
            ),
        ],
    )
    def test_calls_names_env_file_with_each_field_that_names_files(
        self, block_env_files, load_event, names_env_file, tool_name, tool_input, checked
    ):
        load_event.return_value = {"tool_name": tool_name, "tool_input": tool_input}
        block_env_files.main()
        assert [call.args[0] for call in names_env_file.call_args_list] == checked

    @pytest.mark.parametrize(
        "value",
        [
            pytest.param(None, id="null"),
            pytest.param(5, id="number"),
            pytest.param(["a", "b"], id="list"),
        ],
    )
    def test_calls_names_env_file_with_string_for_any_value(
        self, block_env_files, load_event, names_env_file, value
    ):
        load_event.return_value = {"tool_name": "Read", "tool_input": {"file_path": value}}
        block_env_files.main()
        names_env_file.assert_called_once_with(str(value))

    def test_prints_reason_to_stderr_when_a_field_names_an_env_file(
        self, block_env_files, load_event, names_env_file, capsys
    ):
        load_event.return_value = {"tool_name": "Read", "tool_input": {}}
        names_env_file.return_value = True
        block_env_files.main()
        assert "Blocked: reading environment files" in capsys.readouterr().err

    @pytest.mark.parametrize(
        ("results", "expected"),
        [
            pytest.param([False, False], 0, id="no_field"),
            pytest.param([True, False], 2, id="first_field", marks=pytest.mark.doc_example),
            pytest.param([False, True], 2, id="last_field", marks=pytest.mark.doc_example),
            pytest.param([True, True], 2, id="every_field", marks=pytest.mark.doc_example),
        ],
    )
    def test_returns_2_only_when_a_field_names_an_env_file(
        self, block_env_files, load_event, names_env_file, results, expected
    ):
        load_event.return_value = {"tool_name": "Glob", "tool_input": {}}
        names_env_file.side_effect = results
        assert block_env_files.main() == expected

    @pytest.mark.usefixtures("names_env_file")
    def test_prints_nothing_when_no_field_names_an_env_file(
        self, block_env_files, load_event, capsys
    ):
        load_event.return_value = {"tool_name": "Read", "tool_input": {}}
        block_env_files.main()
        assert capsys.readouterr() == ("", "")


class TestNamesEnvFile:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            pytest.param("", False, id="empty"),
            pytest.param("README.md", False, id="other_file"),
            pytest.param("env", False, id="name_without_dot"),
            pytest.param("env.py", False, id="name_without_dot_and_suffix"),
            pytest.param("$env:PATH", False, id="powershell_variable"),
            pytest.param("venv.zip", False, id="name_ending_in_env"),
            pytest.param("process.env.HOME", False, id="env_in_the_middle"),
            pytest.param("process?.env.HOME", False, id="env_after_question_mark"),
            pytest.param("apps[0].env.HOME", False, id="env_after_brackets"),
            pytest.param("from ..env.config import x", False, id="env_after_two_dots"),
            pytest.param(".env.local", True, id="suffix"),
            pytest.param(".env.production.local", True, id="two_suffixes"),
            pytest.param(".env.bak", True, id="backup_suffix"),
            pytest.param(".env.my-app", True, id="suffix_with_hyphen"),
            pytest.param(".env.été", True, id="suffix_with_accents"),
            pytest.param(".env.*", True, id="suffix_star"),
            pytest.param(".env.?", True, id="suffix_question_mark"),
            pytest.param(".env.[lp]*", True, id="suffix_character_set"),
            pytest.param("*.env.local", True, id="star_before_suffix"),
            pytest.param("app*.env.local", False, id="name_and_star_before_suffix"),
            pytest.param("??.env.local", True, id="two_question_marks_before_suffix"),
            pytest.param(".env.{local,prod}", True, id="suffixes_in_braces"),
            pytest.param(".env", True, id="base_name", marks=pytest.mark.doc_example),
            pytest.param(".env.", True, id="trailing_dot"),
            pytest.param("prod.env", True, id="prefix"),
            pytest.param("prod.env..", True, id="prefix_and_two_trailing_dots"),
            pytest.param("my-app.prod.env", True, id="prefix_with_hyphen_and_dot"),
            pytest.param("*.env", True, id="star_prefix"),
            pytest.param("[a-z]*.env", True, id="character_set_prefix"),
            pytest.param("app?.env", True, id="question_mark_at_end_of_prefix"),
            pytest.param(".env*", True, id="star_after"),
            pytest.param(".env?local", True, id="question_mark_after"),
            pytest.param(".env[.]local", True, id="character_set_after"),
            pytest.param(".env*my-ap?*", True, id="star_and_more_wildcards_after"),
            pytest.param("*.{env}", True, id="only_extension_in_braces"),
            pytest.param("*.{env,json}", True, id="first_extension_in_braces"),
            pytest.param("*.{json,env}", True, id="last_extension_in_braces"),
            pytest.param("*.{json,ENV}", True, id="upper_case_extension_in_braces"),
            pytest.param("*.{,env}", True, id="after_nothing_in_braces"),
            pytest.param("*.{json,md,env,txt}", True, id="middle_extension_in_braces"),
            pytest.param("prod.{env,json}", True, id="prefix_before_braces"),
            pytest.param(".{env,gitignore}", True, id="nothing_before_braces"),
            pytest.param("*.{env.local,json}", True, id="suffix_first_in_braces"),
            pytest.param("*.{json,env.*}", True, id="suffix_star_last_in_braces"),
            pytest.param("*.{json,env*}", True, id="star_after_extension_in_braces"),
            pytest.param("*.{json,env?local}", True, id="question_mark_after_extension_in_braces"),
            pytest.param(
                "*.{json,env[.]local}", True, id="character_set_after_extension_in_braces"
            ),
            pytest.param("*.{env.example,json}", False, id="template_first_in_braces"),
            pytest.param(
                "*.{json,env.local.example}", False, id="template_with_two_suffixes_in_braces"
            ),
            pytest.param(
                "*.{env.example,env.local}", True, id="template_before_env_file_in_braces"
            ),
            pytest.param("*.{env.local,env.example}", True, id="template_after_env_file_in_braces"),
            pytest.param(
                "*.{env,env.local.dist,json}", True, id="template_with_two_suffixes_after_env_file"
            ),
            pytest.param(
                "*.{env,env.my-app.*.example}",
                True,
                id="template_with_hyphen_and_star_after_env_file_in_braces",
            ),
            pytest.param(
                "*.{env,env.sample,env.template}", True, id="two_templates_after_env_file_in_braces"
            ),
            pytest.param(
                "*.{env,Env.Example}", True, id="mixed_case_template_after_env_file_in_braces"
            ),
            pytest.param(
                "*.{env.example.local,json}", True, id="template_suffix_in_the_middle_in_braces"
            ),
            pytest.param(
                "*.{env.my-example,json}", True, id="template_suffix_without_dot_in_braces"
            ),
            pytest.param(
                "*.{env,env.example.}",
                True,
                id="template_and_trailing_dot_after_env_file_in_braces",
            ),
            pytest.param(
                "*.{env,env.example..}",
                True,
                id="template_and_two_trailing_dots_after_env_file_in_braces",
            ),
            pytest.param(
                "*.{json,env.example..}", False, id="template_and_two_trailing_dots_in_braces"
            ),
            pytest.param(
                "*.{env,.env.example{,.bak}}", True, id="template_name_after_env_file_in_braces"
            ),
            pytest.param("*.{my file,env}", True, id="after_space_in_braces"),
            pytest.param("*.{{env,md},json}", True, id="first_in_nested_braces"),
            pytest.param("*.{json,{md,env}}", True, id="last_in_nested_braces"),
            pytest.param("*.{json,{md,{txt,env}}}", True, id="in_braces_nested_twice"),
            pytest.param("*.{json,{md,txt},env}", True, id="after_nested_braces"),
            pytest.param("*.{json{},env}", True, id="after_empty_nested_braces"),
            pytest.param("*.{json,{env.example,md}}", False, id="template_in_nested_braces"),
            pytest.param("*.{json,md}", False, id="other_extensions_in_braces"),
            pytest.param("*.{environment,json}", False, id="longer_extension_first_in_braces"),
            pytest.param("*.{json,dotenv}", False, id="longer_extension_last_in_braces"),
            pytest.param("*.{json,dot{file,env}}", False, id="longer_extension_in_nested_braces"),
            pytest.param("{app.{js,ts},env}", False, id="name_without_dot_after_nested_braces"),
            pytest.param("import app.{\n  db,env}", False, id="braces_over_several_lines"),
            pytest.param("import app.{{\n  a},env}", False, id="nested_braces_over_several_lines"),
            pytest.param("*.{{" + "json," * 40, False, id="long_unclosed_braces"),
            pytest.param("src/{env,config}", False, id="names_without_dot_in_braces"),
            pytest.param("{.env,README.md}", True, id="first_name_in_braces"),
            pytest.param("{README.md,.env}", True, id="last_name_in_braces"),
            pytest.param("{.env.local,README.md}", True, id="suffix_first_name_in_braces"),
            pytest.param("{prod,dev}.env", True, id="prefixes_in_braces"),
            pytest.param("config/.env", True, id="after_slash"),
            pytest.param("C:\\project\\.env", True, id="after_backslash"),
            pytest.param("C:\\project\\.env.local", True, id="suffix_after_backslash"),
            pytest.param("dir src\\ .env.local", True, id="after_folder_ending_in_backslash"),
            pytest.param("**/*.env", True, id="in_any_folder"),
            pytest.param("cat '.env'", True, id="in_quotes"),
            pytest.param('cat ".env.local"', True, id="in_double_quotes"),
            pytest.param("readFileSync(`.env.local`)", True, id="in_backticks"),
            pytest.param('bash -c "cat \\".env\\""', True, id="in_escaped_double_quotes"),
            pytest.param("$'cat \\'.env\\''", True, id="in_escaped_single_quotes"),
            pytest.param('bash -c "echo \\`cat .env\\`"', True, id="in_escaped_backticks"),
            pytest.param('cat \\\\\\".env\\\\\\"', True, id="in_quotes_escaped_twice"),
            pytest.param("find . -name .env\\;", True, id="before_escaped_semicolon"),
            pytest.param("cat <.env;", True, id="between_shell_symbols"),
            pytest.param("sort<.env.local>sorted", True, id="between_redirects"),
            pytest.param("cat>.env.local<<EOF", True, id="between_redirect_and_heredoc"),
            pytest.param("ls>|.env.local", True, id="after_pipe"),
            pytest.param("ls>&.env.local", True, id="after_ampersand"),
            pytest.param("ls;.env.local", True, id="after_semicolon"),
            pytest.param("files=(.env.local)", True, id="in_parentheses"),
            pytest.param("echo $(cat .env)", True, id="in_command_substitution"),
            pytest.param("cat $(hostname).env", True, id="after_command_substitution"),
            pytest.param("cat .env(N)", True, id="before_zsh_glob_qualifier"),
            pytest.param("git show HEAD:.env.local|less", True, id="between_colon_and_pipe"),
            pytest.param("curl -d @.env.local&", True, id="between_at_sign_and_ampersand"),
            pytest.param("svn cat .env@42", True, id="before_at_sign"),
            pytest.param("docker run --env-file=.env.local app", True, id="after_equals_sign"),
            pytest.param("docker run -v .env.local:/config", True, id="before_colon"),
            pytest.param("copy a.txt+.env.local+b.txt c.txt", True, id="between_plus_signs"),
            pytest.param("cat .env$SUFFIX", True, id="before_shell_variable"),
            pytest.param("cat .env~", True, id="before_tilde"),
            pytest.param("cp .env backup/copy", True, id="before_another_path"),
            pytest.param("ls\ncat .env\nls", True, id="on_its_own_line"),
            pytest.param("xargs cat <<EOF\n.env.local\nEOF", True, id="as_a_whole_line"),
            pytest.param("cat .env\\\n | sort", True, id="before_continued_line"),
            pytest.param(
                "cat .env\\\r\n | sort", True, id="before_continued_line_with_windows_ending"
            ),
            pytest.param("cat .env\\\n\nls", True, id="before_continued_line_that_is_blank"),
            pytest.param("cat\\\n  .env.local", True, id="on_an_indented_continued_line"),
            pytest.param("cat .e\\\nn\\\nv", True, id="split_over_three_lines"),
            pytest.param("cat .env\\\n.example", False, id="template_split_over_two_lines"),
            pytest.param("find . -name .env\\*", True, id="before_escaped_star"),
            pytest.param("find . -name .env\\*local", True, id="before_escaped_star_and_text"),
            pytest.param('sh -c "ls .env\\\\*"', True, id="before_star_escaped_twice"),
            pytest.param("find . -name \\*.env", True, id="after_escaped_star"),
            pytest.param("find . -name .env\\*.example", False, id="template_with_escaped_star"),
            pytest.param("grep 'process\\.env\\['", False, id="before_escaped_bracket"),
            pytest.param(" .env ", True, id="between_spaces"),
            pytest.param("\t.env.local\t", True, id="between_tabs"),
            pytest.param(".venv", False, id="virtual_environment"),
            pytest.param(".environment", False, id="longer_name"),
            pytest.param(".env-cmdrc", False, id="longer_name_with_hyphen"),
            pytest.param(".envío", False, id="longer_name_with_accent"),
            pytest.param(".env/bin/activate", False, id="folder_with_slash"),
            pytest.param(".env\\Scripts\\activate", False, id="folder_with_backslash"),
            pytest.param(".env\\\\Scripts", False, id="folder_with_two_backslashes"),
            pytest.param("dir .env\\", False, id="folder_with_backslash_at_the_end"),
            pytest.param("dir .env\\ -Recurse", False, id="folder_with_backslash_before_space"),
            pytest.param(
                "ls .env\\\\\n\nls", False, id="folder_with_two_backslashes_at_the_end_of_a_line"
            ),
            pytest.param(".env.d/settings", False, id="folder_with_suffix"),
            pytest.param(".env*/settings", False, id="folder_with_star"),
            pytest.param("old.env/.env", True, id="inside_folder_with_similar_name"),
            pytest.param(".ENV", True, id="upper_case"),
            pytest.param("PROD.Env", True, id="mixed_case"),
            pytest.param(".env.example", False, id="example_template"),
            pytest.param(".env.example.", False, id="template_and_trailing_dot"),
            pytest.param(".env.example..", False, id="template_and_two_trailing_dots"),
            pytest.param(".env.sample", False, id="sample_template"),
            pytest.param(".env.template", False, id="template_template"),
            pytest.param(".env.dist", False, id="dist_template"),
            pytest.param(".env.my-app.example", False, id="template_with_hyphen"),
            pytest.param(".env.été.example", False, id="template_with_accents"),
            pytest.param(".env.app_2.example", False, id="template_with_underscore_and_digit"),
            pytest.param(".env.[lp]?*.example", False, id="template_with_wildcards"),
            pytest.param(".ENV.Example", False, id="template_in_mixed_case"),
            pytest.param(".env.example.local", True, id="template_suffix_in_the_middle"),
            pytest.param(".env.examples", True, id="longer_than_template_suffix"),
            pytest.param(".env.example*", True, id="template_before_star"),
            pytest.param(".env.example?", True, id="template_before_question_mark"),
            pytest.param(".env.sample .env.example", False, id="two_templates"),
            pytest.param(".env.example .env", True, id="template_first"),
            pytest.param(".env .env.example", True, id="template_last"),
        ],
    )
    def test_returns_whether_text_names_an_env_file_that_is_not_a_template(
        self, block_env_files, text, expected
    ):
        assert block_env_files._names_env_file(text) is expected
