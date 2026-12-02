"""store tests; names carry the case IDs from store/test-cases.md."""

import errno
import json
import random
import re
from datetime import date
from pathlib import Path

import pytest

from actiontrack import store as store_mod
from actiontrack.owners import InvalidName, Owner
from actiontrack.store import (
    CorruptStoreError,
    OccurrenceIn,
    SchemaVersionError,
    Store,
    StoreIOError,
    default_path,
    identity_key,
    parse_id,
    transaction,
)

PRIYA = Owner("Priya", "resolved", "Priya Sharma", "Priya", (), "attendee")
PRIYA_SHAH = Owner("Priya", "resolved", "Priya Shah", "Priya", (), "attendee")
BOB = Owner("Bob", "resolved", "Bob Lee", "Bob", (), "attendee")
UNRES = Owner("Priya", "unresolved", None, "Priya", ("Priya Sharma", "Priya Shah"), None)


def occ(task="Send the report", source="n1.md", line=3, raw="Priya", owner=PRIYA, **kw):
    return OccurrenceIn(source_file=source, line=line, raw_owner_text=raw, task_text=task, owner=owner, **kw)


@pytest.fixture
def path(tmp_path):
    return tmp_path / "data.json"


def three():
    return [occ("Draft budget", line=1), occ("Book venue", line=2), occ("Call vendor", line=3)]


def disk(path):
    return path.read_bytes() if path.exists() else None


def saved(path, *batches):
    st = Store.load(path)
    for b in batches:
        st.upsert_occurrences(b)
    st.save()
    return st


# ---- 1. upsert ---------------------------------------------------------------
def test_ST_U01_insert_new_sequential_ids(path):
    st = Store.load(path)
    c = st.upsert_occurrences(three())
    assert (c.new, c.unchanged, c.updated, c.reappeared_open_after_done) == (3, 0, 0, 0)
    assert [i.id for i in st.all()] == ["A-0001", "A-0002", "A-0003"]


def test_ST_U02_reupsert_same_list_is_unchanged_and_bytes_identical(path):
    saved(path, three())
    before = disk(path)
    st = Store.load(path)
    c = st.upsert_occurrences(three())
    assert (c.new, c.unchanged, c.updated) == (0, 3, 0)
    assert st.save() is False
    assert disk(path) == before


def test_ST_U03_changed_fields_update_in_place(path):
    st = saved(path, [occ()])
    c = st.upsert_occurrences([occ(line=9, meeting_date=date(2026, 9, 1), due_date=date(2026, 9, 5), due_raw="Fri")])
    assert (c.new, c.updated, c.unchanged) == (0, 1, 0)
    (item,) = st.all()
    assert item.id == "A-0001" and item.due_date == date(2026, 9, 5)
    assert item.occurrences[0].line == 9


def test_ST_U04_reworded_task_is_new_identity_old_retained(path):
    st = saved(path, [occ("Send the report")])
    c = st.upsert_occurrences([occ("Send the final report")])
    assert c.new == 1
    assert len(st.all()) == 2 and st.get("A-0001") is not None


def test_ST_U05_different_raw_owner_is_different_identity(path):
    st = Store.load(path)
    st.upsert_occurrences([occ(raw="Priya")])
    c = st.upsert_occurrences([occ(raw="Priya S")])
    assert c.new == 1
    assert identity_key("n1.md", "Priya", "x") != identity_key("n1.md", "Priya S", "x")


def test_ST_U06_same_text_other_file_merges_when_same_owner(path):
    st = Store.load(path)
    st.upsert_occurrences([occ(source="n1.md")])
    c = st.upsert_occurrences([occ(source="n2.md")])
    assert c.new == 1
    (item,) = st.all()
    assert len(item.occurrences) == 2 and item.aliases == ("A-0002",)


def test_ST_U07_identity_independent_of_resolved_owner(path):
    st = Store.load(path)
    st.upsert_occurrences([occ(owner=UNRES)])
    st.set_owner("A-0001", "Priya Sharma")
    c = st.upsert_occurrences([occ(owner=UNRES)])
    assert (c.new, c.unchanged) == (0, 1)
    (item,) = st.all()
    assert item.owner.full_name == "Priya Sharma" and item.owner.source == "assign"


