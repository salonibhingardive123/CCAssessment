"""clock: the only module that knows what "today" is (clock/spec.md).

Resolution order: --today flag > ACTIONTRACK_TODAY env > system local date.
Decisions (clock/plan.md): empty env string is treated as unset; an invalid env
value is only checked when no flag is given; strict ISO, no whitespace trimming.
The system local date is used (time zone = the machine's local zone).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Callable

ENV_VAR = "ACTIONTRACK_TODAY"

_ISO = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")  # ASCII digits only; fullmatch


class ClockError(ValueError):
    """An invalid 'today' value (maps to a usage error, exit 2)."""


def parse_iso_date(text: str) -> date:
    """Strict YYYY-MM-DD, real calendar date. Raises ValueError otherwise."""
    if not _ISO.fullmatch(text):
        raise ValueError(f"expected a date as YYYY-MM-DD, got {text!r}")
    try:
        return date(int(text[0:4]), int(text[5:7]), int(text[8:10]))
    except ValueError:
        raise ValueError(f"{text!r} is not a real calendar date (expected YYYY-MM-DD)") from None


@dataclass(frozen=True)
class Today:
    """Resolved once per run and passed through the run context."""

    date: date
    is_override: bool

    def override_note(self) -> str | None:
        return f"using today = {self.date.isoformat()} (override)" if self.is_override else None


def resolve_today(
    flag: str | None,
    env_value: str | None,
    system_today: Callable[[], date] = date.today,
) -> Today:
    if flag is not None:
        try:
            return Today(parse_iso_date(flag), True)
        except ValueError as exc:
            raise ClockError(f"invalid --today: {exc}") from None
    if env_value:  # None or "" -> unset
        try:
            return Today(parse_iso_date(env_value), True)
        except ValueError as exc:
            raise ClockError(f"invalid {ENV_VAR}: {exc}") from None
    return Today(system_today(), False)
