"""ingest integration tests (ingest/test-cases.md). Temp folder + temp store, fixed today."""

from __future__ import annotations

import time
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from actiontrack import clock, dates, ingest, parser, store

TODAY = clock.Today(date(2026, 10, 5), True)
SAMPLE = Path(__file__).resolve().parents[3] / "notes_extracted" / "notes"

HEAD = "# Meeting: Sync\nDate: 2026-09-01\nAttendees: Anita Rao, Sam Lee, Priya Nair, Priya Shah\n\n"


class Env:
    def __init__(self, root: Path):
        self.folder = root / "notes"
        self.folder.mkdir()
        self.data = root / "data.json"

    def note(self, name: str, body: str, header: str = HEAD) -> Path:
        p = self.folder / name
        p.write_text(header + body, encoding="utf-8")
        return p

    def run(self, folder: Path | None = None) -> ingest.IngestResult:
        return ingest.ingest_folder(folder or self.folder, self.data, TODAY)

    def items(self):
        return store.Store.load(self.data).all()

    def kinds(self, result, kind):
        return [e for e in result.events if e.kind == kind]


@pytest.fixture
def env(tmp_path):
    return Env(tmp_path)


# ---- discovery ----------------------------------------------------------------
def test_IN_D01_processed_in_sorted_order(env):
    env.note("b.md", "- [ ] Anita: second task here\n")
    env.note("a.md", "- [ ] Anita: first task here\n")
    r = env.run()
    assert [e.file for e in r.events if e.kind == "processed"] == ["a.md", "b.md"]
    assert [i.id for i in env.items() if "first" in i.task] == ["A-0001"]


def test_IN_D02_extension_case_insensitive(env):
    env.note("a.MD", "- [ ] Anita: do thing\n")
    assert env.run().files_processed == 1


def test_IN_D03_D05_non_md_and_dirs_ignored(env):
    (env.folder / "x.txt").write_text("- [ ] Anita: nope\n")
    (env.folder / "x.md.bak").write_text("- [ ] Anita: nope\n")
    (env.folder / "sub").mkdir()
    (env.folder / "sub" / "in.md").write_text(HEAD + "- [ ] Anita: nested\n")
    r = env.run()
    assert r.files_ignored == 2 and r.files_processed == 0
    ign = {e.file: e.detail for e in env.kinds(r, "file_ignored")}
    assert ign["x.txt"] == "not .md" and "sub" in ign
    assert env.items() == []


def test_IN_D07_empty_folder(env):
    r = env.run()
    assert (r.files_found, r.files_processed) == (0, 0)


def test_IN_D08_missing_folder(env):
    with pytest.raises(ingest.IngestRunError):
        env.run(env.folder / "nope")
    assert not env.data.exists()


def test_IN_D09_path_is_file(env):
    f = env.note("a.md", "")
    with pytest.raises(ingest.IngestRunError):
        env.run(f)


def test_IN_D11_spaces_unicode_trailing_slash(tmp_path):
    e = Env(tmp_path)
    odd = tmp_path / "my nötes dir"
    odd.mkdir()
    (odd / "a.md").write_text(HEAD + "- [ ] Anita: do thing\n", encoding="utf-8")
    assert ingest.ingest_folder(str(odd) + "/", e.data, TODAY).files_processed == 1


def test_IN_D12_ordinal_sort(env):
    for n in ("9.md", "10.md", "B.md", "a.md"):
        env.note(n, "- [ ] Anita: do thing\n")
    r = env.run()
    assert [e.file for e in r.events if e.kind == "processed"] == ["10.md", "9.md", "B.md", "a.md"]


# ---- read / empty / binary -----------------------------------------------------
def test_IN_F01_F02_empty_and_whitespace(env):
    (env.folder / "a.md").write_bytes(b"")
    (env.folder / "b.md").write_text("  \n\n \t\n")
    r = env.run()
    assert r.files_skipped == 2
    assert {e.detail for e in env.kinds(r, "file_skipped")} == {"empty file"}


def test_IN_F03_binary_nul(env):
    (env.folder / "scratch.md").write_bytes(b"\x00\x01\x02garbage\x00")
    r = env.run()
    (e,) = env.kinds(r, "file_skipped")
    assert e.detail == "not readable text (binary/garbage)"


def test_IN_F04_invalid_utf8(env):
    (env.folder / "a.md").write_bytes(b"- [ ] Anita: caf\xe9 \xff\xfe stuff\n")
    r = env.run()
    assert r.files_skipped == 1 and "not readable" in env.kinds(r, "file_skipped")[0].detail


def test_IN_F05_F07_bom_and_crlf(env):
    (env.folder / "a.md").write_bytes(("﻿" + HEAD + "- [ ] Anita: do thing\n").replace("\n", "\r\n").encode())
    r = env.run()
    assert r.files_processed == 1 and r.items_found == 1


