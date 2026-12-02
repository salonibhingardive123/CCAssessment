"""results: outcome kinds and results shared by cli and the command handlers."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Mapping


class Kind(Enum):
    OK = "ok"  # success
    NOOP = "noop"  # nothing to do; not an error (already done, no matches, ...)
    OPERATIONAL = "operational"  # unknown id, unresolved owner, collision, connector, ...
    USAGE = "usage"  # bad arguments


EXIT_CODES: Mapping[Kind, int] = {
    Kind.OK: 0,
    Kind.NOOP: 0,
    Kind.OPERATIONAL: 1,
    Kind.USAGE: 2,
}


@dataclass
class Result:
    kind: Kind = Kind.OK
    stdout: str = ""
    stderr: str = ""


class OperationalError(Exception):
    pass
