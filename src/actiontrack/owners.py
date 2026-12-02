"""owners: pure owner resolution, ``assign`` validation and query helpers
(owners/spec.md). No I/O, no clock; persistence of overrides and of the
known-names registry belongs to ``store``.

Decisions (owners/plan.md section 3):
- A cue that matches nobody (``Priya M.``) -> unresolved, candidates are all
  people sharing the first name. A cue never resolves against a contradicting
  lone attendee: fail closed.
- Attendee step ambiguous -> unresolved; the global set never overrides it.
- A full name known nowhere (``Bob Stone``) -> unresolved, empty candidates.
- The first name is the first whitespace token of a full name, so ``Mary``
  matches ``Mary Ann Lee`` and ``Anne`` does not match ``Anne-Marie Lee``.
- A placeholder (``All``) beats a real person with that first name.
- ``assign`` rejects single-token names and accepts unknown full names with a
  warning. A person literally named "Unassigned"/"Unresolved" is shadowed by
  the filter keywords.
- Owner text longer than MAX_OWNER_LEN after cleanup is unresolved, never a
  crash and never a guess.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Iterable, Literal, NamedTuple, Sequence

OwnerState = Literal["resolved", "unresolved", "unassigned"]
OwnerSource = Literal["attendee", "initial", "global", "assign"]

PLACEHOLDERS = frozenset({"everyone", "team", "all", "someone", "tbd", "anyone", "n/a"})
MAX_OWNER_LEN = 200

_EXTRA_FOLD = str.maketrans({"ł": "l", "ø": "o", "đ": "d", "ħ": "h", "ı": "i"})
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_PARENS = re.compile(r"\([^)]*(\)|$)")
_EDGE_PUNCT = ".,;:!?\"'`"


@dataclass(frozen=True)
class Owner:
    raw_text: str | None
    state: OwnerState
    full_name: str | None = None
    first_name: str | None = None
    candidates: tuple[str, ...] = ()
    source: OwnerSource | None = None


class InvalidName(ValueError):
    """The name given to ``assign`` is not a usable full name."""


class OwnerMatch(NamedTuple):
    match: bool
    kind: Literal["full", "first", "unassigned", "unresolved"] | None


@dataclass(frozen=True)
class AssignResult:
    owner: Owner
    previous: Owner
    known: bool
    warning: str | None


# ---- name helpers -----------------------------------------------------------
def fold(s: str | None) -> str:
    """Comparison form: casefold, accents stripped, whitespace collapsed."""
    if not s:
        return ""
    s = unicodedata.normalize("NFKD", s.casefold().translate(_EXTRA_FOLD))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.split())


def _display(name: str) -> str:
    return " ".join(name.split())


def same_person(a: str | None, b: str | None) -> bool:
    return bool(a) and bool(b) and fold(a) == fold(b)


def _first_token(name: str) -> str:
    parts = fold(name).split()
    return parts[0] if parts else ""


def _people(names: Iterable[str] | None) -> list[str]:
    """Deduplicated display names (first spelling wins), sorted by folded form."""
    seen: dict[str, str] = {}
    for n in names or ():
        d = _display(n) if isinstance(n, str) else ""
        if d and fold(d) not in seen:
            seen[fold(d)] = d
    return [seen[k] for k in sorted(seen)]


def register_names(existing: Iterable[str], new: Iterable[str]) -> list[str]:
    """Known-names registry merge: dedupe case/accent-insensitively, keep the
    first-seen spelling, sorted. Never removes a name."""
    return _people([*existing, *new])


def candidates_for_first_name(first: str, known_names: Iterable[str]) -> list[str]:
    f = fold(first)
    return [n for n in _people(known_names) if f and _first_token(n) == f]


# ---- resolution -------------------------------------------------------------
def _tokens(raw: str) -> list[str]:
    s = _CONTROL.sub(" ", raw.replace(" ", " "))
    s = _PARENS.sub(" ", s).strip().lstrip("@")
    return [t for t in (t.strip(_EDGE_PUNCT) for t in s.split()) if t]


def resolve(
    raw: str | None,
    attendees: Sequence[str] | None,
    global_names: Iterable[str] | None,
    placeholders: frozenset[str] | None = None,
) -> Owner:
    """Classify one raw owner string (FR-O2..O4). ``attendees`` is None or empty
    when the note has no attendee list. Never raises on a string."""
    raw_text = raw if isinstance(raw, str) else None
    tokens = _tokens(raw_text) if raw_text else []
    cleaned = " ".join(tokens)
    if not tokens or fold(cleaned) in (PLACEHOLDERS if placeholders is None else placeholders):
        return Owner(raw_text, "unassigned")
    if len(cleaned) > MAX_OWNER_LEN:
        return Owner(raw_text, "unresolved")

    people = [("attendee", _people(attendees)), ("global", _people(global_names))]
    folded = fold(cleaned)

    # exact full name: attendees first, then the global set
    for source, pool in people:
        for name in pool:
            if fold(name) == folded:
                return Owner(raw_text, "resolved", name, name.split()[0], (), source)

    first_disp, cue = tokens[0], fold(" ".join(tokens[1:]).replace(".", ""))
    first = fold(first_disp)

    candidates: tuple[str, ...] = ()
    for source, pool in people:
        same_first = [n for n in pool if _first_token(n) == first]
        if not same_first:
            continue  # nobody here: fall through to the next pool
        picked = same_first
        if cue:
            picked = [n for n in same_first if fold(" ".join(n.split()[1:])).startswith(cue)]
        if len(picked) == 1:
            how = "initial" if len(same_first) > 1 else source
            how = "global" if source == "global" else how
            return Owner(raw_text, "resolved", picked[0], picked[0].split()[0], (), how)  # type: ignore[arg-type]
        candidates = tuple(picked or same_first)
        break  # ambiguity in this pool is final; never overridden by the next
    return Owner(raw_text, "unresolved", None, first_disp, candidates, None)


# ---- assign -----------------------------------------------------------------
def assign(current: Owner, full_name: str | None, known_names: Iterable[str]) -> AssignResult:
    """FR-O5: the explicit owner correction. Pure; ``store`` persists the result."""
    display = _display(_CONTROL.sub(" ", (full_name or "").replace(" ", " ")))
    if not display:
        raise InvalidName("owner name is empty")
    if len(display.split()) < 2:
        raise InvalidName(f"'{display}' is not a full name (need first and last name)")
    known = {fold(n): n for n in reversed(_people(known_names))}
    hit = known.get(fold(display))
    owner = Owner(current.raw_text, "resolved", hit or display, (hit or display).split()[0], (), "assign")
    warning = None if hit else f"'{display}' is not a known person; no email can be derived reliably"
    return AssignResult(owner, current, hit is not None, warning)


# ---- query helpers ----------------------------------------------------------
def matches_owner_filter(owner: Owner, query: str | None) -> OwnerMatch:
    """FR-L5: whether ``owner`` matches a ``list --owner`` query, and how."""
    q = fold(query)
    if not q:
        return OwnerMatch(False, None)
    if q == "unassigned":
        return OwnerMatch(owner.state == "unassigned", "unassigned" if owner.state == "unassigned" else None)
    if q == "unresolved":
        return OwnerMatch(owner.state == "unresolved", "unresolved" if owner.state == "unresolved" else None)
    if owner.state == "resolved" and owner.full_name:
        if fold(owner.full_name) == q:
            return OwnerMatch(True, "full")
        if " " not in q and _first_token(owner.full_name) == q:
            return OwnerMatch(True, "first")
    elif owner.state == "unresolved" and " " not in q and fold(owner.first_name) == q:
        return OwnerMatch(True, "first")
    return OwnerMatch(False, None)
