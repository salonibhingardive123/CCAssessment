"""cli: argument parsing, dispatch, rendering, exit codes (cli/spec.md).

Contains no business logic. Each command handler is a callable
``(ParsedArgs, RunContext) -> Result``; handlers are injectable so commands can
be stubbed first and wired in one at a time.

Design decisions (cli/plan.md section 3):
- Global options (--today, --data) are accepted before or after the command;
  command options (list's filters) only after the command.
- Abbreviated option names are not accepted. ``--opt=value`` is accepted.
- ``assign`` with unquoted extra args is a usage error with a hint to quote.
- ``-h``/``--help`` anywhere -> help on stdout, exit 0; ``<cmd> --help`` is per-command.
- Usage errors go to stderr, exit 2. Override note goes to stderr for
  ingest/followup; the ``list`` module prints it in its own stdout header.
- Ctrl-C exits 1 with a one-line message (stores are committed atomically).
"""

from __future__ import annotations

import os
import sys
import traceback
from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from pathlib import Path
from typing import Callable, Mapping, TextIO

from . import VERSION, clock
from .clock import ENV_VAR as TODAY_ENV
from .results import EXIT_CODES, Kind, OperationalError, Result  # noqa: F401 (re-exported)

DEFAULT_DATA_FILE = "actiontrack-data.json"
DEBUG_ENV = "ACTIONTRACK_DEBUG"
PROG = "actiontrack"
STATUSES = ("open", "done", "overdue")


# --------------------------------------------------------------------------
# Results and the single outcome -> exit code table
# --------------------------------------------------------------------------


class UsageError(Exception):
    def __init__(self, message: str, command: str | None = None):
        super().__init__(message)
        self.command = command


# --------------------------------------------------------------------------
# Command table
# --------------------------------------------------------------------------


def _non_blank(value: str) -> str:
    if not value.strip():
        raise ValueError("value must not be blank")
    return value


def _status(value: str) -> str:
    if value not in STATUSES:
        raise ValueError(f"must be one of: {', '.join(STATUSES)}")
    return value


def _iso_date(value: str) -> date:
    return clock.parse_iso_date(value)


@dataclass(frozen=True)
class OptionSpec:
    name: str  # e.g. "--status"
    metavar: str
    validator: Callable[[str], object]
    help: str


@dataclass(frozen=True)
class CommandSpec:
    name: str
    positionals: tuple[str, ...]
    summary: str
    options: tuple[OptionSpec, ...] = ()
    extension: bool = False
    example: str = ""

    def usage(self) -> str:
        parts = [PROG, self.name]
        parts += [f"<{p}>" if p != "Full Name" else '"<Full Name>"' for p in self.positionals]
        parts += [f"[{o.name} {o.metavar}]" for o in self.options]
        return " ".join(parts)


GLOBAL_OPTIONS: tuple[OptionSpec, ...] = (
    OptionSpec("--today", "YYYY-MM-DD", _iso_date,
               f"treat this date as today (or set {TODAY_ENV}); the flag wins"),
    OptionSpec("--data", "PATH", _non_blank,
               f"store file (default ./{DEFAULT_DATA_FILE})"),
)
_GLOBAL_BY_NAME = {o.name: o for o in GLOBAL_OPTIONS}

COMMANDS: tuple[CommandSpec, ...] = (
    CommandSpec("ingest", ("folder",), "read the .md meeting notes in <folder> and track their action items"),
    CommandSpec(
        "list", (), "show tracked items (filters combine with AND)",
        options=(
            OptionSpec("--owner", "NAME", _non_blank, "owner full or first name, or 'unassigned'"),
            OptionSpec("--status", "STATUS", _status, "open, done or overdue"),
            OptionSpec("--due-before", "YYYY-MM-DD", _iso_date, "only items due before this date"),
        ),
    ),
    CommandSpec("done", ("id",), "mark an item done"),
    CommandSpec(
        "assign", ("id", "Full Name"),
        "set the owner of an unresolved/unassigned item",
        extension=True, example='actiontrack assign A-0001 "Priya Nair"',
    ),
    CommandSpec("followup", ("owner",), "create a Gmail draft (never sends) of an owner's open items"),
)
_COMMAND_BY_NAME = {c.name: c for c in COMMANDS}


