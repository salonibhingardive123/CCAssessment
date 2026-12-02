"""CLI argument validation, help/version, exit-code mapping (cli/test-cases.md sections 1-3, 6)."""

from datetime import date

import pytest

from actiontrack import cli
from harness import clean_env, run_inproc


def spy_handlers():
    """Handlers that record calls; validation errors must mean zero calls (CL-A15)."""
    calls = []

    def make(name):
        def handler(parsed, ctx):
            calls.append((name, parsed, ctx))
            return cli.Result(cli.Kind.OK)
        return handler

    return calls, {c.name: make(c.name) for c in cli.COMMANDS}


# CL-A: usage errors -> exit 2, stderr only, no work done ---------------------
USAGE_ERRORS = {
    "CL-A01 no command": [],
    "CL-A02 unknown command": ["frobnicate"],
    "CL-A03 ingest missing folder": ["ingest"],
    "CL-A04 ingest extra arg": ["ingest", "a", "b"],
    "CL-A05 done missing id": ["done"],
    "CL-A05 done two ids": ["done", "A-0001", "A-0002"],
    "CL-A06 assign missing name": ["assign", "A-0001"],
    "CL-A06 assign nothing": ["assign"],
    "CL-A07 assign unquoted name": ["assign", "A-0001", "Priya", "Nair"],
    "CL-A08 followup missing owner": ["followup"],
    "CL-A09 bad status": ["list", "--status", "foo"],
    "CL-A09 status wrong case": ["list", "--status", "OPEN"],
    "CL-A10 due-before us format": ["list", "--due-before", "10/05/2026"],
    "CL-A10 due-before impossible": ["list", "--due-before", "2026-02-30"],
    "CL-A11 owner no value": ["list", "--owner"],
    "CL-A11 status no value": ["list", "--status"],
    "CL-A11 owner swallowed by next flag": ["list", "--owner", "--status", "open"],
    "CL-A12 unknown flag": ["list", "--bogus"],
    "CL-A12 abbreviation rejected": ["list", "--st", "open"],
    "CL-A12 short flag": ["list", "-x"],
    "CL-A12 command option before command": ["--status", "open", "list"],
    "CL-A12 option foreign to command": ["done", "A-0001", "--owner", "x"],
    "CL-A12 repeated option": ["list", "--owner", "a", "--owner", "b"],
    "CL-A13 today bad format": ["list", "--today", "5/10/2026"],
    "CL-A14 today no value": ["list", "--today"],
    "CL-V09 today repeated": ["list", "--today", "2026-10-05", "--today", "2026-10-06"],
    "blank positional": ["done", "  "],
    "empty owner filter": ["list", "--owner", ""],
}


@pytest.mark.parametrize("args", USAGE_ERRORS.values(), ids=USAGE_ERRORS.keys())
def test_usage_errors_exit_2_before_any_work(args):
    calls, handlers = spy_handlers()
    code, out, err = run_inproc(args, handlers=handlers)
    assert code == 2, f"args={args}\nstderr={err}"
    assert out == "", "CL-A18: usage errors must not write to stdout"
    assert err.startswith("actiontrack: ") and "usage:" in err
    assert calls == [], "CL-A15: no handler may run on a usage error"


def test_CL_A07_hint_tells_user_to_quote_the_name():
    _, _, err = run_inproc(["assign", "A-0001", "Priya", "Nair"])
    assert "quote" in err and "Priya Nair" in err


def test_CL_A13_invalid_today_never_falls_back_to_system_date():
    calls, handlers = spy_handlers()
    code, _, err = run_inproc(["list", "--today", "5/10/2026"], handlers=handlers)
    assert code == 2 and "--today" in err and calls == []


def test_CL_A13_equals_form_is_validated_too():
    assert run_inproc(["list", "--today=2026-13-01"])[0] == 2
    assert run_inproc(["list", "--today="])[0] == 2


