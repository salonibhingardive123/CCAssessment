import pytest

import harness


@pytest.fixture
def workdir(tmp_path):
    """Fresh temp working directory (and therefore a fresh default store) per test."""
    return tmp_path


@pytest.fixture
def cli(workdir):
    """Process-level runner bound to a fresh workdir: cli(*args, env=None) -> CliResult."""

    def run(*args, env=None, **kw):
        return harness.run_process(list(args), workdir, env=env, **kw)

    return run
