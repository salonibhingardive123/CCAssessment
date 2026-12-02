"""listing: read-only querying and rendering for ``list`` plus the ``done`` message (list/spec.md).

(Named ``listing`` so it does not shadow the ``list`` builtin.) No I/O, no clock:
today comes in as ``clock.Today``; nothing here writes to the store.

Decisions (list/plan.md section 3):
- ``--status`` is matched case-insensitively here; ``cli`` currently rejects other
  cases as a usage error, which stays the stricter outer rule. Repeated flags and
  ``--owner ""`` are usage errors enforced by ``cli``; an empty/blank owner here
  simply matches nothing.
- Overdue is computed at query time: open AND dated AND due < today.
- Grouped output (one heading per person, ``<First> (unresolved)`` last) is used for a
  first-name query when it matches more than one group or any unresolved item; a lone
  person is listed plainly with the "N items for X" message.
- ``--verbose`` lists every source file:line of an item under its row.
- Table width is 100 code points (wide CJK may misalign; documented, never crashes).
  TASK shrinks first; ID and STATUS are never cut; OWNER/DUE/SOURCE truncate with ``...``.
- Sort: overdue (due asc) -> open (due asc, undated last) -> done (by id); ties by numeric id.
- Zero matches: ``No items for X.`` when the owner filter alone matches nothing,
  otherwise ``No items match.``; empty store: ``No items. Run `actiontrack ingest <folder>` first.``
- Summary counts cover the whole store; ``shown`` is the filtered count.
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date

from . import clock, owners, store
from .store import ItemView

WIDTH = 100
COLUMNS = ("ID", "OWNER", "TASK", "DUE", "STATUS", "SOURCE")
STATUSES = ("open", "done", "overdue")
MIN_TASK = 24
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")
EMPTY_STORE = "No items. Run `actiontrack ingest <folder>` first."


# ---- logic ------------------------------------------------------------------
def is_overdue(item: ItemView, today: date) -> bool:
    return item.status == "open" and item.due_date is not None and item.due_date < today


def sort_key(item: ItemView, today: date) -> tuple:
    num = int(item.id[2:])
    if item.status == "done":
        return (2, date.max, num)
    return (0 if is_overdue(item, today) else 1, item.due_date or date.max, num)


def select(items: list[ItemView], today: date, owner: str | None = None, status: str | None = None,
           due_before: date | None = None) -> list[ItemView]:
    """AND of all given filters, in display order."""
    status = status.lower() if status else None
    if status is not None and status not in STATUSES:
        raise ValueError(f"unknown status {status!r}")
    out = []
    for it in items:
        if owner is not None and not owners.matches_owner_filter(it.owner, owner).match:
            continue
        if status == "open" and it.status != "open":
            continue
        if status == "done" and it.status != "done":
            continue
        if status == "overdue" and not is_overdue(it, today):
            continue
        if due_before is not None and not (it.due_date is not None and it.due_date < due_before):
            continue
        out.append(it)
    return sorted(out, key=lambda i: sort_key(i, today))


# ---- cells ------------------------------------------------------------------
def _clean(text: object) -> str:
    return " ".join(_CONTROL.sub(" ", str(text)).split())


def _trunc(text: str, width: int) -> str:
    return text if len(text) <= width else text[: max(width - 3, 0)] + "..."[: width]


def _group_name(it: ItemView, query_first: str) -> str:
    o = it.owner
    return _clean(o.full_name) if o.state == "resolved" else f"{_clean(o.raw_text or query_first)} (unresolved)"


def owner_cell(o: owners.Owner) -> str:
    if o.state == "resolved":
        return _clean(o.full_name)
    if o.state == "unresolved":
        return f"{_clean(o.raw_text or o.first_name or '?')} (unresolved)"
    return f"unassigned ({_clean(o.raw_text)})" if o.raw_text and o.raw_text.strip() else "unassigned"


def due_cell(it: ItemView) -> str:
    if it.due_date is None:
        return f"- ({_clean(it.due_raw)})" if it.due_raw else "-"
    iso = it.due_date.isoformat()
    text = ("~" if it.due_confidence == "low" else "") + iso
    raw = _clean(it.due_raw) if it.due_raw else ""
    return f"{text} ({raw})" if raw and raw != iso else text


def status_cell(it: ItemView, today: date) -> str:
    return "OVERDUE" if is_overdue(it, today) else it.status


def source_cell(it: ItemView) -> str:
    files = list(dict.fromkeys(o.source_file for o in it.occurrences))
    latest = it.occurrences[-1].source_file
    more = len(set(files) - {latest})
    return _clean(latest) + (f" +{more} more" if more else "")


def flag_texts(it: ItemView) -> list[str]:
    out = []
    if "possible_duplicate" in it.flags:
        out.append("possible duplicate of " + (", ".join(it.related) or "another item"))
    if it.owner.state == "unresolved":
        cands = ", ".join(_clean(c) for c in it.owner.candidates) or "no known candidates"
        out.append(f"unresolved owner (candidates: {cands})")
    if {"low_confidence", "year_assumed"} & set(it.flags) or (it.due_date and it.due_confidence == "low"):
        out.append("low-confidence date")
    if "weekday_date_conflict" in it.flags:
        out.append("weekday/date conflict")
    if {"unparseable", "no_anchor"} & set(it.flags):
        out.append("due date not understood")
    if store.REAPPEARED in it.flags:
        out.append("reappeared open after done")
    return out


# ---- rendering ----------------------------------------------------------------
def _plural(n: int, noun: str = "item") -> str:
    return f"{n} {noun}" + ("" if n == 1 else "s")


def _widths(rows: list[list[str]]) -> list[int]:
    nat = [max([len(c)] + [len(r[i]) for r in rows]) for i, c in enumerate(COLUMNS)]
    caps = {1: 24, 3: 32, 5: 34}  # OWNER, DUE, SOURCE natural caps
    mins = {1: 22, 3: 12, 5: 16}  # never narrower than this (DUE keeps the whole ISO date)
    w = [nat[0], min(nat[1], caps[1]), 0, min(nat[3], caps[3]), nat[4], min(nat[5], caps[5])]
    sep = 2 * (len(COLUMNS) - 1)
    while WIDTH - sep - sum(w) < MIN_TASK:
        i = max(mins, key=lambda k: w[k] - mins[k])
        if w[i] <= mins[i]:
            break
        w[i] -= 1
    w[2] = max(min(nat[2], WIDTH - sep - sum(w)), 4)
    return w


def _line(cells: list[str], w: list[int]) -> str:
    return "  ".join(_trunc(c, w[i]).ljust(w[i]) for i, c in enumerate(cells)).rstrip()


def _table(items: list[ItemView], today: date, w: list[int], verbose: bool) -> list[str]:
    out = []
    for it in items:
        row = [it.id, owner_cell(it.owner), _clean(it.task), due_cell(it), status_cell(it, today), source_cell(it)]
        out.append(_line(row, w))
        extra = [("flags: " + "; ".join(flag_texts(it)))] if flag_texts(it) else []
        if verbose:
            extra.append("sources: " + ", ".join(f"{_clean(o.source_file)}:{o.line}" for o in it.occurrences))
        out += [_trunc("    " + e, WIDTH) for e in extra]
    return out


def _owner_message(shown: list[ItemView], query: str) -> tuple[list[str], list[tuple[str, list[ItemView]]] | None]:
    """Header message lines and, for grouped first-name queries, the (heading, items) groups."""
    q = owners.fold(query)
    q_disp = _clean(query)
    if q == "unassigned":
        return [f"{_plural(len(shown))} unassigned (original owner text shown)"], None
    if q == "unresolved":
        return [f"{_plural(len(shown))} with unresolved owners. "
                'Run `actiontrack assign <id> "<Full Name>"` to fix one.'], None
    kinds = {owners.matches_owner_filter(i.owner, query).kind for i in shown}
    if kinds <= {"full"}:
        return [f"{_plural(len(shown))} for {_clean(shown[0].owner.full_name)}"], None
    groups: dict[str, list[ItemView]] = defaultdict(list)
    for it in shown:
        groups[_group_name(it, q_disp)].append(it)
    unresolved = [g for g in groups if g.endswith("(unresolved)")]
    if len(groups) == 1 and not unresolved:
        name = next(iter(groups))
        return [f"{_plural(len(shown))} for {name}"], None
    people = sorted(g for g in groups if g not in unresolved)
    parts = [f"{g} ({_plural(len(groups[g]))})" for g in people]
    k = sum(len(groups[g]) for g in unresolved)
    if k:
        parts.append(f"{_plural(k)} with an unresolved owner")
    msg = f"'{q_disp}' matched " + (", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) > 1 else parts[0])
    ordered = [(g, groups[g]) for g in people] + [(g, groups[g]) for g in sorted(unresolved)]
    return [msg + ". Shown grouped by person; they are different people."], ordered


def render_list(items: list[ItemView], today: clock.Today, *, owner: str | None = None,
                status: str | None = None, due_before: date | None = None, verbose: bool = False) -> str:
    """Full ``list`` output for the given store items and filters (all of them, unfiltered)."""
    lines: list[str] = []
    if today.is_override:
        lines.append(f"Today: {today.date.isoformat()} (override)")
    if not items:
        return "\n".join(lines + [EMPTY_STORE]) + "\n"

    shown = select(items, today.date, owner, status, due_before)
    if not shown:
        owner_only = owner is not None and not select(items, today.date, owner)
        lines.append(f"No items for {_clean(owner)}." if owner_only else "No items match.")
        return "\n".join(lines + _summary(items, today.date, 0)) + "\n"

    groups = None
    if owner is not None:
        msg, groups = _owner_message(shown, owner)
        lines += msg
    rows = [[i.id, owner_cell(i.owner), _clean(i.task), due_cell(i), status_cell(i, today.date), source_cell(i)]
            for i in shown]
    w = _widths(rows)
    lines.append(_line(list(COLUMNS), w))
    if groups:
        for heading, members in groups:
            lines.append(f"== {heading} ==")
            lines += _table(members, today.date, w, verbose)
    else:
        lines += _table(shown, today.date, w, verbose)
    return "\n".join(lines + _summary(items, today.date, len(shown))) + "\n"


def _summary(items: list[ItemView], today: date, shown: int) -> list[str]:
    opn = sum(i.status == "open" for i in items)
    over = sum(is_overdue(i, today) for i in items)
    return ["", f"Total {len(items)}, open {opn}, overdue {over}, done {len(items) - opn}; shown {shown}"]


# ---- done presentation (FR-X1..X3) ---------------------------------------------
def done_message(result: store.DoneResult, task: str | None = None, given: str | None = None) -> str:
    if result.kind == "done":
        return f"Marked {result.item_id} done: {_clean(task or '')} (was open)"
    if result.kind == "already_done":
        return f"{result.item_id} is already done ({result.via})"
    return f"No item with id {_clean(given)}" if given is not None else "No such item"