# valid invocations reach the handler with parsed values ----------------------
def test_valid_list_filters_are_parsed_and_typed():
    calls, handlers = spy_handlers()
    code, _, _ = run_inproc(
        ["list", "--owner", "Priya", "--status", "overdue", "--due-before", "2026-10-31"], handlers=handlers)
    assert code == 0
    parsed = calls[0][1]
    assert parsed.options == {"--owner": "Priya", "--status": "overdue", "--due-before": date(2026, 10, 31)}


def test_equals_form_and_double_dash_separator():
    calls, handlers = spy_handlers()
    assert run_inproc(["list", "--owner=Priya Nair"], handlers=handlers)[0] == 0
    assert calls[-1][1].options["--owner"] == "Priya Nair"
    assert run_inproc(["done", "--", "--odd-id"], handlers=handlers)[0] == 0
    assert calls[-1][1].args == ["--odd-id"]


def test_CL_O11_spaces_and_unicode_in_arguments():
    calls, handlers = spy_handlers()
    assert run_inproc(["ingest", "my notes/ünï folder"], handlers=handlers)[0] == 0
    assert calls[0][1].args == ["my notes/ünï folder"]


# CL-A16: global options before/after the command -----------------------------
@pytest.mark.parametrize("args", [
    ["--today", "2026-10-05", "list"],
    ["list", "--today", "2026-10-05"],
    ["--today=2026-10-05", "list", "--status", "open"],
])
def test_CL_A16_global_options_work_in_either_position(args):
    calls, handlers = spy_handlers()
    assert run_inproc(args, env=clean_env(today=None), handlers=handlers)[0] == 0
    assert calls[0][2].today.date == date(2026, 10, 5)


def test_data_flag_sets_store_path(tmp_path):
    calls, handlers = spy_handlers()
    target = tmp_path / "custom.json"
    assert run_inproc(["--data", str(target), "list"], handlers=handlers)[0] == 0
    assert calls[0][2].data_path == target


def test_default_store_path():
    calls, handlers = spy_handlers()
    run_inproc(["list"], handlers=handlers)
    assert str(calls[0][2].data_path) == "actiontrack-data.json"


# CL-A17 / CL-I05: run context -------------------------------------------------
def test_CL_A17_data_path_is_a_directory(tmp_path):
    code, out, err = run_inproc(["--data", str(tmp_path), "list"])
    assert code == 1 and out == "" and "directory" in err


def test_CL_A17_data_parent_missing(tmp_path):
    code, _, err = run_inproc(["--data", str(tmp_path / "nope" / "s.json"), "list"])
    assert code == 1 and "does not exist" in err


def test_CL_I05_env_honoured_and_flag_overrides_it():
    calls, handlers = spy_handlers()
    run_inproc(["list"], env=clean_env(today="2026-11-01"), handlers=handlers)
    assert calls[-1][2].today.date == date(2026, 11, 1)
    run_inproc(["list", "--today", "2026-10-05"], env=clean_env(today="2026-11-01"), handlers=handlers)
    assert calls[-1][2].today.date == date(2026, 10, 5)


def test_CK_R07_invalid_env_is_usage_error_naming_variable():
    calls, handlers = spy_handlers()
    code, _, err = run_inproc(["list"], env=clean_env(today="garbage"), handlers=handlers)
    assert code == 2 and "ACTIONTRACK_TODAY" in err and calls == []


def test_CK_R04_system_date_used_when_no_override():
    calls, handlers = spy_handlers()
    run_inproc(["list"], env=clean_env(today=None), handlers=handlers, system_today=lambda: date(2031, 3, 4))
    ctx = calls[0][2]
    assert ctx.today.date == date(2031, 3, 4) and not ctx.today.is_override


# CL-T01 / T02: override note --------------------------------------------------
@pytest.mark.parametrize("command", [["ingest", "notes"], ["followup", "Anita"]])
def test_CL_T01_override_note_on_stderr_for_ingest_and_followup(command):
    _, handlers = spy_handlers()
    code, out, err = run_inproc(command, handlers=handlers)  # env today = 2026-10-05
    assert code == 0 and out == ""
    assert "using today = 2026-10-05 (override)" in err