def test_IN_F09_valid_note_without_items(env):
    env.note("a.md", "Just prose.\n")
    r = env.run()
    assert r.files_processed == 1 and r.items_found == 0


def test_IN_F10_skipped_files_contribute_no_names(env):
    (env.folder / "a.md").write_bytes(b"\x00Attendees: Zed Zorro\n")
    env.note("b.md", "- [ ] Zed: do thing\n", header="# Meeting: x\nDate: 2026-09-01\n")
    env.run()
    assert "Zed Zorro" not in store.Store.load(env.data).known_names()


# ---- pipeline -------------------------------------------------------------------
def test_IN_P01_header_date_exact(env):
    env.note("a.md", "- [ ] Anita: do thing by Fri\n")
    env.run()
    (it,) = env.items()
    occ = it.occurrences[0]
    assert occ.meeting_date == date(2026, 9, 1) and occ.meeting_date_confidence == "exact"
    assert it.due_date == date(2026, 9, 4)


def test_IN_P02_filename_date_low_confidence(env):
    env.note("2026-09-02-x.md", "- [ ] Anita: do thing\n", header="# Meeting: x\nAttendees: Anita Rao\n")
    r = env.run()
    (it,) = env.items()
    assert it.occurrences[0].meeting_date == date(2026, 9, 2)
    assert it.occurrences[0].meeting_date_confidence == "low"
    assert env.kinds(r, "low_confidence_date")


def test_IN_P03_header_filename_mismatch(env):
    env.note("2026-09-05-x.md", "- [ ] Anita: do thing\n")
    r = env.run()
    assert env.items()[0].occurrences[0].meeting_date == date(2026, 9, 1)
    assert env.kinds(r, "header_filename_mismatch")


def test_IN_P04_unknown_meeting_date_salvaged(env):
    env.note("untitled.md", "- [ ] Anita: do thing by Friday\n- [ ] Sam: other thing by 2026-10-02\n",
             header="# Meeting: x\nAttendees: Anita Rao, Sam Lee\n")
    r = env.run()
    assert env.kinds(r, "salvaged_unknown_meeting_date")
    by_task = {i.task: i for i in env.items()}
    assert len(by_task) == 2
    assert by_task["do thing"].due_date is None
    assert by_task["other thing"].due_date == date(2026, 10, 2)
    assert env.kinds(r, "unparseable_date")


def test_IN_P05_weekday_conflict_event(env):
    env.note("a.md", "- [ ] Anita: do thing by Wed 17 Sep 2026\n")  # 17 Sep 2026 is a Thursday
    assert env.kinds(env.run(), "weekday_date_conflict")


def test_IN_P06_low_confidence_due_event(env):
    env.note("a.md", "- [ ] Anita: do thing by end of next week\n")
    (e,) = env.kinds(env.run(), "low_confidence_date")
    assert "end of next week" in e.detail and e.item_id == "A-0001"


def test_IN_P07_ambiguous_owner_event(env):
    env.note("a.md", "- [ ] Priya: draft plan\n")
    (e,) = env.kinds(env.run(), "ambiguous_owner")
    assert "Priya Nair" in e.detail and "Priya Shah" in e.detail and e.item_id == "A-0001"
    assert env.items()[0].owner.state == "unresolved"


def test_IN_P08_unassigned_owner_event(env):
    env.note("a.md", "- [ ] Everyone: read doc\n")
    assert env.kinds(env.run(), "unassigned_owner")


def test_IN_P09_checked_is_done(env):
    env.note("a.md", "- [x] Anita: done already\n- [ ] Anita: still open\n")
    r = env.run()
    st = {i.task: i.status for i in env.items()}
    assert st == {"done already": "done", "still open": "open"}
    assert r.items_done_on_ingest == 1


def test_IN_P10_processed_and_item_found_events(env):
    env.note("a.md", "- [ ] Anita: one thing\n- [ ] Anita: two things\n")
    r = env.run()
    (p,) = env.kinds(r, "processed")
    assert p.detail == "2 items"
    assert [e.line for e in env.kinds(r, "item_found")] == [5, 6]


def test_IN_P11_lookalikes_reported_with_line(env):
    env.note("a.md", "> - [ ] Anita: quoted\n```\n- [ ] Anita: fenced\n```\n<!-- - [ ] Anita: hidden -->\n")
    r = env.run()
    assert [(e.line, e.detail) for e in env.kinds(r, "item_skipped")] == [(5, "quote"), (7, "fence"), (9, "comment")]
    assert r.lookalikes_skipped == 3 and env.items() == []


def test_IN_P12_events_sorted_by_file_then_line(env):
    env.note("b.md", "- [ ] Anita: x thing\n")
    env.note("a.md", "- [ ] Anita: y thing\n- [ ] Anita: z thing\n")
    r = env.run()
    keys = [(e.file, e.line or 0) for e in r.events]
    assert keys == sorted(keys)


