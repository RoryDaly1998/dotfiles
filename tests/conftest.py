import importlib
import sys

import pytest


@pytest.fixture
def block_env_files(mocker):
    mocker.patch.object(sys, "excepthook")
    return importlib.import_module("claude.hooks.block-env-files")
