"""Shared test harness: in-process and process-level CLI runners.

Ground rules (tests/spec.md): explicit fixed today, fresh temp store per test,
no network. The default today is 2026-10-05, supplied through the environment
so tests may still exercise the --today flag and its precedence.
"""

from __future__ import annotations

import io
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from actiontrack import cli

DEFAULT_TODAY = "2026-10-05"
SRC_DIR = Path(__file__).resolve().parent.parent / "src"
STORE_NAME = "actiontrack-data.json"


@dataclass
class CliResult:
    code: int
    stdout: str
    stderr: str
    store: bytes | None  # bytes of the default store file after the run (None if absent)


def clean_env(extra: Mapping[str, str] | None = None, today: str | None = DEFAULT_TODAY) -> dict[str, str]:
    """Environment with every ACTIONTRACK_* variable removed, then today + extras applied."""
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("ACTIONTRACK_")}
    if today is not None:
        env["ACTIONTRACK_TODAY"] = today
    env.update(extra or {})
    return env


def run_inproc(
    args: list[str],
    *,
    env: Mapping[str, str] | None = None,
    handlers: Mapping[str, cli.Handler] | None = None,
    system_today=None,
) -> tuple[int, str, str]:
    """Run cli.main in this process. Returns (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    kwargs = {} if system_today is None else {"system_today": system_today}
    code = cli.main(args, stdout=out, stderr=err,
                    env=clean_env() if env is None else env, handlers=handlers, **kwargs)
    return code, out.getvalue(), err.getvalue()


def run_process(
    args: list[str],
    workdir: Path,
    *,
    env: Mapping[str, str] | None = None,
    stdin_closed: bool = True,
) -> CliResult:
    """Run `python -m actiontrack` as a real process inside workdir; capture everything."""
    full_env = clean_env() if env is None else dict(env)
    full_env["PYTHONPATH"] = str(SRC_DIR) + os.pathsep + full_env.get("PYTHONPATH", "")
    full_env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.run(
        [sys.executable, "-m", "actiontrack", *args],
        cwd=workdir,
        env=full_env,
        stdin=subprocess.DEVNULL if stdin_closed else None,
        capture_output=True,
        timeout=60,
    )
    store = workdir / STORE_NAME
    return CliResult(
        code=proc.returncode,
        stdout=proc.stdout.decode("utf-8"),
        stderr=proc.stderr.decode("utf-8"),
        store=store.read_bytes() if store.exists() else None,
    )
