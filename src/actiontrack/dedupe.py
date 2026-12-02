"""dedupe: merge exact duplicates, flag possible ones (dedupe/spec.md). Pure.

Ids are assigned by ``store``; here the lowest id of a group survives and the
others become aliases. ``done_by_command`` marks the occurrences that existed
when the user ran ``done`` (store sets it); an open occurrence ingested later
therefore shows up as ``reappeared_open_after_done``.

Decisions (dedupe/plan.md section 3):
- ``normalise``: casefold, collapse all unicode whitespace, strip trailing
  ``. , ; : ! -``. Accents are kept in task text (``café`` != ``cafe``).
- Exact duplicate = both owners resolved to the same person (case/accent
  insensitive) + identical normalised task. Unresolved/unassigned never merge.
- Status: done if any occurrence is ticked or command-done (done is never
  reopened); otherwise open. ``reappeared_open_after_done`` is emitted when an
  open occurrence has a strictly later meeting date than the earliest done
  evidence (unknown dates rank earliest; equal dates are a tie, tie -> done).
- Wording/due come from the latest occurrence by (meeting date, file, line).
- Possible duplicate: same resolved owner (or both unresolved with the same
  first name), after removing owner-name tokens, due words (by/from/on/weekdays/
  months/anything with a digit) and ``to``, both token sets have >= 3 tokens and
  Jaccard >= 0.6 or one set contains the other. Symmetric and deterministic.
  Unresolved vs resolved is never flagged (prefer false negatives).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from itertools import combinations
from typing import Iterable

from .owners import Owner, fold

_TRAILING = ".,;:!- "
SIMILARITY_NUM, SIMILARITY_DEN = 3, 5  # Jaccard threshold 0.6 as an exact fraction
MIN_TOKENS = 3
_NOISE = frozenset(
    "to by from on at eod today tomorrow next end of week month mon monday tue tues tuesday wed weds "
    "wednesday thu thur thurs thursday fri friday sat saturday sun sunday jan january feb february mar "
    "march apr april may jun june jul july aug august sep sept september oct october nov november dec "
    "december".split()
)


def normalise(task: str | None) -> str:
    """The one task-normalisation rule; ``store`` uses it for D13 identity."""
    s = " ".join((task or "").casefold().split())
    return s.rstrip(_TRAILING)


@dataclass(frozen=True)
class Occurrence:
    id: str
    source: str
    line: int
    meeting_date: date | None
    owner: Owner
    task: str
    due_text: str | None = None
    due_date: date | None = None
    checked: bool = False
    done_by_command: bool = False


@dataclass(frozen=True)
class Item:
    id: str
    aliases: tuple[str, ...]
    owner: Owner
    task: str
    due_text: str | None
    due_date: date | None
    status: str  # open | done
    occurrences: tuple[Occurrence, ...]


@dataclass(frozen=True)
class Flag:
    kind: str  # possible_duplicate | reappeared_open_after_done
    item_id: str
    other_id: str | None = None


@dataclass(frozen=True)
class GroupResult:
    groups: list[Item]
    flags: list[Flag]


def _idkey(i: str):
    return [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in re.split(r"(\d+)", i) if p]


def _rank(o: Occurrence):
    return (o.meeting_date is not None, o.meeting_date or date.min, o.source, o.line, _idkey(o.id))


def _done(o: Occurrence) -> bool:
    return o.checked or o.done_by_command


def _group_key(o: Occurrence):
    if o.owner.state == "resolved" and o.owner.full_name:
        return ("r", fold(o.owner.full_name), normalise(o.task))
    return ("s", o.id)  # unresolved / unassigned stay singletons


def _build_item(occs: list[Occurrence]) -> tuple[Item, list[Flag]]:
    occs = sorted(occs, key=_rank)
    ids = sorted((o.id for o in occs), key=_idkey)
    latest = occs[-1]
    flags: list[Flag] = []
    done = [o for o in occs if _done(o)]
    if done:
        first_done = min(done, key=_rank)
        if first_done.meeting_date is None:
            reopened = any(not _done(o) and o.meeting_date is not None for o in occs)
        else:
            reopened = any(not _done(o) and o.meeting_date and o.meeting_date > first_done.meeting_date for o in occs)
        if reopened:
            flags.append(Flag("reappeared_open_after_done", ids[0]))
    item = Item(ids[0], tuple(ids[1:]), latest.owner, latest.task, latest.due_text, latest.due_date,
                "done" if done else "open", tuple(occs))
    return item, flags


def group(occurrences: Iterable[Occurrence]) -> GroupResult:
    buckets: dict[tuple, list[Occurrence]] = {}
    for o in occurrences:
        buckets.setdefault(_group_key(o), []).append(o)
    items, flags = [], []
    for occs in buckets.values():
        item, f = _build_item(occs)
        items.append(item)
        flags += f
    items.sort(key=lambda i: _idkey(i.id))
    for a, b in find_possible_duplicates(items):
        flags += [Flag("possible_duplicate", a, b), Flag("possible_duplicate", b, a)]
    flags.sort(key=lambda f: (f.kind, _idkey(f.item_id), _idkey(f.other_id or "")))
    return GroupResult(items, flags)


# ---- possible duplicates ----------------------------------------------------
def _tokens(item: Item) -> frozenset[str]:
    o = item.owner
    owner_words = set()
    for text in (o.full_name, o.first_name, o.raw_text):
        owner_words |= set(fold(text).replace(".", " ").split())
    out = set()
    for t in normalise(item.task).split():
        t = t.strip(".,;:!?-()\"'")
        if t and t not in _NOISE and t not in owner_words and not any(c.isdigit() for c in t):
            out.add(t)
    return frozenset(out)


def _similar(a: frozenset[str], b: frozenset[str]) -> bool:
    if len(a) < MIN_TOKENS or len(b) < MIN_TOKENS:
        return False
    inter = len(a & b)
    if inter == min(len(a), len(b)):  # one contains the other
        return True
    return inter * SIMILARITY_DEN >= SIMILARITY_NUM * len(a | b)


def _owner_bucket(o: Owner):
    if o.state == "resolved" and o.full_name:
        return ("r", fold(o.full_name))
    if o.state == "unresolved" and o.first_name:
        return ("u", fold(o.first_name))
    return None  # unassigned: never flagged


def find_possible_duplicates(items: Iterable[Item]) -> list[tuple[str, str]]:
    """Unique unordered pairs ``(a_id, b_id)`` with a < b, sorted."""
    buckets: dict[tuple, list[Item]] = {}
    for it in items:
        key = _owner_bucket(it.owner)
        if key:
            buckets.setdefault(key, []).append(it)
    pairs = set()
    for members in buckets.values():
        toks = {m.id: _tokens(m) for m in members}
        for a, b in combinations(sorted(members, key=lambda m: _idkey(m.id)), 2):
            if a.id != b.id and _similar(toks[a.id], toks[b.id]):
                pairs.add((a.id, b.id))
    return sorted(pairs, key=lambda p: (_idkey(p[0]), _idkey(p[1])))