def test_IN_P13_unknown_due_phrase_never_overdue(env):
    env.note("a.md", "- [ ] Anita: do thing by sometime soon\n")
    env.run()
    (it,) = env.items()
    assert it.due_date is None


# ---- two pass -------------------------------------------------------------------
def test_IN_T01_T03_global_names_from_later_file(env):
    env.note("2026-09-23-standup.md", "- [ ] Anita: ping vendor\n", header="# Meeting: s\n")
    env.note("2026-09-24-sync.md", "- [ ] Sam: other work\n", header="# Meeting: s\nDate: 2026-09-24\nAttendees: Anita Rao, Sam Lee\n")
    env.run()
    owners = {i.task: i.owner for i in env.items()}
    assert owners["ping vendor"].full_name == "Anita Rao" and owners["ping vendor"].source == "global"
    assert "Anita Rao" in store.Store.load(env.data).known_names()


def test_IN_T05_ambiguous_global_stays_unresolved(env):
    env.note("a.md", "- [ ] Priya: x thing\n", header="# Meeting: s\nDate: 2026-09-01\n")
    env.note("b.md", "- [ ] Sam: y thing\n")  # HEAD has both Priyas
    env.run()
    assert {i.task: i.owner.state for i in env.items()}["x thing"] == "unresolved"


def test_IN_T06_registry_from_previous_runs_used(env):
    env.note("a.md", "- [ ] Sam: y thing\n")
    env.run()
    (env.folder / "a.md").unlink()
    env.note("b.md", "- [ ] Anita: z thing\n", header="# Meeting: s\nDate: 2026-09-02\n")
    env.run()
    assert {i.task: i.owner.full_name for i in env.items()}["z thing"] == "Anita Rao"


# ---- re-run safety ----------------------------------------------------------------
def test_IN_R01_unchanged_rerun_no_changes(env):
    env.note("a.md", "- [ ] Anita: one thing\n- [x] Sam: two things\n")
    first = env.run()
    assert not first.no_changes
    before = env.data.read_bytes()
    r = env.run()
    assert r.no_changes and r.items_new == 0 and env.data.read_bytes() == before
    assert len(env.kinds(r, "unchanged_item")) == 2


def test_IN_R02_done_command_sticks_and_reappears(env):
    env.note("a.md", "- [ ] Anita: one thing\n")
    env.run()
    with store.transaction(env.data) as st:
        st.mark_done("A-0001")
    r = env.run()
    assert env.items()[0].status == "done"
    (e,) = env.kinds(r, "reappeared_open_after_done")
    assert e.item_id == "A-0001" and e.file == "a.md"


def test_IN_R03_assign_survives_reingest(env):
    env.note("a.md", "- [ ] Priya: draft plan\n")
    env.run()
    with store.transaction(env.data) as st:
        st.set_owner("A-0001", "Priya Nair")
    r = env.run()
    items = env.items()
    assert len(items) == 1 and items[0].owner.full_name == "Priya Nair" and r.items_new == 0


def test_IN_R04_reworded_task_is_new_item(env):
    env.note("a.md", "- [ ] Anita: write the report\n")
    env.run()
    env.note("a.md", "- [ ] Anita: write the final report\n")
    r = env.run()
    assert r.items_new == 1 and len(env.items()) == 2


def test_IN_R05_R06_added_and_removed_notes(env):
    env.note("a.md", "- [ ] Anita: one thing\n")
    env.run()
    env.note("b.md", "- [ ] Anita: two things\n")
    assert env.run().items_new == 1
    (env.folder / "a.md").unlink()
    env.run()
    assert len(env.items()) == 2


def test_IN_R07_R08_tick_and_untick(env):
    env.note("a.md", "- [ ] Anita: one thing\n")
    env.run()
    env.note("a.md", "- [x] Anita: one thing\n")
    env.run()
    assert env.items()[0].status == "done"
    env.note("a.md", "- [ ] Anita: one thing\n")
    r = env.run()
    assert env.items()[0].status == "done" and env.kinds(r, "reappeared_open_after_done")


def test_IN_R10_N04_same_names_other_folder_same_identity(env, tmp_path):
    env.note("a.md", "- [ ] Anita: one thing\n")
    env.run()
    other = tmp_path / "copy"
    other.mkdir()
    (other / "a.md").write_bytes((env.folder / "a.md").read_bytes())
    r = env.run(other)
    assert r.items_new == 0 and len(env.items()) == 1


# ---- dedupe -----------------------------------------------------------------------
def test_IN_U01_exact_duplicate_across_notes_merges(env):
    for n in ("a.md", "b.md", "c.md"):
        env.note(n, "- [ ] Sam: finalize cloud budget\n")
    env.run()
    (it,) = env.items()
    assert len(it.occurrences) == 3


