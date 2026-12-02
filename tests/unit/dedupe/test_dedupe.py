"""P1 table tests for dedupe/ (dedupe/test-cases.md). Store/ingest/list-dependent
cases (DD-E11 end to end, E12, P15, P14 via CLI, I02) are covered with those modules."""
import random
import string
from datetime import date

import pytest

from actiontrack.dedupe import Occurrence, find_possible_duplicates, group, normalise
from actiontrack.owners import Owner, resolve

D = date
NAIR, SHAH, SAM = "Priya Nair", "Priya Shah", "Sam Lee"
BOTH = [NAIR, SHAH]


def owner(raw, attendees=(SAM, NAIR, SHAH, "Karan Joshi", "Zoë Müller")):
    return resolve(raw, list(attendees), [])


_n = [0]


def occ(task, who=SAM, meeting=D(2026, 9, 1), checked=False, command=False, oid=None, due=None,
        source=None, line=1, raw=None):
    _n[0] += 1
    oid = oid or f"A-{_n[0]:04d}"
    o = who if isinstance(who, Owner) else owner(raw or who.split()[0] if who else None)
    return Occurrence(oid, source or f"{meeting}.md", line, meeting, o, task, due, None, checked, command)


def kinds(result, kind):
    return [f for f in result.flags if f.kind == kind]


# ---- normalise --------------------------------------------------------------
@pytest.mark.parametrize("raw,expected", [
    ("Confirm Cloud Budget", "confirm cloud budget"),                       # N01
    ("  confirm   cloud\tbudget \n", "confirm cloud budget"),                # N02
    ("budget.", "budget"), ("budget!!", "budget"), ("budget -", "budget"),
    ("budget.;", "budget"), ("budget,", "budget"), ("budget:", "budget"),  # N03
    ("ship v2.0, today", "ship v2.0, today"),                               # N04
    ("send quote by Friday", "send quote by friday"),                       # N07
    ("", ""), ("   ", ""), ("...", ""), ("-", ""),                          # N09
    ("a b", "a b"),                                                    # N12
])
def test_DD_N_normalise(raw, expected):
    assert normalise(raw) == expected


def test_DD_N06_N07_no_stemming_or_stripping():
    assert normalise("sends the quote") != normalise("send quote")
    assert normalise("send quote by Friday") != normalise("send quote")


def test_DD_N10_idempotent_property():
    rng = random.Random(3)
    alphabet = string.printable + "ßİéΩ "
    for _ in range(500):
        s = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 30)))
        assert normalise(normalise(s)) == normalise(s)


# ---- exact duplicates -------------------------------------------------------
def test_DD_E01_E02_cloud_budget_three_meetings_one_item():
    r = group([
        occ("Sam to confirm cloud budget", meeting=D(2026, 9, 1)),
        occ("sam to confirm  cloud budget.", meeting=D(2026, 9, 15)),
        occ("Sam to confirm cloud budget!", meeting=D(2026, 9, 22)),
    ])
    assert len(r.groups) == 1 and len(r.groups[0].occurrences) == 3


def test_DD_E03_E04_same_person_via_different_raw_text_and_accents():
    r = group([occ("task x", SAM, raw="Sam"), occ("task x", SAM, raw="Sam Lee")])
    assert len(r.groups) == 1
    z1 = resolve("Zoë", ["Zoë Müller"], [])
    z2 = resolve("Zoe Muller", ["Zoe Muller"], [])
    assert len(group([occ("do it", z1), occ("do it", z2, meeting=D(2026, 9, 2))]).groups) == 1


def test_DD_E05_E06_same_task_different_people_never_merged():
    a = resolve("Priya N.", BOTH, [])
    b = resolve("Priya S.", BOTH, [])
    assert len(group([occ("send the deck", a), occ("send the deck", b)]).groups) == 2
    assert len(group([occ("send the deck", SAM), occ("send the deck", "Karan Joshi")]).groups) == 2


def test_DD_E07_different_text_not_merged():
    r = group([occ("send quote by Friday"), occ("send quote")])
    assert len(r.groups) == 2


def test_DD_E08_E09_E10_unresolved_and_unassigned_never_merged():
    u1, u2 = resolve("Priya", BOTH, []), resolve("Priya", BOTH, [])
    assert len(group([occ("same text here", u1), occ("same text here", u2)]).groups) == 2
    t = resolve("Everyone", BOTH, [])
    assert len(group([occ("same text here", t), occ("same text here", t)]).groups) == 2
    res_p = resolve("Priya", [NAIR], [])
    assert len(group([occ("same text here", res_p), occ("same text here", u1)]).groups) == 2


def test_DD_E11_lower_id_survives_with_alias_after_owner_change():
    a, b = occ("ship it now", SAM, oid="A-0002"), occ("ship it now", SAM, oid="A-0010")
    (item,) = group([b, a]).groups
    assert item.id == "A-0002" and item.aliases == ("A-0010",)


# ---- possible duplicates ----------------------------------------------------
def test_DD_P01_reworded_same_owner_flagged_not_merged():
    n1, n2 = resolve("Priya N.", BOTH, []), resolve("Priya Nair", BOTH, [])
    r = group([occ("to send revised quote", n1), occ("send revised quote by Friday", n2, meeting=D(2026, 9, 8))])
    assert len(r.groups) == 2
    flagged = kinds(r, "possible_duplicate")
    assert {(f.item_id, f.other_id) for f in flagged} == {(r.groups[0].id, r.groups[1].id), (r.groups[1].id, r.groups[0].id)}


def test_DD_P02_karan_freeze_variations_flagged():
    k = owner("Karan")
    r = group([occ("freeze invoice edits from 9 Oct", k), occ("freeze invoice edits from 12 Oct", k, meeting=D(2026, 9, 8))])
    assert len(r.groups) == 2 and len(kinds(r, "possible_duplicate")) == 2