def test_ST_U08_identity_normalises_case_space_punctuation(path):
    st = Store.load(path)
    st.upsert_occurrences([occ("Send report.")])
    c = st.upsert_occurrences([occ("  SEND   report  ")])
    assert c.new == 0 and len(st.all()) == 1


def test_ST_U09_identity_key_does_not_collide():
    assert identity_key("a", "b c", "t") != identity_key("a b", "c", "t")
    st = Store(Path("unused.json"))
    c = st.upsert_occurrences([occ(source="a", raw="b c"), occ(source="a b", raw="c")])
    assert c.new == 2


def test_ST_U10_duplicates_within_batch_collapse(path):
    st = Store.load(path)
    c = st.upsert_occurrences([occ(), occ()])
    assert c.new == 1 and len(st.all()[0].occurrences) == 1


def test_ST_U11_empty_batch_no_write(path):
    st = Store.load(path)
    c = st.upsert_occurrences([])
    assert (c.new, c.unchanged, c.updated) == (0, 0, 0)
    assert st.save() is False and not path.exists()


def test_ST_U12_open_occurrence_for_done_item_is_counted_and_stays_done(path):
    st = Store.load(path)
    st.upsert_occurrences([occ()])
    st.mark_done("A-0001")
    c = st.upsert_occurrences([occ()])
    assert c.reappeared_open_after_done == 1
    (item,) = st.all()
    assert item.status == "done" and "reappeared_open_after_done" in item.flags


def test_ST_U13_checked_new_item_is_done_via_checked(path):
    st = Store.load(path)
    st.upsert_occurrences([occ(checked=True)])
    (item,) = st.all()
    assert (item.status, item.done_via) == ("done", "checked")


def test_ST_U14_checked_on_command_done_keeps_command(path):
    st = Store.load(path)
    st.upsert_occurrences([occ()])
    st.mark_done("A-0001")
    st.upsert_occurrences([occ(checked=True)])
    (item,) = st.all()
    assert (item.status, item.done_via) == ("done", "command")


def test_ST_U15_null_meeting_date_stored(path):
    st = saved(path, [occ(meeting_date=None, meeting_date_confidence="none")])
    o = Store.load(path).all()[0].occurrences[0]
    assert o.meeting_date is None and o.meeting_date_confidence == "none"


def test_ST_U16_long_unicode_emoji_round_trips(path):
    text = "Café ☕ 😀 " + "x" * 5000
    saved(path, [occ(text, raw="Zoë")])
    (item,) = Store.load(path).all()
    assert item.task == text and item.occurrences[0].raw_owner_text == "Zoë"


# ---- 2. reads ----------------------------------------------------------------
def test_ST_G01_get_existing(path):
    st = saved(path, three())
    assert st.get("A-0002").task == "Book venue"


def test_ST_G02_get_unknown_is_none(path):
    assert saved(path, three()).get("A-0099") is None


def test_ST_G03_id_case_insensitive(path):
    assert saved(path, three()).get("a-0002").id == "A-0002"


@pytest.mark.parametrize("bad", ["7", "A-", "A-0007x", "", " ", "B-0001", "A-0001 A-0002", None])
def test_ST_G04_malformed_ids_not_found(path, bad):
    st = saved(path, three())
    assert st.get(bad) is None and parse_id(bad) is None


def test_ST_G05_all_ordered_by_id(path):
    st = Store.load(path)
    st._next = 9998
    st.upsert_occurrences(three())
    assert [i.id for i in st.all()] == ["A-9998", "A-9999", "A-10000"]


def test_ST_G06_find_by_status_and_owner(path):
    st = Store.load(path)
    st.upsert_occurrences([occ("Draft budget", line=1), occ("Book venue", line=2, raw="Bob", owner=BOB)])
    st.mark_done("A-0001")
    assert [i.id for i in st.find(status="done")] == ["A-0001"]
    assert [i.id for i in st.find(owner="Bob")] == ["A-0002"]
    assert [i.id for i in st.find(status="open", owner="Priya")] == []