def test_IN_U02_possible_duplicates_reported(env):
    env.note("a.md", "- [ ] Sam: finalize the cloud budget numbers\n")
    env.note("b.md", "- [ ] Sam: finalize cloud budget numbers today\n")
    r = env.run()
    (e,) = env.kinds(r, "possible_duplicate")
    assert "A-0001" in e.detail and "A-0002" in e.detail


# ---- failure handling -------------------------------------------------------------
def test_IN_X01_parser_exception_contained(env, monkeypatch):
    real = parser.parse_note

    def boom(text):
        if "EXPLODE" in text:
            raise RuntimeError("kaboom")
        return real(text)

    monkeypatch.setattr(parser, "parse_note", boom)
    env.note("a.md", "- [ ] Anita: EXPLODE\n")
    env.note("b.md", "- [ ] Anita: fine task\n")
    r = env.run()
    (e,) = env.kinds(r, "file_skipped")
    assert e.file == "a.md" and e.detail == "parse error: kaboom"
    assert [i.task for i in env.items()] == ["fine task"]


def test_IN_X02_dates_exception_contained(env, monkeypatch):
    real = dates.resolve_due

    def boom(raw, m):
        if raw == "Mon":
            raise ValueError("bad date")
        return real(raw, m)

    monkeypatch.setattr(dates, "resolve_due", boom)
    env.note("a.md", "- [ ] Anita: one thing by Mon\n- [ ] Anita: other thing\n")
    env.note("b.md", "- [ ] Anita: fine task\n")
    r = env.run()
    assert env.kinds(r, "file_skipped")[0].detail == "parse error: bad date"
    assert [i.task for i in env.items()] == ["fine task"]  # nothing from a.md at all


def test_IN_X03_store_commit_failure_leaves_store_identical(env, monkeypatch):
    env.note("a.md", "- [ ] Anita: one thing\n")
    env.run()
    before = env.data.read_bytes()
    env.note("b.md", "- [ ] Anita: two things\n")

    def fail(*a, **k):
        raise OSError("disk full")

    monkeypatch.setattr(store.os, "replace", fail)
    with pytest.raises(ingest.IngestRunError):
        env.run()
    assert env.data.read_bytes() == before
    assert [p.name for p in env.data.parent.iterdir() if p.name.endswith(".tmp")] == []


def test_IN_X05_every_file_fails(env):
    (env.folder / "a.md").write_bytes(b"")
    (env.folder / "b.md").write_bytes(b"\x00\x00")
    r = env.run()
    assert (r.files_skipped, r.files_processed) == (2, 0)


def test_IN_X06_corrupt_store_not_overwritten(env):
    env.note("a.md", "- [ ] Anita: one thing\n")
    env.data.write_text("{not json")
    with pytest.raises(ingest.IngestRunError):
        env.run()
    assert env.data.read_text() == "{not json"


# ---- determinism / acceptance -----------------------------------------------------
def test_IN_N02_deterministic(tmp_path):
    (tmp_path / "x").mkdir()
    (tmp_path / "y").mkdir()
    a, b = Env(tmp_path / "x"), Env(tmp_path / "y")
    for e in (a, b):
        e.note("a.md", "- [ ] Priya: x thing by end of week\n- [x] Sam: y thing\n")
        e.note("b.md", "> - [ ] Sam: quoted\n- [ ] Everyone: read\n")
    ra, rb = a.run(), b.run()
    assert a.data.read_bytes() == b.data.read_bytes()
    assert replace(ra, folder="") == replace(rb, folder="")


@pytest.mark.skipif(not SAMPLE.is_dir(), reason="sample notes not present")
def test_IN_N01_acceptance_sample_folder(tmp_path):
    data = tmp_path / "d.json"
    t0 = time.monotonic()
    r = ingest.ingest_folder(SAMPLE, data, TODAY)
    assert time.monotonic() - t0 < 5
    skipped = {e.file: e.detail for e in r.events if e.kind == "file_skipped"}
    assert skipped["2026-09-09-notes-final-v2.md"] == "empty file"
    assert "not readable" in skipped["scratch.md"]
    assert any(e.kind == "file_ignored" and e.file == "2026-09-19-offsite-draft.txt" for e in r.events)
    assert any(e.kind == "salvaged_unknown_meeting_date" and e.file == "untitled.md" for e in r.events)
    assert any(e.kind == "ambiguous_owner" for e in r.events)
    assert any(e.kind == "unassigned_owner" for e in r.events)
    first = data.read_bytes()
    r2 = ingest.ingest_folder(SAMPLE, data, TODAY)
    assert r2.no_changes and r2.items_new == 0 and data.read_bytes() == first
