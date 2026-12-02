"""Process-level CLI tests: real subprocess, separate stdout/stderr, exit code, store bytes."""

import pytest

SEED = b'{"sentinel": "do not touch", "bytes": "\\u00e9"}\n'

# Every failing scenario (exit 1 or 2) must leave the store byte-identical (CL-E12, CL-A15).
FAILING = {
    "CL-A01 no command": ["--today", "2026-10-05"],
    "CL-A02 unknown command": ["frobnicate"],
    "CL-A09 bad status": ["list", "--status", "foo"],
    "CL-A10 bad due-before": ["list", "--due-before", "2026-02-30"],
    "CL-A13 bad today": ["list", "--today", "5/10/2026"],
    "CL-A06 assign missing name": ["assign", "A-0001"],
    "CL-A07 assign unquoted": ["assign", "A-0001", "Priya", "Nair"],
    "unimplemented stub": ["done", "A-9999"],
}


@pytest.mark.parametrize("args", FAILING.values(), ids=FAILING.keys())
def test_CL_E12_nonzero_exit_leaves_store_byte_identical(cli, workdir, args):
    (workdir / "actiontrack-data.json").write_bytes(SEED)
    result = cli(*args)
    assert result.code in (1, 2)
    assert result.store == SEED


def test_usage_error_goes_to_stderr_only(cli):
    r = cli("list", "--status", "foo")
    assert r.code == 2 and r.stdout == "" and "usage:" in r.stderr


def test_CL_H04_version_process(cli):
    r = cli("--version")
    assert r.code == 0 and r.stdout.startswith("actiontrack ") and r.stderr == ""


def test_CL_H01_help_process(cli):
    r = cli("--help")
    assert r.code == 0 and r.stderr == "" and "(extension)" in r.stdout


def test_CL_I11_stdin_closed_never_prompts(cli):
    r = cli("done", "A-0001", stdin_closed=True)  # would hang if anything waited on stdin
    assert r.code == 1


def test_CL_O11_unicode_and_spaces_in_arguments(cli):
    r = cli("ingest", "ünï folder with spaces")
    assert r.code == 1 and "Traceback" not in r.stderr  # stub: operational "not implemented"
    r = cli("frobnicate-ü")
    assert r.code == 2 and "frobnicate-ü" in r.stderr


def test_CL_O08_output_is_deterministic(cli):
    a, b = cli("--help"), cli("--help")
    assert a.stdout == b.stdout and a.stderr == b.stderr


def test_output_has_unix_newlines_even_on_windows(workdir):
    import harness
    raw = harness.subprocess.run(
        [harness.sys.executable, "-m", "actiontrack", "--help"], cwd=workdir, capture_output=True,
        env={**harness.clean_env(), "PYTHONPATH": str(harness.SRC_DIR)})
    assert b"\r\n" not in raw.stdout


def test_CL_A17_data_directory_process(cli, workdir):
    (workdir / "adir").mkdir()
    r = cli("--data", "adir", "list")
    assert r.code == 1 and r.stdout == "" and "directory" in r.stderr


def test_env_today_invalid_process(cli):
    r = cli("list", env={**__import__("harness").clean_env(today="nonsense")})
    assert r.code == 2 and "ACTIONTRACK_TODAY" in r.stderr