def test_ST_G07_alias_resolves_to_survivor(path):
    st = Store.load(path)
    st.upsert_occurrences([occ(source="n1.md"), occ(source="n2.md")])
    assert st.get("A-0002").id == "A-0001"


# ---- 3. mark_done ------------------------------------------------------------
def test_ST_D01_open_to_done(path):
    st = saved(path, [occ()])
    r = st.mark_done("A-0001")
    assert (r.kind, r.old_status, r.new_status, r.via) == ("done", "open", "done", "command")
    assert st.get("A-0001").done_via == "command"


def test_ST_D02_already_done_no_change(path):
    st = saved(path, [occ()])
    st.mark_done("A-0001")
    st.save()
    before = disk(path)
    r = st.mark_done("A-0001")
    assert r.kind == "already_done" and r.via == "command"
    assert st.save() is False and disk(path) == before


def test_ST_D03_already_done_via_checked(path):
    st = saved(path, [occ(checked=True)])
    r = st.mark_done("A-0001")
    assert r.kind == "already_done" and r.via == "checked"


def test_ST_D04_unknown_id_not_found_bytes_identical(path):
    st = saved(path, [occ()])
    before = disk(path)
    assert st.mark_done("A-0099").kind == "not_found"
    assert st.mark_done("zzz").kind == "not_found"
    assert st.save() is False and disk(path) == before


def test_ST_D05_done_then_reingest_open_stays_done_with_flag(path):
    st = saved(path, [occ()])
    st.mark_done("A-0001")
    st.save()
    st2 = Store.load(path)
    c = st2.upsert_occurrences([occ()])
    st2.save()
    item = Store.load(path).all()[0]
    assert c.reappeared_open_after_done == 1
    assert item.status == "done" and "reappeared_open_after_done" in item.flags


def test_ST_D06_done_on_merged_item_marks_whole_item(path):
    st = Store.load(path)
    st.upsert_occurrences([occ(source="n1.md"), occ(source="n2.md")])
    st.mark_done("A-0001")
    (item,) = st.all()
    assert item.status == "done" and all(o.done_by_command for o in item.occurrences)


def test_ST_D07_done_on_alias_resolves_to_survivor(path):
    st = Store.load(path)
    st.upsert_occurrences([occ(source="n1.md"), occ(source="n2.md")])
    r = st.mark_done("A-0002")
    assert r.kind == "done" and r.item_id == "A-0001"


def test_ST_D08_no_operation_sequence_reopens(path):
    rng = random.Random(7)
    st = Store.load(path)
    tasks = ["Draft budget", "Book venue", "Call vendor", "Write spec"]
    owners_ = [(PRIYA, "Priya"), (UNRES, "Priya"), (BOB, "Bob")]
    ever_done: set[str] = set()
    for step in range(200):
        op = rng.choice(["up", "up", "done", "assign", "names"])
        if op == "up":
            batch = []
            for _ in range(rng.randint(1, 3)):
                o, raw = rng.choice(owners_)
                batch.append(occ(rng.choice(tasks), source=f"n{rng.randint(1, 3)}.md", line=rng.randint(1, 4),
                                 raw=raw, owner=o, checked=rng.random() < 0.2,
                                 meeting_date=rng.choice([None, date(2026, 9, rng.randint(1, 20))])))
            st.upsert_occurrences(batch)
        elif op == "done":
            st.mark_done(f"A-{rng.randint(1, 12):04d}")
        elif op == "assign":
            st.set_owner(f"A-{rng.randint(1, 12):04d}", rng.choice(["Priya Sharma", "Bob Lee"]))
        else:
            st.register_names(["Priya Sharma", "Bob Lee"])
        evidence = {o.id: (o.checked or o.done_by_command) for i in st.all() for o in i.occurrences}
        for oid in ever_done:
            assert evidence[oid], f"occurrence {oid} lost its done evidence at step {step}"
        ever_done |= {oid for oid, e in evidence.items() if e}
        for i in st.all():
            if any(evidence[o.id] for o in i.occurrences):
                assert i.status == "done"