def general_help() -> str:
    width = max(len(c.usage().split(" ", 1)[1].split(" [")[0]) for c in COMMANDS)
    lines = [
        f"usage: {PROG} [--today YYYY-MM-DD] [--data PATH] <command> [args]",
        "",
        "Track action items from meeting notes; draft (never send) follow-up emails.",
        "",
        "commands:",
    ]
    for c in COMMANDS:
        label = c.usage().split(" ", 1)[1].split(" [")[0]
        tag = " (extension)" if c.extension else ""
        lines.append(f"  {label:<{width}}  {c.summary}{tag}")
    lines += ["", "global options (before or after the command):"]
    for o in GLOBAL_OPTIONS:
        lines.append(f"  {o.name + ' ' + o.metavar:<22}  {o.help}")
    lines += [
        f"  {'-h, --help':<22}  show help (also: <command> --help)",
        f"  {'--version':<22}  show version",
        "",
        "exit codes: 0 success / nothing to do, 1 operational error, 2 usage error",
        "",
        f"{PROG} assign is an extension to the original four commands (ingest, list, done, followup).",
    ]
    return "\n".join(lines) + "\n"


def command_help(spec: CommandSpec) -> str:
    lines = [f"usage: {spec.usage()}", "", spec.summary[0].upper() + spec.summary[1:] + "."]
    if spec.extension:
        lines.append("This command is an extension to the original four commands.")
    if spec.options:
        lines += ["", "options:"]
        lines += [f"  {o.name + ' ' + o.metavar:<22}  {o.help}" for o in spec.options]
    lines += ["", "global options:"]
    lines += [f"  {o.name + ' ' + o.metavar:<22}  {o.help}" for o in GLOBAL_OPTIONS]
    if spec.example:
        lines += ["", f"example: {spec.example}"]
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# Parser (hand-rolled: strict, no abbreviations, exit codes under our control)
# --------------------------------------------------------------------------


@dataclass
class ParsedArgs:
    command: str
    args: list[str] = field(default_factory=list)
    options: dict[str, object] = field(default_factory=dict)  # "--status" -> value
    today_flag: str | None = None  # raw --today text (validated)
    data_flag: str | None = None


@dataclass
class HelpRequest:
    command: str | None


@dataclass
class VersionRequest:
    pass


def parse_args(argv: list[str]) -> ParsedArgs | HelpRequest | VersionRequest:
    command: CommandSpec | None = None
    positionals: list[str] = []
    opts: dict[str, object] = {}
    raw_globals: dict[str, str] = {}
    want_help = want_version = False
    error: UsageError | None = None
    only_positional = False

    def fail(message: str) -> None:
        nonlocal error
        if error is None:
            error = UsageError(message, command.name if command else None)

    i = 0
    while i < len(argv):
        tok = argv[i]
        i += 1
        if only_positional or not tok.startswith("-") or tok == "-":
            if command is None and not only_positional:
                command = _COMMAND_BY_NAME.get(tok)
                if command is None:
                    raise UsageError(f"unknown command {tok!r}")
            elif command is None:
                raise UsageError("expected a command before '--'")
            else:
                positionals.append(tok)
            continue
        if tok == "--":
            only_positional = True
            continue
        if tok in ("-h", "--help"):
            want_help = True
            continue
        if tok == "--version":
            want_version = True
            continue
        if not tok.startswith("--"):
            fail(f"unknown option {tok!r}")
            continue

        name, has_eq, inline = tok.partition("=")
        spec = _GLOBAL_BY_NAME.get(name)
        if spec is None and command is not None:
            spec = next((o for o in command.options if o.name == name), None)
        if spec is None:
            fail(f"unknown option {name!r}" + ("" if command else " (put it after the command)"))
            continue
        if has_eq:
            value = inline
        elif i < len(argv) and not argv[i].startswith("--"):
            value = argv[i]
            i += 1
        else:
            fail(f"option {name} needs a value ({spec.metavar})")
            continue
        try:
            converted = spec.validator(value)
        except ValueError as exc:
            fail(f"invalid value for {name}: {exc}")
            continue
        seen = raw_globals if name in _GLOBAL_BY_NAME else opts
        if name in seen:
            fail(f"option {name} given more than once")
            continue
        seen[name] = value if name in _GLOBAL_BY_NAME else converted

    if want_help or want_version:
        # Help/version win over other mistakes, but an unknown command (raised above) does not.
        return HelpRequest(command.name if command else None) if want_help else VersionRequest()
    if error is not None:
        raise error
    if command is None:
        raise UsageError("no command given")

    expected = command.positionals
    if len(positionals) < len(expected):
        missing = ", ".join(f"<{p}>" for p in expected[len(positionals):])
        raise UsageError(f"missing argument {missing}", command.name)
    if len(positionals) > len(expected):
        extra = " ".join(repr(p) for p in positionals[len(expected):])
        hint = ""
        if command.name == "assign":
            hint = ' (quote the full name, e.g. assign A-0001 "Priya Nair")'
        raise UsageError(f"unexpected extra argument(s) {extra}{hint}", command.name)
    for name, value in zip(expected, positionals):
        if not value.strip():
            raise UsageError(f"argument <{name}> must not be blank", command.name)

    return ParsedArgs(
        command=command.name,
        args=positionals,
        options=opts,
        today_flag=raw_globals.get("--today"),
        data_flag=raw_globals.get("--data"),
    )


