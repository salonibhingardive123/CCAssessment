"""ingest: orchestrates one ``ingest <folder>`` run (ingest/spec.md).

Discover -> read -> parse (pass 1, collects attendees) -> resolve + upsert
(pass 2) -> one atomic store commit. Never crashes on a bad file: every
per-file failure becomes a ``file_skipped`` event and the run continues.

Decisions (ingest/plan.md section 3):
- Not recursive. Subdirectories are reported once as ``file_ignored`` ("directory")
  and are not counted as files. Hidden ``.x.md`` files are processed.
- File names sort ordinally (code point), so ``10.md`` < ``9.md`` < ``B.md`` < ``a.md``.
- Strict UTF-8 (BOM ok). NUL bytes, invalid UTF-8 and UTF-16 -> "not readable
  text (binary/garbage)"; files over MAX_BYTES -> "... (too large)"; read errors
  (e.g. a locked file) -> "cannot read file (<reason>)".
- Source identity is the base name (as in ``store``): the same file names in another
  folder are the same notes.
- Names known for owner resolution = store registry + attendees of every note that
  parsed successfully (even if its pass-2 later fails). Skipped files add none.
- A reworded task is a new occurrence; the old one is kept. Removed notes keep their items.
- A file is all-or-nothing: if resolving any of its items raises, none of its
  items or events are kept, only a ``file_skipped`` event ("parse error: <msg>").
- Events beyond spec section 6: ``unparseable_date`` (due text that could not be
  resolved, or relative text with no meeting date).
- ``no_changes`` is true when the store bytes did not change (nothing saved).
- Run-level problems (folder, corrupt store, failed write) raise ``IngestRunError``
  before anything is written; the store write is atomic (``store.save``).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field, replace
from pathlib import Path

from . import clock, dates, owners, parser, store

MAX_BYTES = 10 * 1024 * 1024
EMPTY = "empty file"
UNREADABLE = "not readable text (binary/garbage)"

EVENT_KINDS = (
    "processed", "item_found", "item_skipped", "file_skipped", "file_ignored", "ambiguous_owner",
    "unassigned_owner", "low_confidence_date", "unparseable_date", "weekday_date_conflict",
    "header_filename_mismatch", "salvaged_unknown_meeting_date", "possible_duplicate",
    "reappeared_open_after_done", "new_item", "unchanged_item",
)


class IngestRunError(Exception):
    """A run-level failure (exit 1); the store was not modified."""


@dataclass(frozen=True)
class IngestEvent:
    file: str
    kind: str
    detail: str = ""
    line: int | None = None
    item_id: str | None = None


@dataclass(frozen=True)
class IngestResult:
    folder: str
    today: clock.Today
    files_found: int = 0  # non-directory entries
    files_processed: int = 0
    files_skipped: int = 0
    files_ignored: int = 0
    items_found: int = 0
    items_new: int = 0
    items_unchanged: int = 0  # includes occurrences whose fields were refreshed in place
    items_done_on_ingest: int = 0
    lookalikes_skipped: int = 0
    no_changes: bool = False
    events: tuple[IngestEvent, ...] = ()


@dataclass
class _Read:
    name: str
    note: parser.ParsedNote


@dataclass
class _FileWork:
    occurrences: list[store.OccurrenceIn] = field(default_factory=list)
    events: list[tuple[IngestEvent, str | None]] = field(default_factory=list)  # (event, identity key)
    checked: int = 0


def ingest_folder(folder: str | os.PathLike, data_path: str | os.PathLike, today: clock.Today) -> IngestResult:
    folder = Path(folder)
    names = _list_folder(folder)
    try:
        st = store.Store.load(data_path)
    except store.StoreError as exc:
        raise IngestRunError(str(exc)) from exc

    events: list[IngestEvent] = []
    pending: list[tuple[IngestEvent, str | None]] = []
    skipped = ignored = found = 0

    # ---- discover + pass 1: read and parse
    reads: list[_Read] = []
    for name in names:
        path = folder / name
        if path.is_dir():
            events.append(IngestEvent(name, "file_ignored", "directory"))
            continue
        found += 1
        if not name.lower().endswith(".md"):
            ignored += 1
            events.append(IngestEvent(name, "file_ignored", "not .md"))
            continue
        text, why = _read_text(path)
        note = None
        if text is not None:
            try:
                note = parser.parse_note(text)
            except Exception as exc:  # FR-I11: one bad file never aborts the run
                why = f"parse error: {_msg(exc)}"
        if note is None:
            skipped += 1
            events.append(IngestEvent(name, "file_skipped", why or UNREADABLE))
            continue
        reads.append(_Read(name, note))

    # ---- known names (FR-O3): registry + attendees of every parsed note
    st.register_names(n for r in reads for n in r.note.attendees)
    known = st.known_names()

    # ---- pass 2: resolve per file, all-or-nothing per file
    batch: list[store.OccurrenceIn] = []
    processed = items_found = done_on_ingest = lookalikes = 0
    for r in reads:
        try:
            work = _resolve_file(r, known)
        except Exception as exc:
            skipped += 1
            events.append(IngestEvent(r.name, "file_skipped", f"parse error: {_msg(exc)}"))
            continue
        processed += 1
        items_found += len(work.occurrences)
        done_on_ingest += work.checked
        lookalikes += len(r.note.skipped_lookalikes)
        batch += work.occurrences
        pending += work.events

    # ---- upsert everything, then dedupe/regroup happens inside the store
    existing = {o.key for it in st.all() for o in it.occurrences}
    keys = [store.identity_key(o.source_file, o.raw_owner_text, o.task_text) for o in batch]
    counts = st.upsert_occurrences(batch)
    key_to_occ = {o.key: o for it in st.all() for o in it.occurrences}
    new_keys = {k for k in keys if k not in existing}

    for ev, key in pending:
        if key is not None:
            ev = replace(ev, item_id=key_to_occ[key].id)
        events.append(ev)
    for k, o in zip(keys, batch):
        occ = key_to_occ[k]
        kind = "new_item" if k in new_keys else "unchanged_item"
        events.append(IngestEvent(occ.source_file, kind, o.task_text, o.line, occ.id))
        if occ.reappeared and not o.checked:
            events.append(IngestEvent(occ.source_file, "reappeared_open_after_done", o.task_text, o.line, occ.id))
    events += _duplicate_events(st)

    try:
        saved = st.save()
    except store.StoreError as exc:
        raise IngestRunError(str(exc)) from exc

    events.sort(key=lambda e: (e.file, e.line or 0))  # stable: ties keep generation order
    return IngestResult(
        folder=str(folder), today=today, files_found=found, files_processed=processed,
        files_skipped=skipped, files_ignored=ignored, items_found=items_found,
        items_new=len(new_keys), items_unchanged=len(set(keys) - new_keys),
        items_done_on_ingest=done_on_ingest, lookalikes_skipped=lookalikes,
        no_changes=not saved, events=tuple(events))


# ---- helpers ----------------------------------------------------------------
def _msg(exc: Exception) -> str:
    return " ".join(str(exc).split()) or type(exc).__name__


def _list_folder(folder: Path) -> list[str]:
    if not folder.exists():
        raise IngestRunError(f"folder not found: {folder}")
    if not folder.is_dir():
        raise IngestRunError(f"not a folder: {folder}")
    try:
        return sorted(os.listdir(folder))
    except OSError as exc:
        raise IngestRunError(f"cannot read folder {folder}: {exc.strerror or exc}") from exc


def _read_text(path: Path) -> tuple[str | None, str | None]:
    """(text, None) or (None, reason)."""
    try:
        if path.stat().st_size > MAX_BYTES:
            return None, UNREADABLE.rstrip(")") + ", too large)"
        raw = path.read_bytes()
    except OSError as exc:
        return None, f"cannot read file ({exc.strerror or exc})"
    if b"\x00" in raw:
        return None, UNREADABLE
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None, UNREADABLE
    if not text.strip():
        return None, EMPTY
    return text, None


def _resolve_file(r: _Read, known: list[str]) -> _FileWork:
    note, name = r.note, r.name
    w = _FileWork()

    def ev(kind: str, detail: str = "", line: int | None = None, key: str | None = None) -> None:
        w.events.append((IngestEvent(name, kind, detail, line), key))

    ev("processed", f"{len(note.items)} items")
    for lk in note.skipped_lookalikes:
        ev("item_skipped", lk.kind, lk.line)
    for warning in note.warnings:
        ev("item_skipped", warning)

    meeting = dates.resolve_meeting_date(note.date_text, name)
    for f in meeting.flags:
        if f.kind == "header_filename_mismatch":
            ev("header_filename_mismatch", f.detail)
        elif f.kind == "weekday_date_conflict":
            ev("weekday_date_conflict", f"meeting date: {note.date_text}")
        elif f.kind == "low_confidence":
            ev("low_confidence_date", f"meeting date {meeting.date} {f.detail}")
    if meeting.date is None:
        missing = "no meeting date" + ("" if note.attendees_present else ", no attendee list")
        ev("salvaged_unknown_meeting_date", missing)

    attendees = note.attendees if note.attendees_present else None
    for item in note.items:
        owner = owners.resolve(item.owner_text, attendees, known)
        due = dates.resolve_due(item.due_text, meeting.date)
        occ = store.OccurrenceIn(
            source_file=name, task_text=item.task_text, line=item.line, raw_owner_text=item.owner_text,
            owner=owner, meeting_date=meeting.date, meeting_date_confidence=meeting.confidence,
            due_raw=due.raw, due_date=due.date, due_confidence=due.confidence,
            flags=tuple(sorted({f.kind for f in due.flags})), checked=item.checked)
        key = store.identity_key(name, item.owner_text, item.task_text)
        w.occurrences.append(occ)
        w.checked += item.checked
        ev("item_found", item.task_text, item.line, key)
        if owner.state == "unresolved":
            cands = ", ".join(owner.candidates) or "no known match"
            ev("ambiguous_owner", f"{item.owner_text!r}: {cands}", item.line, key)
        elif owner.state == "unassigned":
            ev("unassigned_owner", f"{item.owner_text or '(no owner)'}: {item.task_text}", item.line, key)
        for f in due.flags:
            if f.kind == "weekday_date_conflict":
                ev("weekday_date_conflict", f"due {due.raw!r} -> {due.date}", item.line, key)
        if any(f.kind in ("low_confidence", "year_assumed") for f in due.flags):
            ev("low_confidence_date", f"due {due.raw!r} -> {due.date}", item.line, key)
        if any(f.kind in ("unparseable", "no_anchor") for f in due.flags):
            why = ", ".join(f.kind for f in due.flags if f.kind in ("unparseable", "no_anchor"))
            ev("unparseable_date", f"due {due.raw!r} left undated ({why})", item.line, key)
    return w


def _duplicate_events(st: store.Store) -> list[IngestEvent]:
    items = {i.id: i for i in st.all()}
    out = []
    for i in items.values():
        for other in i.related:
            if other in items and i.id < other:
                o = items[other]
                last = i.occurrences[-1]
                out.append(IngestEvent(last.source_file, "possible_duplicate",
                                       f"{i.id} ~ {o.id}: {i.task!r} | {o.task!r}", last.line, i.id))
    return out