def test_ST_D09_later_open_occurrence_keeps_done(path):
    st = Store.load(path)
    st.upsert_occurrences([occ(source="n1.md", meeting_date=date(2026, 9, 1))])
    st.mark_done("A-0001")
    c = st.upsert_occurrences([occ(source="n2.md", meeting_date=date(2026, 9, 8))])
    (item,) = st.all()
    assert item.status == "done" and c.reappeared_open_after_done == 1


# ---- 4. set_owner ------------------------------------------------------------
def test_ST_O01_assign_persists_override(path):
    st = saved(path, [occ(owner=UNRES)])
    r = st.set_owner("A-0001", "Priya Sharma")
    st.save()
    item = Store.load(path).get("A-0001")
    assert r.kind == "ok" and item.owner.state == "resolved" and item.owner.source == "assign"
    assert item.owner_override == "Priya Sharma"


def test_ST_O02_reingest_after_assign_no_new_item(path):
    st = saved(path, [occ(owner=UNRES)])
    st.set_owner("A-0001", "Priya Sharma")
    st.save()
    st2 = Store.load(path)
    c = st2.upsert_occurrences([occ(owner=UNRES)])
    assert c.new == 0 and len(st2.all()) == 1 and st2.all()[0].owner.full_name == "Priya Sharma"


def test_ST_O03_unknown_id_not_found_bytes_identical(path):
    st = saved(path, [occ()])
    before = disk(path)
    assert st.set_owner("A-0042", "Priya Sharma").kind == "not_found"
    assert st.save() is False and disk(path) == before


def test_ST_O03b_invalid_name_raises(path):
    st = saved(path, [occ()])
    with pytest.raises(InvalidName):
        st.set_owner("A-0001", "Priya")


def test_ST_O04_override_wins_over_ingest_resolution(path):
    st = Store.load(path)
    st.upsert_occurrences([occ(owner=UNRES)])
    st.set_owner("A-0001", "Priya Shah")
    st.upsert_occurrences([occ(owner=PRIYA)])  # re-ingest now resolves to someone else
    assert st.get("A-0001").owner.full_name == "Priya Shah"


def _two_unresolved(path):
    st = Store.load(path)
    st.upsert_occurrences([occ(source="n1.md", owner=UNRES), occ(source="n2.md", owner=UNRES)])
    return st


def test_ST_O05_assign_makes_items_mergeable_lower_id_survives(path):
    st = _two_unresolved(path)
    assert [i.id for i in st.all()] == ["A-0001", "A-0002"]
    st.set_owner("A-0001", "Priya Sharma")
    r = st.set_owner("A-0002", "Priya Sharma")
    assert r.absorbed == ("A-0002",) and r.item.id == "A-0001"
    assert [i.id for i in st.all()] == ["A-0001"] and st.get("A-0002").id == "A-0001"
    st.upsert_occurrences([occ("Brand new task", source="n3.md")])
    assert st.get("A-0003").task == "Brand new task"  # ids never reused


def test_ST_O06_merge_with_done_side_is_done(path):
    st = _two_unresolved(path)
    st.mark_done("A-0002")
    st.set_owner("A-0001", "Priya Sharma")
    st.set_owner("A-0002", "Priya Sharma")
    (item,) = st.all()
    assert item.status == "done"


# ---- 5. groups ---------------------------------------------------------------
def test_ST_M01_same_owner_same_task_one_item(path):
    st = Store.load(path)
    st.upsert_occurrences([occ(source=f"n{i}.md") for i in range(1, 4)])
    (item,) = st.all()
    assert len(item.occurrences) == 3


def test_ST_M02_two_priyas_same_text_stay_separate(path):
    st = Store.load(path)
    st.upsert_occurrences([occ(raw="Priya S", owner=PRIYA), occ(raw="Priya Sh", owner=PRIYA_SHAH)])
    assert len(st.all()) == 2