def _items(*tasks, who=SAM):
    return group([occ(t, who) for t in tasks]).groups


def test_DD_P03_P04_symmetric_and_order_independent():
    items = _items("alpha beta gamma delta", "alpha beta gamma epsilon", "alpha beta gamma zeta")
    base = find_possible_duplicates(items)
    assert base == find_possible_duplicates(list(reversed(items)))
    shuffled = items[:]
    random.Random(1).shuffle(shuffled)
    assert base == find_possible_duplicates(shuffled)
    assert len(base) == 3 and all(a < b for a, b in base)  # P11-style: every pair once


def test_DD_P05_different_owners_not_flagged():
    r = group([occ("alpha beta gamma delta", SAM), occ("alpha beta gamma delta!!x", "Karan Joshi")])
    assert not kinds(r, "possible_duplicate")


def test_DD_P06_same_owner_unrelated_text_not_flagged():
    assert find_possible_duplicates(_items("book the large venue", "refactor billing module")) == []


def test_DD_P07_threshold_boundary():
    at = _items("apple berry cherry dates", "apple berry cherry elder")           # 3/5 = 0.6 -> flagged
    below = _items("apple berry cherry dates elder", "apple berry cherry figs grape")  # 3/7, no containment
    assert len(find_possible_duplicates(at)) == 1
    assert find_possible_duplicates(below) == []


def test_DD_P10_no_self_pair_after_exact_merge():
    items = _items("alpha beta gamma delta", "ALPHA beta gamma delta.")
    assert len(items) == 1 and find_possible_duplicates(items) == []


def test_DD_P12_tiny_task_sets_never_flagged():
    assert find_possible_duplicates(_items("ok", "ok now")) == []
    assert find_possible_duplicates(_items("", "   ")) == []


# ---- status -----------------------------------------------------------------
def status(*occs):
    r = group(list(occs))
    assert len(r.groups) == 1
    return r.groups[0].status, kinds(r, "reappeared_open_after_done")


def test_DD_S01_S09_done_command_is_sticky_and_beats_later_open():
    s, flags = status(occ("t t t", command=True, meeting=D(2026, 9, 1)), occ("t t t", meeting=D(2026, 9, 15)))
    assert s == "done" and len(flags) == 1


def test_DD_S02_latest_ticked_closes():
    assert status(occ("t", meeting=D(2026, 9, 1)), occ("t", checked=True, meeting=D(2026, 9, 8)))[0] == "done"


def test_DD_S03_done_never_reopened_by_later_open_copy():
    s, flags = status(occ("t", checked=True, meeting=D(2026, 9, 1)), occ("t", meeting=D(2026, 9, 8)))
    assert s == "done" and len(flags) == 1


def test_DD_S04_open_open_done():
    s, flags = status(occ("t", meeting=D(2026, 9, 1)), occ("t", meeting=D(2026, 9, 8)),
                      occ("t", checked=True, meeting=D(2026, 9, 15)))
    assert s == "done" and flags == []


def test_DD_S05_same_date_tie_prefers_done():
    s, flags = status(occ("t", checked=True, source="a.md"), occ("t", source="b.md"))
    assert s == "done" and flags == []


def test_DD_S06_unknown_date_done_then_dated_open_stays_done_with_flag():
    s, flags = status(occ("t", checked=True, meeting=None), occ("t", meeting=D(2026, 9, 8)))
    assert s == "done" and len(flags) == 1


def test_DD_S08_near_match_done_closes_nothing_else():
    k = owner("Karan")
    r = group([occ("freeze invoice edits from 9 Oct", k, checked=True),
               occ("freeze invoice edits from 12 Oct", k, meeting=D(2026, 9, 8))])
    assert sorted(i.status for i in r.groups) == ["done", "open"]


def test_open_stays_open():
    assert status(occ("t"), occ("t", meeting=D(2026, 9, 8))) == ("open", [])


# ---- merged item fields -----------------------------------------------------
def test_DD_F01_F02_F03_wording_and_due_from_latest_known_date():
    r = group([
        occ("send quote", due="by Mon", meeting=None, source="x.md"),
        occ("Send quote.", due="by Wed", meeting=D(2026, 9, 1)),
        occ("send QUOTE", due="by Fri", meeting=D(2026, 9, 8)),
    ])
    (item,) = r.groups
    assert (item.task, item.due_text) == ("send QUOTE", "by Fri")
    assert [o.due_text for o in item.occurrences] == ["by Mon", "by Wed", "by Fri"]


# ---- interface / idempotence ------------------------------------------------
def test_DD_I01_I06_idempotent_and_order_independent():
    occs = [occ("alpha beta gamma delta", meeting=D(2026, 9, d)) for d in (1, 8, 15)] + \
           [occ("alpha beta gamma epsilon", meeting=D(2026, 9, 2)), occ("lone task here", "Karan Joshi")]
    base = group(occs)
    assert base == group(occs)
    shuffled = occs[:]
    random.Random(5).shuffle(shuffled)
    assert base == group(shuffled)


def test_DD_I03_id_stable_when_occurrences_added():
    first = occ("ship it now", oid="A-0003", meeting=D(2026, 9, 1))
    later = occ("ship it now", oid="A-0009", meeting=D(2026, 9, 8))
    assert group([first]).groups[0].id == group([first, later]).groups[0].id == "A-0003"


def test_DD_I04_I05_empty_and_single():
    assert (group([]).groups, group([]).flags) == ([], [])
    r = group([occ("only one")])
    assert len(r.groups) == 1 and r.flags == []
