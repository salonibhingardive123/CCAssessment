"""store: the single source of truth on disk (store/spec.md). No network, no clock.

Decisions (store/plan.md section 3):
- File: pretty-printed JSON, sorted keys, LF, UTF-8 without BOM; a BOM or CRLF
  on read is tolerated. Default ``./actiontrack-data.json`` (see ``default_path``).
- Occurrence identity (D13) is a JSON array ``[base_name(file), raw_owner_text,
  normalise(task)]``, so it cannot collide and ignores the directory a note was
  read from. It never involves the resolved owner.
- Ids belong to occurrences: ``A-`` + zero-padded counter (grows past 9999),
  assigned at first sight in (file name, line) order and never recycled. An item
  is a ``dedupe`` group; its id is the lowest occurrence id and the others are
  aliases that resolve to it (so merged-away ids leave visible gaps).
- Status is derived: done evidence (``checked`` or ``done_by_command``) is
  sticky on every occurrence, so nothing here can move done -> open. A re-ingested
  open occurrence of a done item sets the ``reappeared`` marker (item flag
  ``reappeared_open_after_done``). Status/flag semantics come from ``dedupe``.
- Zero-byte (or whitespace-only) file = corrupt. Missing ``schema_version`` or any
  version other than 1 is refused (newer says so explicitly); nothing is migrated yet.
- Writes: temp file in the same directory, fsync, ``os.replace``; the temp file is
  removed on failure and stale ones are never read. A save is skipped when the
  serialised state equals what was loaded. Concurrency: no lock; two writers are
  last-writer-wins, never corrupt (atomic replace).
- ``transaction(path)`` loads, yields, and saves once on success only.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import Iterable, Iterator, Literal

from . import dedupe, owners
from .owners import Owner

SCHEMA_VERSION = 1
DEFAULT_FILENAME = "actiontrack-data.json"
REAPPEARED = "reappeared_open_after_done"
_ID_RE = re.compile(r"[Aa]-(\d+)")


# ---- errors -----------------------------------------------------------------
class StoreError(Exception):
    """Base class; ``path`` is the data file and is always part of the message."""

    def __init__(self, path: str | Path, message: str):
        self.path = Path(path)
        self.message = message
        super().__init__(f"{message}: {self.path}")


class CorruptStoreError(StoreError):
    pass


class SchemaVersionError(StoreError):
    pass


class StoreIOError(StoreError):
    pass


# ---- types ------------------------------------------------------------------
@dataclass(frozen=True)
class OccurrenceIn:
    """One line of one note, as handed over by ingest."""

    source_file: str
    task_text: str
    line: int = 1
    raw_owner_text: str | None = None
    owner: Owner = Owner(None, "unassigned")
    meeting_date: date | None = None
    meeting_date_confidence: str = "none"
    due_raw: str | None = None
    due_date: date | None = None
    due_confidence: str = "none"
    flags: tuple[str, ...] = ()
    checked: bool = False


@dataclass(frozen=True)
class StoredOccurrence:
    id: str
    key: str
    source_file: str
    line: int
    meeting_date: date | None
    meeting_date_confidence: str
    raw_owner_text: str | None
    task_text: str
    due_raw: str | None
    due_date: date | None
    due_confidence: str
    flags: tuple[str, ...]
    checked: bool
    done_by_command: bool
    reappeared: bool
    owner: Owner


@dataclass(frozen=True)
class ItemView:
    id: str
    aliases: tuple[str, ...]
    owner: Owner
    task: str
    task_norm: str
    due_raw: str | None
    due_date: date | None
    due_confidence: str
    status: Literal["open", "done"]
    done_via: Literal["command", "checked"] | None
    occurrences: tuple[StoredOccurrence, ...]
    flags: tuple[str, ...]
    owner_override: str | None
    related: tuple[str, ...] = ()  # ids flagged possible_duplicate with this item


@dataclass(frozen=True)
class UpsertCounts:
    new: int = 0
    unchanged: int = 0
    updated: int = 0
    reappeared_open_after_done: int = 0


@dataclass(frozen=True)
class DoneResult:
    kind: Literal["done", "already_done", "not_found"]
    item_id: str | None = None
    via: str | None = None
    old_status: str | None = None
    new_status: str | None = None


@dataclass(frozen=True)
class SetOwnerResult:
    kind: Literal["ok", "not_found"]
    item: ItemView | None = None
    previous: Owner | None = None
    warning: str | None = None
    absorbed: tuple[str, ...] = ()  # ids that became aliases because of this assign


# ---- helpers ----------------------------------------------------------------
def default_path(cwd: str | Path | None = None) -> Path:
    return Path(cwd if cwd is not None else os.getcwd()) / DEFAULT_FILENAME


def _base(source_file: str) -> str:
    return re.split(r"[\\/]", str(source_file))[-1]


def identity_key(source_file: str, raw_owner_text: str | None, task: str) -> str:
    """D13: file (base name) + raw owner text + normalised task, collision-safe."""
    return json.dumps([_base(source_file), raw_owner_text or "", dedupe.normalise(task)],
                      ensure_ascii=False, separators=(",", ":"))


def parse_id(text: object) -> str | None:
    """Canonical id (``A-0007``) for a user-typed id, or None if malformed."""
    if not isinstance(text, str):
        return None
    m = _ID_RE.fullmatch(text.strip())
    return f"A-{int(m.group(1)):04d}" if m else None


def _num(item_id: str) -> int:
    return int(item_id[2:])


def _iso(d: date | None) -> str | None:
    return d.isoformat() if d else None


def _date(v: object) -> date | None:
    return date.fromisoformat(v) if v is not None else None  # type: ignore[arg-type]


def _owner_json(o: Owner) -> dict:
    return {"raw_text": o.raw_text, "state": o.state, "full_name": o.full_name,
            "first_name": o.first_name, "candidates": list(o.candidates), "source": o.source}


def _owner_from(d: dict) -> Owner:
    if d["state"] not in ("resolved", "unresolved", "unassigned"):
        raise ValueError("bad owner state")
    return Owner(d["raw_text"], d["state"], d["full_name"], d["first_name"], tuple(d["candidates"]), d["source"])


def _rec_json(r: StoredOccurrence) -> dict:
    return {"id": r.id, "source_file": r.source_file, "line": r.line, "meeting_date": _iso(r.meeting_date),
            "meeting_date_confidence": r.meeting_date_confidence, "raw_owner_text": r.raw_owner_text,
            "task_text": r.task_text, "due_raw": r.due_raw, "due_date": _iso(r.due_date),
            "due_confidence": r.due_confidence, "flags": list(r.flags), "checked": r.checked,
            "done_by_command": r.done_by_command, "reappeared": r.reappeared, "owner": _owner_json(r.owner)}


def _rec_from(d: dict) -> StoredOccurrence:
    rid = d["id"]
    if parse_id(rid) != rid or not isinstance(d["line"], int):
        raise ValueError("bad occurrence")
    flags = d["flags"]
    if not isinstance(flags, list) or not all(isinstance(f, str) for f in flags):
        raise ValueError("bad flags")
    raw = d["raw_owner_text"]
    return StoredOccurrence(
        rid, identity_key(d["source_file"], raw, d["task_text"]), d["source_file"], d["line"],
        _date(d["meeting_date"]), d["meeting_date_confidence"], raw, d["task_text"], d["due_raw"],
        _date(d["due_date"]), d["due_confidence"], tuple(flags), bool(d["checked"]),
        bool(d["done_by_command"]), bool(d["reappeared"]), _owner_from(d["owner"]))


# ---- the store ---------------------------------------------------------------
class Store:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._recs: dict[str, StoredOccurrence] = {}  # identity key -> occurrence
        self._overrides: dict[str, str] = {}  # identity key -> assigned full name
        self._names: list[str] = []
        self._next = 1
        self._items: list[ItemView] = []
        self._lookup: dict[str, ItemView] = {}  # item id and alias -> item
        self._alias: dict[str, str] = {}
        self._dedupe_reappeared: set[str] = set()
        self._baseline: bytes = b""
        self.rebuild_groups()
        self._baseline = self.dumps()

    # -- loading / saving
    @classmethod
    def load(cls, path: str | Path) -> "Store":
        st = cls(path)
        if st.path.is_dir():
            raise StoreIOError(st.path, "data path is a directory")
        try:
            raw = st.path.read_bytes()
        except FileNotFoundError:
            return st
        except OSError as e:
            raise StoreIOError(st.path, f"cannot read data file ({e.strerror or e})") from e
        if not raw.strip():
            raise CorruptStoreError(st.path, "data file is empty (zero bytes); refusing to overwrite it")
        try:
            doc = json.loads(raw.decode("utf-8-sig"))
        except (UnicodeDecodeError, ValueError) as e:
            raise CorruptStoreError(st.path, f"data file is not valid JSON ({e}); refusing to overwrite it") from e
        st._populate(doc)
        st.rebuild_groups()
        st._baseline = st.dumps()
        return st

    def _populate(self, doc: object) -> None:
        if not isinstance(doc, dict):
            raise CorruptStoreError(self.path, "data file is not a JSON object")
        version = doc.get("schema_version")
        if not isinstance(version, int) or isinstance(version, bool):
            raise SchemaVersionError(self.path, "data file has no valid schema_version; refusing to use it")
        if version > SCHEMA_VERSION:
            raise SchemaVersionError(
                self.path, f"data file uses newer schema version {version} (this build supports {SCHEMA_VERSION})")
        if version < SCHEMA_VERSION:
            raise SchemaVersionError(self.path, f"unsupported old schema version {version}")
        try:
            recs = [_rec_from(d) for d in doc["occurrences"]]
            overrides = {str(k): str(v) for k, v in doc["overrides"].items()}
            names = [str(n) for n in doc["known_names"]]
            next_id = int(doc["next_id"])
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            raise CorruptStoreError(self.path, f"data file is malformed ({e!r})") from e
        if len({r.key for r in recs}) != len(recs) or len({r.id for r in recs}) != len(recs) or any(
                _num(r.id) >= next_id for r in recs):
            raise CorruptStoreError(self.path, "data file is inconsistent (duplicate or out-of-range ids)")
        self._recs = {r.key: r for r in recs}
        self._overrides = overrides
        self._names = owners.register_names([], names)
        self._next = next_id

    def dumps(self) -> bytes:
        recs = sorted(self._recs.values(), key=lambda r: _num(r.id))
        doc = {"schema_version": SCHEMA_VERSION, "next_id": self._next, "known_names": list(self._names),
               "aliases": dict(self._alias), "overrides": dict(self._overrides),
               "occurrences": [_rec_json(r) for r in recs]}
        return (json.dumps(doc, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")

    def save(self) -> bool:
        """Atomically persist; returns False (and touches nothing) if nothing changed."""
        data = self.dumps()
        if data == self._baseline:
            return False
        tmp: str | None = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=f".{self.path.name}.", suffix=".tmp", dir=self.path.parent)
            with os.fdopen(fd, "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
            tmp = None
        except OSError as e:
            raise StoreIOError(self.path, f"cannot write data file ({e.strerror or e})") from e
        finally:
            if tmp is not None:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
        self._baseline = data
        return True

    # -- grouping
    def _effective_owner(self, r: StoredOccurrence) -> Owner:
        name = self._overrides.get(r.key)
        if name:
            return Owner(r.owner.raw_text, "resolved", name, name.split()[0], (), "assign")
        return r.owner

    def rebuild_groups(self) -> list[ItemView]:
        recs = sorted(self._recs.values(), key=lambda r: _num(r.id))
        by_id = {r.id: r for r in recs}
        result = dedupe.group(
            dedupe.Occurrence(r.id, r.source_file, r.line, r.meeting_date, self._effective_owner(r), r.task_text,
                              r.due_raw, r.due_date, r.checked, r.done_by_command) for r in recs)
        kinds: dict[str, set[str]] = {}
        related: dict[str, set[str]] = {}
        for f in result.flags:
            kinds.setdefault(f.item_id, set()).add(f.kind)
            if f.other_id:
                related.setdefault(f.item_id, set()).add(f.other_id)
        items: list[ItemView] = []
        lookup: dict[str, ItemView] = {}
        alias: dict[str, str] = {}
        for g in result.groups:
            occs = tuple(by_id[o.id] for o in g.occurrences)
            latest = occs[-1]
            flags = set(latest.flags) | kinds.get(g.id, set())
            if any(o.reappeared for o in occs):
                flags.add(REAPPEARED)
            via = ("command" if any(o.done_by_command for o in occs)
                   else "checked" if any(o.checked for o in occs) else None)
            view = ItemView(
                g.id, g.aliases, g.owner, g.task, dedupe.normalise(g.task), latest.due_raw, latest.due_date,
                latest.due_confidence, g.status, via if g.status == "done" else None,  # type: ignore[arg-type]
                occs, tuple(sorted(flags)), self._overrides.get(latest.key),
                tuple(sorted(related.get(g.id, ()), key=_num)))
            items.append(view)
            lookup[g.id] = view
            for a in g.aliases:
                lookup[a] = view
                alias[a] = g.id
        self._items, self._lookup, self._alias = items, lookup, alias
        self._dedupe_reappeared = {i for i, k in kinds.items() if REAPPEARED in k}
        return list(items)

    # -- reads
    def _resolve(self, item_id: object) -> ItemView | None:
        canon = parse_id(item_id)
        return self._lookup.get(canon) if canon else None

    def get(self, item_id: object) -> ItemView | None:
        return self._resolve(item_id)

    def all(self) -> list[ItemView]:
        return list(self._items)

    def find(self, status: str | None = None, owner: str | None = None) -> list[ItemView]:
        out = []
        for it in self._items:
            if status is not None and it.status != status:
                continue
            if owner is not None and not owners.matches_owner_filter(it.owner, owner).match:
                continue
            out.append(it)
        return out

    # -- writes (in memory; call save() or use transaction())
    def upsert_occurrences(self, batch: Iterable[OccurrenceIn]) -> UpsertCounts:
        prepared: dict[str, OccurrenceIn] = {}
        for o in batch:
            key = identity_key(o.source_file, o.raw_owner_text, o.task_text)
            prev = prepared.get(key)
            prepared[key] = replace(o, checked=o.checked or prev.checked) if prev else o
        if not prepared:
            return UpsertCounts()
        order = sorted(prepared, key=lambda k: (_base(prepared[k].source_file), prepared[k].line, k))
        new = unchanged = updated = reappeared = 0
        new_open: list[str] = []
        for key in order:
            o = prepared[key]
            old = self._recs.get(key)
            fields = dict(
                source_file=_base(o.source_file), line=o.line, meeting_date=o.meeting_date,
                meeting_date_confidence=o.meeting_date_confidence, raw_owner_text=o.raw_owner_text,
                task_text=o.task_text, due_raw=o.due_raw, due_date=o.due_date, due_confidence=o.due_confidence,
                flags=tuple(o.flags), owner=o.owner)
            if old is None:
                rid = f"A-{self._next:04d}"
                self._next += 1
                self._recs[key] = StoredOccurrence(rid, key, checked=o.checked, done_by_command=False,
                                                   reappeared=False, **fields)
                new += 1
                if not o.checked:
                    new_open.append(rid)
                continue
            rec = replace(old, checked=old.checked or o.checked, **fields)
            if not o.checked and (old.checked or old.done_by_command):
                reappeared += 1
                rec = replace(rec, reappeared=True)
            if replace(rec, reappeared=old.reappeared) == old:
                unchanged += 1
            else:
                updated += 1
            self._recs[key] = rec
        self.rebuild_groups()
        by_id = {r.id: r for r in self._recs.values()}
        marked = False
        for rid in new_open:
            item = self._lookup[rid]
            # dedupe decides (strictly later open occurrence; an equal-date tie is just done)
            if item.id in self._dedupe_reappeared and any(
                    x.checked or x.done_by_command for x in item.occurrences if x.id != rid):
                reappeared += 1
                self._recs[by_id[rid].key] = replace(by_id[rid], reappeared=True)
                marked = True
        if marked:
            self.rebuild_groups()
        return UpsertCounts(new, unchanged, updated, reappeared)

    def mark_done(self, item_id: object) -> DoneResult:
        item = self._resolve(item_id)
        if item is None:
            return DoneResult("not_found")
        if item.status == "done":
            return DoneResult("already_done", item.id, item.done_via, "done", "done")
        for o in item.occurrences:
            self._recs[o.key] = replace(self._recs[o.key], done_by_command=True)
        self.rebuild_groups()
        return DoneResult("done", item.id, "command", "open", "done")

    def set_owner(self, item_id: object, full_name: str | None) -> SetOwnerResult:
        """Record an assign override. Raises ``owners.InvalidName`` for a bad name."""
        item = self._resolve(item_id)
        if item is None:
            return SetOwnerResult("not_found")
        res = owners.assign(item.owner, full_name, self._names)
        before = [i.id for i in self._items]
        for o in item.occurrences:
            self._overrides[o.key] = res.owner.full_name  # type: ignore[assignment]
        self.rebuild_groups()
        absorbed = tuple(i for i in before if i in self._alias)
        return SetOwnerResult("ok", self._resolve(item.id), item.owner, res.warning, absorbed)

    def register_names(self, names: Iterable[str]) -> None:
        self._names = owners.register_names(self._names, names)

    def known_names(self) -> list[str]:
        return list(self._names)


@contextmanager
def transaction(path: str | Path) -> Iterator[Store]:
    """Run-level atomicity: load, let the caller mutate in memory, save once on
    success. If the body raises, nothing is written."""
    st = Store.load(path)
    yield st
    st.save()