def test_ST_M03_rebuild_groups_idempotent(path):
    st = _two_unresolved(path)
    st.set_owner("A-0001", "Priya Sharma")
    first = st.dumps()
    st.rebuild_groups()
    st.rebuild_groups()
    assert st.dumps() == first


def test_ST_M04_ids_retained_when_group_grows(path):
    st = Store.load(path)
    st.upsert_occurrences([occ(source="n1.md")])
    st.upsert_occurrences([occ(source="n2.md"), occ(source="n3.md")])
    (item,) = st.all()
    assert item.id == "A-0001" and item.aliases == ("A-0002", "A-0003")


def test_ST_M05_vanish_and_return_keeps_id_no_recycle(path):
    st = Store.load(path)
    st.upsert_occurrences([occ("Draft budget"), occ("Book venue", line=4)])
    st.upsert_occurrences([occ("Book venue", line=4)])  # first vanished from the notes
    assert st.get("A-0001") is not None
    c = st.upsert_occurrences([occ("Draft budget"), occ("Brand new")])
    assert c.new == 1 and st.get("A-0003").task == "Brand new"
    assert [i.task for i in st.all() if i.id == "A-0001"] == ["Draft budget"]


# ---- 6. status precedence ----------------------------------------------------
def test_ST_P01_command_beats_everything(path):
    st = Store.load(path)
    st.upsert_occurrences([occ(source="n1.md", meeting_date=date(2026, 9, 1))])
    st.mark_done("A-0001")
    st.upsert_occurrences([occ(source="n2.md", meeting_date=date(2026, 9, 30))])
    assert st.all()[0].status == "done"


def test_ST_P02_later_open_after_checked_stays_done_and_flags(path):
    st = Store.load(path)
    st.upsert_occurrences([occ(source="n1.md", meeting_date=date(2026, 9, 1), checked=True)])
    st.upsert_occurrences([occ(source="n2.md", meeting_date=date(2026, 9, 8))])
    (item,) = st.all()
    assert item.status == "done" and "reappeared_open_after_done" in item.flags


def test_ST_P03_unknown_meeting_date_ranks_earliest(path):
    st = Store.load(path)
    st.upsert_occurrences([occ(source="n1.md", meeting_date=None, checked=True),
                           occ(source="n2.md", meeting_date=date(2026, 9, 8))])
    (item,) = st.all()
    assert item.status == "done" and "reappeared_open_after_done" in item.flags


def test_ST_P04_tie_is_done(path):
    st = Store.load(path)
    d = date(2026, 9, 8)
    st.upsert_occurrences([occ(source="n1.md", meeting_date=d, checked=True), occ(source="n2.md", meeting_date=d)])
    (item,) = st.all()
    assert item.status == "done" and "reappeared_open_after_done" not in item.flags


def test_ST_P05_ingest_alone_cannot_reopen(path):
    st = Store.load(path)
    st.upsert_occurrences([occ(checked=True)])
    st.upsert_occurrences([occ(checked=False)])
    (item,) = st.all()
    assert item.status == "done" and item.occurrences[0].checked is True


# ---- 7. persistence ----------------------------------------------------------
def test_ST_F01_missing_file_is_empty_and_first_write_creates(path):
    st = Store.load(path)
    assert st.all() == [] and not path.exists()
    st.upsert_occurrences([occ()])
    assert st.save() is True and path.exists()


def test_ST_F02_corrupt_json_error_names_path_file_untouched(path):
    path.write_bytes(b'{"schema_version": 1, "occurr')
    with pytest.raises(CorruptStoreError) as e:
        Store.load(path)
    assert str(path) in str(e.value)
    assert disk(path) == b'{"schema_version": 1, "occurr'


def test_ST_F03_zero_byte_file_is_corrupt_not_overwritten(path):
    path.write_bytes(b"")
    with pytest.raises(CorruptStoreError):
        Store.load(path)
    assert disk(path) == b""


