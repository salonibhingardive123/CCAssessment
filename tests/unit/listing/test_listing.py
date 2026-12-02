"""list module tests (list/test-cases.md). Real Store in a temp dir, fixed today 2026-10-05."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import pytest

from actiontrack import clock, ingest, listing, store
from actiontrack.owners import Owner
from actiontrack.store import OccurrenceIn

TODAY = clock.Today(date(2026, 10, 5), True)
D = date.fromisoformat


def resolved(name):
    return Owner(name.split()[0], "resolved", name, name.split()[0], (), "attendee")


def unresolved(raw, *cands):
    return Owner(raw, "unresolved", None, raw, tuple(cands), None)


def unassigned(raw):
    return Owner(raw, "unassigned")


def occ(task, owner, due=None, raw=None, conf="exact", checked=False, src="a.md", line=1, flags=()):
    return OccurrenceIn(source_file=src, task_text=task, line=line, raw_owner_text=owner.raw_text, owner=owner,
                        meeting_date=D("2026-09-01"), meeting_date_confidence="exact", due_raw=raw or due,
                        due_date=D(due) if due else None, due_confidence=conf if due else "none",
                        flags=tuple(flags), checked=checked)


def make(tmp_path, *occs) -> list:
    st = store.Store.load(tmp_path / "d.json")
    st.upsert_occurrences(occs)
    return st.all()


def render(items, **kw):
    return listing.render_list(items, TODAY, **kw)


def ids(items):
    return [i.id for i in items]


@pytest.fixture
def items(tmp_path):
    return make(
        tmp_path,
        occ("Past due task one", resolved("Sam Lee"), "2026-10-04", line=1),         # A-1 overdue
        occ("Due today task", resolved("Sam Lee"), "2026-10-05", line=2),            # A-2
        occ("Future task here", resolved("Anita Rao"), "2026-10-06", line=3),        # A-3
        occ("Done old task", resolved("Sam Lee"), "2026-09-01", checked=True, line=4),  # A-4
        occ("Undated task", resolved("Anita Rao"), line=5),                          # A-5
        occ("Soon task", resolved("Anita Rao"), None, raw="soon", line=6),           # A-6 unparseable
        occ("Review the prototype", unassigned("Everyone"), line=7),                 # A-7
    )


# ---- overdue / filters ---------------------------------------------------------
def test_LS_O01_to_O06_overdue(items):
    by = {i.task: i for i in items}
    t = TODAY.date
    assert listing.is_overdue(by["Past due task one"], t)
    assert not listing.is_overdue(by["Due today task"], t)
    assert not listing.is_overdue(by["Future task here"], t)
    assert not listing.is_overdue(by["Done old task"], t)
    assert not listing.is_overdue(by["Undated task"], t)
    assert not listing.is_overdue(by["Soon task"], t)


def test_LS_O08_boundaries(tmp_path):
    it = make(tmp_path, occ("Year edge task", resolved("Sam Lee"), "2025-12-31"))[0]
    assert listing.is_overdue(it, D("2026-01-01")) and not listing.is_overdue(it, D("2025-12-31"))


def test_LS_F01_to_F03_status(items):
    t = TODAY.date
    assert {i.task for i in listing.select(items, t, status="open")} == {
        "Past due task one", "Due today task", "Future task here", "Undated task", "Soon task", "Review the prototype"}
    assert [i.task for i in listing.select(items, t, status="done")] == ["Done old task"]
    assert [i.task for i in listing.select(items, t, status="overdue")] == ["Past due task one"]
    assert listing.select(items, t, status="OVERDUE") == listing.select(items, t, status="overdue")


def test_LS_F06_F07_F09_due_before_strict_excludes_undated(items):
    got = listing.select(items, TODAY.date, due_before=D("2026-10-05"))
    assert {i.task for i in got} == {"Past due task one", "Done old task"}  # strict; undated out; done kept
    assert listing.select(items, TODAY.date, due_before=D("2026-10-04")) == [
        i for i in got if i.task == "Done old task"]


def test_LS_F10_F12_and_combination(items):
    t = TODAY.date
    got = listing.select(items, t, owner="Sam", status="open", due_before=D("2026-10-05"))
    assert [i.task for i in got] == ["Past due task one"]
    assert listing.select(items, t, status="overdue", due_before=D("2000-01-01")) == []


def test_LS_F13_no_filters_all(items):
    assert len(listing.select(items, TODAY.date)) == 7


# ---- sorting -----------------------------------------------------------------------
def test_LS_S01_order(tmp_path):
    its = make(tmp_path,
               occ("Open future b", resolved("Sam Lee"), "2026-10-09"),
               occ("Done one task", resolved("Sam Lee"), "2026-09-01", checked=True),
               occ("Undated open", resolved("Sam Lee")),
               occ("Overdue later", resolved("Sam Lee"), "2026-10-03"),
               occ("Overdue earlier", resolved("Sam Lee"), "2026-09-20"),
               occ("Open future a", resolved("Sam Lee"), "2026-10-07"))
    order = [i.task for i in listing.select(its, TODAY.date)]
    assert order == ["Overdue earlier", "Overdue later", "Open future a", "Open future b", "Undated open",
                     "Done one task"]


def test_LS_S02_numeric_id_tiebreak(tmp_path):
    many = [occ(f"Task number {n:02d} text", resolved("Sam Lee"), "2026-10-09", line=n) for n in range(1, 12)]
    got = ids(listing.select(make(tmp_path, *many), TODAY.date))
    assert got == sorted(got, key=lambda s: int(s[2:])) and got[-1] == "A-0011"


def test_LS_S05_identical_runs(items):
    assert render(items, status="open") == render(items, status="open")


# ---- owner modes -----------------------------------------------------------------------
@pytest.fixture
def priyas(tmp_path):
    return make(tmp_path,
                occ("Priya Nair task one", resolved("Priya Nair"), "2026-10-09"),
                occ("Priya Shah task one", resolved("Priya Shah"), "2026-10-09"),
                occ("Unresolved priya task", unresolved("Priya", "Priya Nair", "Priya Shah"), "2026-10-09"),
                occ("Rahul thing here", resolved("Rahul Rao")))


def test_LS_W01_W02_full_name(priyas):
    for q in ("Priya Nair", "priya nair", "PRIYA NAIR"):
        out = render(priyas, owner=q)
        assert "1 item for Priya Nair" in out and "Priya Shah" not in out and "Unresolved priya" not in out


def test_LS_W03_W10_first_name_grouped(priyas):
    out = render(priyas, owner="Priya")
    assert "'Priya' matched Priya Nair (1 item), Priya Shah (1 item) and 1 item with an unresolved owner" in out
    heads = [ln for ln in out.splitlines() if ln.startswith("== ")]
    assert heads == ["== Priya Nair ==", "== Priya Shah ==", "== Priya (unresolved) =="]
    assert "Rahul" not in out


def test_LS_W04_single_person_simple(tmp_path):
    its = make(tmp_path, occ("Only priya task", resolved("Priya Nair")))
    out = render(its, owner="Priya")
    assert "1 item for Priya Nair" in out and "==" not in out


def test_LS_W05_unassigned(items):
    out = render(items, owner="unassigned")
    assert "unassigned (Everyone)" in out and "Review the prototype" in out and "Sam Lee" not in out


def test_LS_W06_unresolved_candidates_and_hint(priyas):
    out = render(priyas, owner="unresolved")
    assert "candidates: Priya Nair, Priya Shah" in out and "actiontrack assign <id>" in out


def test_LS_W07_W09_unknown_and_partial(priyas):
    assert "No items for Zed." in render(priyas, owner="Zed")
    assert "No items for Pri." in render(priyas, owner="Pri")


def test_LS_W11_special_chars(priyas):
    assert "No items for .*." in render(priyas, owner=".*")
    assert "No items for O'Brien." in render(priyas, owner="O'Brien")


# ---- output ---------------------------------------------------------------------------------
def test_LS_P01_to_P05(items):
    out = render(items)
    assert re.search(r"^ID +OWNER +TASK +DUE +STATUS +SOURCE$", out, re.M)
    row = {ln.split()[0]: ln for ln in out.splitlines() if ln.startswith("A-")}
    assert "OVERDUE" in row["A-0001"] and "Sam Lee" in row["A-0001"]
    assert "open" in row["A-0003"] and "done" in row["A-0004"]
    assert re.search(r"A-0005 +Anita Rao +Undated task +- +open", row["A-0005"])
    assert "- (soon)" in row["A-0006"]
    assert "unassigned (Everyone)" in row["A-0007"]


def test_LS_P03_phrase_and_low_confidence(tmp_path):
    its = make(tmp_path, occ("Vague due task", resolved("Sam Lee"), "2026-10-09", raw="end of next week", conf="low"))
    out = render(its)
    assert "~2026-10-09 (end of next week)" in out and "low-confidence date" in out


def test_LS_P05_merged_source_and_verbose(tmp_path):
    its = make(tmp_path, occ("Same task text", resolved("Sam Lee"), src="a.md", line=3),
               occ("Same task text", resolved("Sam Lee"), src="b.md", line=7))
    assert len(its) == 1
    assert "b.md +1 more" in render(its)
    assert "sources: a.md:3, b.md:7" in render(its, verbose=True)


def test_LS_P07_flags(tmp_path):
    its = make(tmp_path,
               occ("Send the quarterly deck out", resolved("Sam Lee"), src="a.md"),
               occ("Send the quarterly deck out today", resolved("Sam Lee"), src="b.md"),
               occ("Conflict date task", resolved("Anita Rao"), "2026-10-09", flags=("weekday_date_conflict",)),
               occ("Unresolved owner thing", unresolved("Zed")))
    out = render(its)
    assert "possible duplicate of A-" in out
    assert "weekday/date conflict" in out
    assert "unresolved owner (candidates: no known candidates)" in out


def test_LS_P08_summary_and_P09_header(items):
    out = render(items, status="overdue")
    assert out.splitlines()[0] == "Today: 2026-10-05 (override)"
    assert out.rstrip().endswith("Total 7, open 6, overdue 1, done 1; shown 1")
    plain = listing.render_list(items, clock.Today(D("2026-10-05"), False))
    assert "Today:" not in plain


def test_LS_P10_P11_truncation_keeps_id_status(tmp_path):
    long_owner = Owner("X", "resolved", "Averyveryverylongfirstname Lastname", "A", (), "attendee")
    its = make(tmp_path, occ("word " * 80, long_owner, "2026-10-01", raw="a very long original due phrase here",
                             src="x" * 60 + ".md"))
    out = render(its)
    assert all(len(ln) <= 100 for ln in out.splitlines())
    row = next(ln for ln in out.splitlines() if ln.startswith("A-0001"))
    assert "OVERDUE" in row and "..." in row


def test_LS_P12_P13_P14_odd_text(tmp_path):
    its = make(tmp_path, occ("Zoë 日本語 🎉 task\twith\nnewline\x1b[31m", resolved("Zoë Ñandú")))
    out = render(its)
    assert "\x1b" not in out and "\t" not in out
    assert sum(ln.startswith("A-0001") for ln in out.splitlines()) == 1


# ---- empty / edge ------------------------------------------------------------------------------
def test_LS_E01_E02_E05(items, tmp_path):
    assert "No items match." in render(items, status="done", owner="Anita")
    assert listing.render_list([], clock.Today(D("2026-10-05"), False)) == "No items. Run `actiontrack ingest <folder>` first.\n"
    done_only = make(tmp_path, occ("Only done task", resolved("Sam Lee"), "2026-09-01", checked=True))
    assert "No items match." in render(done_only, status="overdue")


def test_LS_E04_thousand_items(tmp_path):
    its = make(tmp_path, *[occ(f"Generated task number {n}", resolved("Sam Lee"), "2026-10-09", line=n)
                           for n in range(1000)])
    assert render(its).count("\nA-") == 1000


def test_LS_E06_O07_read_only_and_today_independent(tmp_path):
    path = tmp_path / "d.json"
    st = store.Store.load(path)
    st.upsert_occurrences([occ("Boundary task", resolved("Sam Lee"), "2026-10-06")])
    st.save()
    before = path.read_bytes()
    items = store.Store.load(path).all()
    assert "OVERDUE" not in listing.render_list(items, clock.Today(D("2026-10-05"), True))
    assert "OVERDUE" in listing.render_list(items, clock.Today(D("2026-10-07"), True))
    assert path.read_bytes() == before


def test_listing_module_is_pure():
    text = Path(listing.__file__).read_text(encoding="utf-8")
    for needle in ("date.today", "open(", "print(", ".save(", "os."):
        assert needle not in text, needle


# ---- done presentation ---------------------------------------------------------------------------
def test_LS_X01_to_X04():
    r = store.DoneResult("done", "A-0007", "command", "open", "done")
    assert listing.done_message(r, "Send  deck") == "Marked A-0007 done: Send deck (was open)"
    assert listing.done_message(store.DoneResult("already_done", "A-0007", "command"), "x") == \
        "A-0007 is already done (command)"
    assert listing.done_message(store.DoneResult("already_done", "A-0007", "checked"), "x") == \
        "A-0007 is already done (checked)"
    assert "A-9999" in listing.done_message(store.DoneResult("not_found"), given="A-9999")
    assert listing.done_message(r, "x" * 5000).startswith("Marked A-0007 done: xxx")


# ---- sample + acceptance ---------------------------------------------------------------------------
def test_sample_folder_acceptance(tmp_path):
    sample = Path(__file__).resolve().parents[3] / "notes_extracted" / "notes"
    if not sample.is_dir():
        pytest.skip("sample notes not present")
    data = tmp_path / "d.json"
    ingest.ingest_folder(sample, data, TODAY)
    its = store.Store.load(data).all()
    over = listing.select(its, TODAY.date, status="overdue")
    assert over and all(i.status == "open" and i.due_date and i.due_date < TODAY.date for i in over)
    out = render(its, owner="Priya")
    assert "Priya Nair" in out and "Priya Shah" in out and "(unresolved)" in out and "matched" in out
    assert "Everyone" in render(its, owner="unassigned")
    assert all(len(ln) <= 100 for ln in render(its).splitlines())
    assert render(its) == render(its)