def test_CL_T01_list_header_is_left_to_the_list_module():
    _, handlers = spy_handlers()
    code, out, err = run_inproc(["list"], handlers=handlers)
    assert code == 0 and out == "" and err == ""


def test_CL_T02_no_note_with_real_date():
    _, handlers = spy_handlers()
    code, out, err = run_inproc(["ingest", "n"], env=clean_env(today=None), handlers=handlers)
    assert code == 0 and "override" not in out + err


# CL-H: help / version ---------------------------------------------------------
@pytest.mark.parametrize("args", [["--help"], ["-h"], ["list", "--help"], ["ingest", "-h"], ["--help", "list"]])
def test_CL_H01_help_on_stdout_exit_0(args):
    code, out, err = run_inproc(args)
    assert code == 0 and err == "" and out.startswith("usage: ")


def test_CL_H01_help_wins_over_missing_arguments_but_not_unknown_command():
    assert run_inproc(["ingest", "--help"])[0] == 0
    assert run_inproc(["frobnicate", "--help"])[0] == 2


def test_CL_H02_command_specific_help():
    _, out, _ = run_inproc(["list", "--help"])
    assert "--owner" in out and "--status" in out and "--due-before" in out
    _, out, _ = run_inproc(["done", "--help"])
    assert "actiontrack done <id>" in out and "--owner" not in out


def test_CL_H03_assign_labelled_as_extension_everywhere():
    assert "(extension)" in run_inproc(["--help"])[1]
    assert "extension" in run_inproc(["assign", "--help"])[1]


def test_CL_H05_help_documents_today_env_and_data():
    out = run_inproc(["--help"])[1]
    for needle in ("--today", "ACTIONTRACK_TODAY", "--data", "actiontrack-data.json", "exit codes"):
        assert needle in out
    for c in cli.COMMANDS:
        assert c.name in out


def test_CL_H04_version():
    code, out, err = run_inproc(["--version"])
    assert code == 0 and err == "" and out == f"actiontrack {cli.VERSION}\n"


def test_CL_O09_no_ansi_in_help_or_errors():
    texts = [run_inproc(a)[1] + run_inproc(a)[2] for a in (["--help"], ["list", "--help"], ["bogus"])]
    assert all("\x1b" not in t for t in texts)


# CL-E: outcome -> exit code table; top-level guard ----------------------------
@pytest.mark.parametrize("kind,code", [
    (cli.Kind.OK, 0), (cli.Kind.NOOP, 0), (cli.Kind.OPERATIONAL, 1), (cli.Kind.USAGE, 2),
])
def test_outcome_kind_maps_to_exit_code(kind, code):
    handlers = {"done": lambda p, c: cli.Result(kind, stdout="o\n", stderr="e\n")}
    got, out, err = run_inproc(["done", "A-1"], handlers=handlers)
    assert (got, out, err) == (code, "o\n", "e\n")


def test_stubs_fail_cleanly_until_wired():
    code, out, err = run_inproc(["done", "A-0001"])
    assert code == 1 and out == "" and "not implemented" in err


def test_CL_E13_unexpected_exception_one_line_no_stack_trace():
    def boom(p, c):
        raise RuntimeError("disk\nexploded")

    code, out, err = run_inproc(["list"], handlers={"list": boom})
    assert code == 1 and out == ""
    assert err == "actiontrack: unexpected error (RuntimeError): disk exploded\n"
    assert "Traceback" not in err


def test_debug_env_adds_traceback():
    def boom(p, c):
        raise RuntimeError("x")

    _, _, err = run_inproc(["list"], env=clean_env({"ACTIONTRACK_DEBUG": "1"}), handlers={"list": boom})
    assert "Traceback" in err


def test_CL_I10_ctrl_c_exits_1_with_message():
    def interrupted(p, c):
        raise KeyboardInterrupt

    code, _, err = run_inproc(["ingest", "n"], handlers={"ingest": interrupted})
    assert code == 1 and "interrupted" in err and "Traceback" not in err