def test_ST_F04_newer_schema_refused(path):
    path.write_text(json.dumps({"schema_version": 99}), encoding="utf-8")
    before = disk(path)
    with pytest.raises(SchemaVersionError) as e:
        Store.load(path)
    assert "newer" in str(e.value) and str(path) in str(e.value)
    assert disk(path) == before


@pytest.mark.parametrize("doc", [{}, {"schema_version": 0}, {"schema_version": "1"}, {"occurrences": []}])
def test_ST_F05_missing_or_older_schema_refused(path, doc):
    path.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(SchemaVersionError):
        Store.load(path)


def test_ST_F06_failure_before_rename_leaves_original_and_no_temp(path, monkeypatch):
    saved(path, [occ()])
    before = disk(path)
    st = Store.load(path)
    st.upsert_occurrences([occ("Another")])

    def boom(*a, **k):
        raise OSError("simulated")

    monkeypatch.setattr(store_mod.os, "replace", boom)
    with pytest.raises(StoreIOError):
        st.save()
    assert disk(path) == before
    assert [p.name for p in path.parent.iterdir()] == [path.name]


def test_ST_F07_exception_inside_transaction_leaves_bytes_identical(path):
    saved(path, [occ()])
    before = disk(path)
    with pytest.raises(RuntimeError):
        with transaction(path) as st:
            st.upsert_occurrences([occ("Second")])
            raise RuntimeError("crash at file k")
    assert disk(path) == before


def test_ST_F07b_transaction_commits_once_on_success(path):
    with transaction(path) as st:
        st.upsert_occurrences(three())
    assert len(Store.load(path).all()) == 3


def test_ST_F08_serialisation_independent_of_batch_order(tmp_path):
    batch = [occ("Draft budget", source="b.md", line=2), occ("Book venue", source="a.md", line=7),
             occ("Call vendor", source="a.md", line=1), occ("Write spec", source="c.md", line=5)]
    outs = []
    for seed in range(4):
        shuffled = batch[:]
        random.Random(seed).shuffle(shuffled)
        p = tmp_path / f"d{seed}.json"
        saved(p, shuffled)
        outs.append(disk(p))
    assert len(set(outs)) == 1


def test_ST_F09_reingest_unchanged_bytes_identical(path):
    saved(path, three())
    before = disk(path)
    st = Store.load(path)
    st.upsert_occurrences(three())
    st.save()
    assert disk(path) == before


def test_ST_F10_nested_missing_directory_is_created(tmp_path):
    p = tmp_path / "a" / "b" / "data.json"
    saved(p, [occ()])
    assert p.exists()


def test_ST_F10b_parent_is_a_file_gives_clear_error(tmp_path):
    blocker = tmp_path / "blocker"
    blocker.write_text("x")
    st = Store.load(blocker / "data.json")
    st.upsert_occurrences([occ()])
    with pytest.raises(StoreIOError) as e:
        st.save()
    assert "data.json" in str(e.value)


def test_ST_F11_data_path_is_directory(tmp_path):
    with pytest.raises(StoreIOError) as e:
        Store.load(tmp_path)
    assert str(tmp_path) in str(e.value)


