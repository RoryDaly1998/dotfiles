"""PreToolUse hook: block reading environment files (.env, .env.*, *.env).

Covers Read, Grep and Glob (the fields that say which files to use) and Bash, Monitor and
PowerShell (the command text), including wildcards and braces such as .env*, **/*.env and
{.env,README.md}.
Template files (.env.example, .env.sample, .env.template, .env.dist) are allowed.
Exit code 2 blocks the tool call and feeds stderr back to the model. Claude Code treats a crash as
permission to carry on, so a crash here blocks the tool call too.

It catches the ordinary ways of naming these files, not every possible one. A script that opens the
file itself, or a wildcard that leaves out ".env", such as .e*, still gets through.
"""

import json
import os
import re
import sys
from types import TracebackType


def _block_on_crash(
    error_type: type[BaseException], error: BaseException, traceback: TracebackType | None
) -> None:
    """Report an unhandled error and exit with the code that blocks the tool call."""
    print(
        "Blocked: the hook block-env-files.py crashed, so it can't tell whether this reads an "
        f"environment file. Ask the user to fix it. {error_type.__name__}: {error}",
        file=sys.stderr,
        flush=True,
    )
    os._exit(2)


# Set before anything else, so that it also covers an error while the rest of the file loads.
sys.excepthook = _block_on_crash

SAFE_SUFFIXES = (".example", ".sample", ".template", ".dist")

# The tool input fields that say which files are used. Grep's pattern is left out, because it is the
# text to search for and not a file.
FILE_FIELDS = {
    "Bash": ("command",),
    "Glob": ("path", "pattern"),
    "Grep": ("path", "glob"),
    "Monitor": ("command",),
    "PowerShell": ("command",),
    "Read": ("file_path",),
}

# The characters that can be part of a file name or a wildcard in one.
NAME = r"\w.*?\[\]\-"

SAFE_ENDING = "|".join(re.escape(suffix) for suffix in SAFE_SUFFIXES)

# Anything on one line inside braces, including a whole pair of inner braces.
IN_BRACES = r"(?:[^{}\r\n]|\{[^{}\r\n]*\})*"

# A whole file name, so .venv and .env/bin/activate don't match. A name can end in a dot, because
# Windows ignores that dot and opens the file. A backslash after the name means a folder, unless
# it escapes a quote or a semicolon, as in bash -c "cat \".env\"".
ENV_FILE = re.compile(
    rf"""
    (?<![{NAME}])
    (
        [*?]*\.env\.[{NAME}]+                     # .env.local, .env.*, *.env.local
        | [{NAME}]*\.env(?:[*?\[][{NAME}]*|\.+)?  # .env, prod.env, .env*, .env.{{local,prod}}
        | [{NAME}]*\.\{{                         # *.{{env,json}}, *.{{json,env.local}}
          (?:(?:{IN_BRACES},)?\{{)*              # *.{{json,{{env,md}}}}
          (?:{IN_BRACES},)?
          env(?![{NAME}]*(?:{SAFE_ENDING})\.*[,}}])(?:[.*?\[][{NAME}]*)?
    )
    (?![{NAME}/]|\\+(?![\\"'`;]))
    """,
    re.IGNORECASE | re.VERBOSE,
)


def main() -> int:
    """Return 2 to block the tool call if it names an environment file, and 0 to allow it."""
    event = json.load(sys.stdin)
    fields = FILE_FIELDS.get(event["tool_name"], ())

    if any(_names_env_file(str(event["tool_input"].get(field, ""))) for field in fields):
        print(
            "Blocked: reading environment files (.env, .env.*, *.env) is not allowed.",
            file=sys.stderr,
        )
        return 2

    return 0


def _names_env_file(text: str) -> bool:
    """Return whether the text names an environment file that isn't a template."""
    # In Bash, a backslash at the end of a line joins it to the next one, and one before a star
    # passes the star on to the command, as in find . -name .env\*.
    names = ENV_FILE.findall(re.sub(r"\\\r?\n|\\+(?=\*)", "", text))
    return any(not name.lower().rstrip(".").endswith(SAFE_SUFFIXES) for name in names)


if __name__ == "__main__":
    sys.exit(main())