# --------------------------------------------------------------------------
# Run context
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class RunContext:
    today: clock.Today
    data_path: Path


def build_context(
    parsed: ParsedArgs,
    env: Mapping[str, str],
    system_today: Callable[[], date] = date.today,
) -> RunContext:
    try:
        today = clock.resolve_today(parsed.today_flag, env.get(TODAY_ENV), system_today)
    except clock.ClockError as exc:
        raise UsageError(str(exc), parsed.command) from None
    data_path = Path(parsed.data_flag or DEFAULT_DATA_FILE)
    if data_path.is_dir():
        raise OperationalError(f"store path {str(data_path)!r} is a directory; pass --data <file>")
    parent = data_path.parent
    if not parent.is_dir():
        raise OperationalError(f"folder for store file {str(data_path)!r} does not exist; check --data")
    return RunContext(today=today, data_path=data_path)


# --------------------------------------------------------------------------
# Stub handlers (replaced one at a time as modules land)
# --------------------------------------------------------------------------

Handler = Callable[[ParsedArgs, RunContext], Result]


def _stub(command: str) -> Handler:
    def handler(parsed: ParsedArgs, ctx: RunContext) -> Result:
        return Result(Kind.OPERATIONAL, stderr=f"{PROG}: '{command}' is not implemented yet\n")

    return handler


STUB_HANDLERS: dict[str, Handler] = {c.name: _stub(c.name) for c in COMMANDS}

# Commands whose override note goes to stderr (list prints it in its own stdout header).
_NOTE_ON_STDERR = {"ingest", "followup"}


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------


def _usage_text(exc: UsageError) -> str:
    spec = _COMMAND_BY_NAME.get(exc.command) if exc.command else None
    usage = f"usage: {spec.usage()}" if spec else f"usage: {PROG} [options] <command> [args]"
    helpline = f"run '{PROG} {spec.name} --help'" if spec else f"run '{PROG} --help'"
    return f"{PROG}: {exc}\n{usage}\n{helpline} for details\n"


def main(
    argv: list[str],
    *,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
    env: Mapping[str, str] | None = None,
    handlers: Mapping[str, Handler] | None = None,
    system_today: Callable[[], date] = date.today,
) -> int:
    out = stdout if stdout is not None else sys.stdout
    err = stderr if stderr is not None else sys.stderr
    environ = env if env is not None else os.environ
    table = {**STUB_HANDLERS, **(handlers or {})}

    try:
        parsed = parse_args(list(argv))
        if isinstance(parsed, HelpRequest):
            spec = _COMMAND_BY_NAME.get(parsed.command) if parsed.command else None
            out.write(command_help(spec) if spec else general_help())
            return 0
        if isinstance(parsed, VersionRequest):
            out.write(f"{PROG} {VERSION}\n")
            return 0

        ctx = build_context(parsed, environ, system_today)
        note = ctx.today.override_note()
        if note and parsed.command in _NOTE_ON_STDERR:
            err.write(note + "\n")
        result = table[parsed.command](parsed, ctx)
        if result.stdout:
            out.write(result.stdout)
        if result.stderr:
            err.write(result.stderr)
        return EXIT_CODES[result.kind]
    except UsageError as exc:
        err.write(_usage_text(exc))
        return EXIT_CODES[Kind.USAGE]
    except OperationalError as exc:
        err.write(f"{PROG}: {exc}\n")
        return EXIT_CODES[Kind.OPERATIONAL]
    except KeyboardInterrupt:
        err.write(f"{PROG}: interrupted; no changes were saved\n")
        return EXIT_CODES[Kind.OPERATIONAL]
    except Exception as exc:  # top-level guard: one line, no stack trace by default
        err.write(f"{PROG}: unexpected error ({type(exc).__name__}): {_one_line(exc)}\n")
        if environ.get(DEBUG_ENV):
            err.write(traceback.format_exc())
        return EXIT_CODES[Kind.OPERATIONAL]


def _one_line(exc: Exception) -> str:
    return " ".join(str(exc).split()) or "no details"