def test_ST_F12_default_location_per_working_directory(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    assert default_path(a) == a / "actiontrack-data.json"
    assert default_path(a) != default_path(b)


def test_ST_F13_human_inspectable_stable_format(path):
    saved(path, three())
    raw = disk(path)
    assert not raw.startswith(b"\xef\xbb\xbf") and b"\r" not in raw and raw.endswith(b"\n")
    doc = json.loads(raw.decode("utf-8"))
    assert doc["schema_version"] == 1 and [o["id"] for o in doc["occurrences"]] == ["A-0001", "A-0002", "A-0003"]
    assert raw == (json.dumps(doc, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")


def test_ST_F14_unicode_round_trip_and_bom_crlf_tolerated(path):
    st = saved(path, [occ("Réunion ☕", raw="Zoë", owner=Owner("Zoë", "resolved", "Zoë Müller", "Zoë", (), "global"))])
    st.register_names(["Zoë Müller"])
    st.save()
    expected = Store.load(path).all()[0].task
    raw = disk(path).decode("utf-8").replace("\n", "\r\n").encode("utf-8")
    path.write_bytes(b"\xef\xbb\xbf" + raw)
    loaded = Store.load(path)
    assert loaded.all()[0].task == expected == "Réunion ☕"
    assert loaded.known_names() == ["Zoë Müller"]


def test_ST_F15_two_writers_last_writer_wins_without_corruption(path):
    saved(path, [occ()])
    a, b = Store.load(path), Store.load(path)
    a.upsert_occurrences([occ("From A")])
    b.upsert_occurrences([occ("From B")])
    a.save()
    b.save()
    tasks = {i.task for i in Store.load(path).all()}
    assert tasks == {"Send the report", "From B"}


def test_ST_F16_stale_temp_file_is_ignored(path):
    saved(path, [occ()])
    stale = path.parent / ".data.json.deadbeef.tmp"
    stale.write_text("garbage")
    st = Store.load(path)
    st.upsert_occurrences([occ("More")])
    st.save()
    assert len(Store.load(path).all()) == 2


def test_ST_F17_disk_full_keeps_original(path, monkeypatch):
    saved(path, [occ()])
    before = disk(path)
    st = Store.load(path)
    st.upsert_occurrences([occ("More")])

    def full(fd):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(store_mod.os, "fsync", full)
    with pytest.raises(StoreIOError):
        st.save()
    assert disk(path) == before
    assert [p.name for p in path.parent.iterdir()] == [path.name]


# ---- 8. ids ------------------------------------------------------------------
def test_ST_I01_ids_follow_filename_then_line_order(path):
    st = Store.load(path)
    st.upsert_occurrences([occ("Third", source="b.md", line=1), occ("Second", source="a.md", line=9),
                           occ("First", source="a.md", line=2)])
    assert [(i.id, i.task) for i in st.all()] == [("A-0001", "First"), ("A-0002", "Second"), ("A-0003", "Third")]


def test_ST_I02_ids_not_recycled(path):
    st = Store.load(path)
    st.upsert_occurrences([occ("One"), occ("Two", line=4)])
    st.upsert_occurrences([occ("Two", line=4)])
    st.upsert_occurrences([occ("Three", line=5)])
    assert st.get("A-0003").task == "Three"


def test_ST_I03_counter_beyond_9999(path):
    st = Store.load(path)
    st._next = 10000
    st.upsert_occurrences([occ("Big")])
    assert st.all()[0].id == "A-10000" and st.get("a-10000") is not None


def test_ST_I04_same_input_two_environments_same_ids(tmp_path):
    batch = three()
    p1, p2 = tmp_path / "e1" / "d.json", tmp_path / "e2" / "d.json"
    saved(p1, batch)
    saved(p2, list(reversed(batch)))
    assert disk(p1) == disk(p2)


def test_ST_I05_counter_persisted(path):
    saved(path, [occ("One")])
    st = Store.load(path)
    st.upsert_occurrences([occ("Two", line=9)])
    assert st.get("A-0002").task == "Two"


# ---- 9. registry, privacy ----------------------------------------------------
def test_ST_K01_register_names_dedupes_and_persists(path):
    st = Store.load(path)
    st.register_names(["Priya Sharma", "priya sharma", "Bob Lee"])
    st.register_names(["Bob Lee"])
    st.save()
    assert Store.load(path).known_names() == ["Bob Lee", "Priya Sharma"]


def test_ST_K02_no_network_access_in_module():
    src = Path(store_mod.__file__).read_text(encoding="utf-8")
    assert not re.search(r"^\s*(import|from)\s+(socket|urllib|http|requests|smtplib|ssl|ftplib)\b", src, re.M)


def test_ST_K03_two_priyas_stay_separate_after_reload(path):
    saved(path, [occ(raw="Priya S", owner=PRIYA), occ(raw="Priya Sh", owner=PRIYA_SHAH)])
    assert len(Store.load(path).all()) == 2
