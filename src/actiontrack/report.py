"""report: renders an IngestResult as the plain-text ingest report (report/spec.md).

Pure function: no I/O, no clock, no colour. It formats only; every decision was
made by ingest.

Decisions (report/plan.md section 3):
- 14 numbered sections in fixed order; a section without entries shows ``none``.
- Lines wrap at WIDTH (100) code points with a hanging indent; only a single token
  longer than the width is split. Output is LF-only and ends with exactly one ``\\n``.
- Entries are sorted by (file, line, id, detail) with ordinal comparison, so the
  order of ``result.events`` never matters.
- "(already known)" markers are not implemented: persistent issues are listed on
  every run.
- Summary numbers come from the result's counts. ``files ignored`` there excludes
  sub-directories (ingest does not count them as files) while section 5 lists them too.
- ``item_found``/``new_item``/``unchanged_item`` events feed the summary counts only;
  they have no section of their own. ``unparseable_date`` is shown under Salvaged notes
  (due dates left unresolved). Parser warnings (``item_skipped`` with free text) are
  listed under section 7 after the look-alike lines.
- Parse-error text is already one line; here it is truncated to MAX_REASON chars.
"""

from __future__ import annotations

import re
import textwrap

from .ingest import IngestEvent, IngestResult

WIDTH = 100
MAX_REASON = 200
LOOKALIKE_KINDS = {"quote": "quoted", "fence": "code-fenced", "comment": "HTML-commented"}

TITLES = (
    "Header", "Summary", "Files processed", "Skipped / malformed files", "Ignored files",
    "Salvaged notes", "Skipped items / look-alikes", "Ambiguous owners", "Unassigned items",
    "Low-confidence dates", "Date conflicts", "Possible duplicates", "Reappeared open after done",
    "Next steps",
)

_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")


def render_ingest_report(result: IngestResult) -> str:
    by_kind: dict[str, list[IngestEvent]] = {}
    for ev in sorted(result.events, key=_sort_key):
        by_kind.setdefault(ev.kind, []).append(ev)

    def of(*kinds: str) -> list[IngestEvent]:
        return sorted((e for k in kinds for e in by_kind.get(k, [])), key=_sort_key)

    unresolved = of("ambiguous_owner")
    bodies = [
        _header(result),
        _summary(result),
        [_entry(e, _count_text(e.detail)) for e in of("processed")],
        [_entry(e, _reason(e.detail)) for e in of("file_skipped")],
        [_entry(e, f"ignored ({_clean(e.detail)})") for e in of("file_ignored")],
        [_entry(e, _salvaged(e)) for e in of("salvaged_unknown_meeting_date", "unparseable_date")],
        _lookalikes(of("item_skipped")),
        [_entry(e, _ambiguous(e)) for e in unresolved],
        [_entry(e, e.detail) for e in of("unassigned_owner")],
        [_entry(e, e.detail) for e in of("low_confidence_date")],
        [_entry(e, _conflict(e)) for e in of("weekday_date_conflict", "header_filename_mismatch")],
        [_entry(e, e.detail) for e in of("possible_duplicate")],
        [_entry(e, e.detail) for e in of("reappeared_open_after_done")],
        _next_steps(unresolved),
    ]
    out: list[str] = []
    for n, (title, body) in enumerate(zip(TITLES, bodies), 1):
        if out:
            out.append("")
        out.append(f"{n}. {title}")
        out.extend(body or ["  none"])
    return "\n".join(out) + "\n"


# ---- sections ---------------------------------------------------------------
def _header(r: IngestResult) -> list[str]:
    today = r.today.date.isoformat() + (" (override)" if r.today.is_override else "")
    return [*_wrap(f"Folder: {_clean(r.folder)}"), f"  Today: {today}"]


def _summary(r: IngestResult) -> list[str]:
    lines = [
        f"  Files: found {r.files_found}, processed {r.files_processed}, "
        f"skipped {r.files_skipped}, ignored {r.files_ignored}",
        f"  Items: found {r.items_found}, new {r.items_new}, unchanged {r.items_unchanged}, "
        f"marked done on ingest {r.items_done_on_ingest}",
        f"  Look-alike lines skipped: {r.lookalikes_skipped}",
    ]
    if r.no_changes:
        lines.append("  No changes since last ingest.")
    return lines


def _lookalikes(events: list[IngestEvent]) -> list[str]:
    looks = [e for e in events if e.detail in LOOKALIKE_KINDS]
    notes = [e for e in events if e.detail not in LOOKALIKE_KINDS]
    if not events:
        return []
    lines = []
    if looks:
        lines.append(f"  {len(looks)} look-alike line(s) excluded:")
        lines += [_entry(e, f"{LOOKALIKE_KINDS[e.detail]} checkbox line", indent=4) for e in looks]
    if notes:
        lines.append(f"  {len(notes)} parser warning(s):")
        lines += [_entry(e, e.detail, indent=4) for e in notes]
    return lines


def _next_steps(unresolved: list[IngestEvent]) -> list[str]:
    if not unresolved:
        return []
    first = next((e.item_id for e in unresolved if e.item_id), "<id>")
    return _wrap(f'{len(unresolved)} unresolved owner(s): run actiontrack assign {first} "<Full Name>"')


# ---- per-event text -----------------------------------------------------------
def _count_text(detail: str) -> str:
    return _clean(detail) or "0 items"


def _reason(detail: str) -> str:
    text = _clean(detail)
    if text.startswith("parse error:") and len(text) > MAX_REASON:
        text = text[: MAX_REASON - 3] + "..."
    return text


def _salvaged(e: IngestEvent) -> str:
    if e.kind == "unparseable_date":
        return f"due date unresolved: {_clean(e.detail)}"
    return f"ingested with {_clean(e.detail)}"


def _ambiguous(e: IngestEvent) -> str:
    raw, sep, cands = e.detail.rpartition(": ")
    if not sep:
        raw, cands = e.detail, "no known match"
    if cands == "no known match":
        cands = "no known candidates"
    else:
        cands = "candidates: " + cands
    return f"{_clean(raw)} -> {_clean(cands)}"


def _conflict(e: IngestEvent) -> str:
    label = "weekday/date conflict" if e.kind == "weekday_date_conflict" else "header/filename date mismatch"
    return f"{label}: {_clean(e.detail)}" if e.detail else label


# ---- formatting helpers -------------------------------------------------------
def _sort_key(e: IngestEvent) -> tuple:
    return (e.file, e.line or 0, e.item_id or "", e.kind, e.detail)


def _clean(text: str) -> str:
    """One line, no control characters (so no ANSI escapes either)."""
    return " ".join(_CONTROL.sub(" ", text).split())


def _where(e: IngestEvent) -> str:
    return _clean(e.file) + (f":{e.line}" if e.line else "")


def _entry(e: IngestEvent, text: str, indent: int = 2) -> str:
    head = f"{e.item_id}  " if e.item_id else ""
    return "\n".join(_wrap(f"{head}{_where(e)}  {_clean(text)}".rstrip(), indent))


def _wrap(text: str, indent: int = 2) -> list[str]:
    lines = textwrap.wrap(
        text, WIDTH, initial_indent=" " * indent, subsequent_indent=" " * (indent + 4),
        break_long_words=True, break_on_hyphens=False, drop_whitespace=True)
    return lines or [" " * indent + text]

