"""followup tests (followup/test-cases.md). Fake Gmail client, real Store in a temp dir, today 2026-10-05."""

from __future__ import annotations

from datetime import date

import pytest

from actiontrack import followup, store
from actiontrack.owners import Owner
from actiontrack.store import OccurrenceIn

TODAY = date(2026, 10, 5)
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


def make(tmp_path, names, *occs):
    st = store.Store.load(tmp_path / "d.json")
    st.register_names(names)
    st.upsert_occurrences(occs)
    return st


class FakeGmail:
    """Records every call; exposes send-like methods that must never be reached."""

    def __init__(self, fail=None):
        self.calls, self.fail = [], fail

    def create_draft(self, to, subject, body):
        self.calls.append(("create_draft", to, subject, body))
        if self.fail:
            raise self.fail
        return {"id": "r-1"}

    def send_message(self, *a, **k):  # pragma: no cover - must not run
        raise AssertionError("send called")

    forward = reply = send_message


@pytest.fixture
def st(tmp_path):
    return make(
        tmp_path, ["Priya Nair", "Sam Lee"],
        occ("Past due one", resolved("Priya Nair"), "2026-10-01", line=1),
        occ("Older due", resolved("Priya Nair"), "2026-09-20", line=2),
        occ("Due today", resolved("Priya Nair"), "2026-10-05", line=3),
        occ("Undated", resolved("Priya Nair"), line=4),
        occ("Finished", resolved("Priya Nair"), "2026-09-01", checked=True, line=5),
        occ("Sam task", resolved("Sam Lee"), "2026-10-09", line=6),
        occ("Review prototype", unassigned("Everyone"), line=7),
    )


def build(st, q):
    return followup.build_followup(q, st, TODAY)


# ---- address -------------------------------------------------------------------
@pytest.mark.parametrize("name,expected", [
    ("Priya Nair", "priya.nair@coditas.com"),                       # FU-A01
    ("Zoë Müller", "zoe.muller@coditas.com"),                       # FU-A02
    ("Anne-Marie Lee", "anne-marie.lee@coditas.com"),               # FU-A03
    ("Mary Ann Lee", "mary.lee@coditas.com"),                       # FU-A04
    ("José García", "jose.garcia@coditas.com"),                     # FU-A05
    ("Łukasz Nowak", "lukasz.nowak@coditas.com"),
    ("Søren Ødegård", "soren.odegard@coditas.com"),
    ("Renée Ñandú", "renee.nandu@coditas.com"),
    ("  PRIYA   NAIR ", "priya.nair@coditas.com"),                  # FU-A06
    ("Tim O'Brien", "tim.obrien@coditas.com"),                      # FU-A08
    ("Priya N. Nair", "priya.nair@coditas.com"),                    # FU-A10
])
def test_FU_A_addresses(name, expected):
    assert followup.derive_address(name) == expected


@pytest.mark.parametrize("name", ["Madonna", "李 雷", "", "Priya 李"])  # FU-A07, FU-A09
def test_FU_A07_A09_cannot_derive(name):
    assert followup.derive_address(name) is None


@pytest.mark.parametrize("name", ["Zoë Müller", "A-B C-D", "Ünal Ço", "x y"])
def test_FU_A12_address_charset(name):
    import re
    assert re.fullmatch(r"[a-z0-9.-]+@coditas\.com", followup.derive_address(name))


# ---- target resolution -----------------------------------------------------------
def test_FU_T01_T02_full_name_case_insensitive(st):
    assert build(st, "Priya Nair").owner == "Priya Nair"
    assert build(st, "priya nair").owner == "Priya Nair"


def test_FU_T03_unique_first_name(st):
    assert build(st, "Sam").owner == "Sam Lee"


def test_FU_T04_ambiguous_first_name_fails_closed(tmp_path):
    s = make(tmp_path, ["Priya Nair", "Priya Shah"],
             occ("Do thing", resolved("Priya Nair"), line=1),
             occ("Prepare deck", unresolved("Priya", "Priya Nair", "Priya Shah"), line=2))
    res = build(s, "Priya")
    assert isinstance(res, followup.FollowupError) and res.kind == "ambiguous"
    assert "Priya Nair, Priya Shah" in res.message and "A-0002 Prepare deck" in res.message
    assert 'actiontrack assign <id> "<Full Name>"' in res.message


def test_FU_T05_unique_first_name_but_unresolved_items(tmp_path):
    s = make(tmp_path, ["Sam Lee"], occ("A", resolved("Sam Lee"), line=1),
             occ("B", unresolved("Sam"), line=2))
    assert build(s, "Sam").kind == "ambiguous"


@pytest.mark.parametrize("q", ["Everyone", "unassigned", "TBD", "Team"])
def test_FU_T06_unassigned_targets(st, q):
    res = build(st, q)
    assert res.kind == "unassigned" and any("Review prototype" in r for r in res.unassigned_report)


def test_FU_T07_T09_unknown_names(st):
    assert build(st, "Nobody Here").kind == "unknown"
    assert build(st, "Pri").kind == "unknown"


def test_FU_T08_blank_is_usage(st):
    assert build(st, "   ").kind == "usage"


def test_FU_T10_odd_characters_do_not_crash(st):
    assert build(st, "a.*(b[").kind == "unknown"


def test_FU_T11_registry_person_without_items(tmp_path):
    s = make(tmp_path, ["Zed Zimmer"], occ("x", resolved("Sam Lee"), line=1))
    res = build(s, "Zed Zimmer")
    assert res.kind == "nothing" and res.is_noop


# ---- collection ------------------------------------------------------------------
def test_FU_C01_C02_open_and_overdue_only(st):
    plan = build(st, "Priya Nair")
    assert "Finished" not in plan.body and "Sam task" not in plan.body
    assert (plan.open_count, plan.overdue_count) == (4, 2)


def test_FU_C04_only_done_items(tmp_path):
    s = make(tmp_path, ["Priya Nair"], occ("Done", resolved("Priya Nair"), checked=True))
    assert build(s, "Priya Nair").kind == "nothing"


def test_FU_C07_other_same_first_name_excluded(tmp_path):
    s = make(tmp_path, ["Priya Nair", "Priya Shah"], occ("Nair task", resolved("Priya Nair"), line=1),
             occ("Shah task", resolved("Priya Shah"), line=2))
    plan = build(s, "Priya Shah")
    assert "Shah task" in plan.body and "Nair task" not in plan.body


def test_FU_C06_assigned_item_included(tmp_path):
    s = make(tmp_path, ["Priya Nair", "Priya Shah"], occ("Prepare deck", unresolved("Priya"), line=1))
    s.set_owner("A-0001", "Priya Shah")
    assert "Prepare deck" in build(s, "Priya Shah").body


def test_FU_C09_C10_due_today_open_yesterday_overdue(st):
    body = build(st, "Priya Nair").body
    over, _, open_ = body.partition("\nOpen\n")
    assert "Due today" in open_ and "Due today" not in over
    assert "Past due one" in over


# ---- collision ---------------------------------------------------------------------
def test_FU_X01_X04_collision(tmp_path):
    # The registry folds case/accents, so "Zoë Müller" and "Zoe Muller" are one person (never a collision);
    # distinct people collide only through the first+last rule, e.g. a dropped middle name.
    s = make(tmp_path, ["Zoë Müller", "Zoe Muller"], occ("t", resolved("Zoe Muller"), line=1))
    assert isinstance(build(s, "Zoe Muller"), followup.FollowupPlan)
    s = make(tmp_path / "x", ["Anne Marie Lee", "Anne Lee"], occ("t", resolved("Anne Lee"), line=1)) \
        if (tmp_path / "x").mkdir() is None else None
    res = build(s, "Anne Lee")
    assert res.kind == "collision" and "anne.lee@coditas.com" in res.message


def test_FU_X03_unrelated_collision_does_not_block(tmp_path):
    s = make(tmp_path, ["Zoë Müller", "Zoe Muller", "Sam Lee"], occ("t", resolved("Sam Lee"), line=1))
    assert isinstance(build(s, "Sam Lee"), followup.FollowupPlan)


def test_FU_X06_middle_name_collision(tmp_path):
    s = make(tmp_path, ["Mary Ann Lee", "Mary Lee"], occ("t", resolved("Mary Lee"), line=1))
    assert build(s, "Mary Lee").kind == "collision"


# ---- content -----------------------------------------------------------------------
def test_FU_D01_D03_subject(st):
    assert build(st, "Priya Nair").subject == "Action items — 4 open (2 overdue)"


def test_FU_D02_no_overdue_omits_section(st):
    plan = build(st, "Sam Lee")
    assert plan.subject == "Action items — 1 open (0 overdue)" and "Overdue" not in plan.body


def test_FU_D05_D06_intro_and_no_signature(st):
    body = build(st, "Priya Nair").body
    assert body.splitlines()[0] == "Hi Priya, here are your outstanding action items from recent meetings."
    assert body.splitlines()[-1].startswith("- Undated")


def test_FU_D07_D08_ordering(st):
    body = build(st, "Priya Nair").body
    assert body.index("Older due") < body.index("Past due one") < body.index("Open") \
        < body.index("Due today") < body.index("Undated")


def test_FU_D10_line_format(st):
    assert "- Sam task - due 2026-10-09; source: 2026-09-01 (a.md)" in build(st, "Sam Lee").body


def test_FU_D11_D12_low_confidence_and_unparseable(tmp_path):
    s = make(tmp_path, ["Sam Lee"],
             occ("Low", resolved("Sam Lee"), "2026-09-18", raw="end of next week", conf="low", line=1),
             occ("Vague", resolved("Sam Lee"), None, raw="soon", line=2))
    body = build(s, "Sam Lee").body
    assert "due 2026-09-18 (from 'end of next week')" in body
    assert "no due date (from 'soon')" in body


def test_FU_D13_duplicate_note_hides_nothing(tmp_path):
    s = make(tmp_path, ["Sam Lee"],
             occ("Send the quarterly report to finance", resolved("Sam Lee"), src="a.md", line=1),
             occ("Send quarterly report to the finance team", resolved("Sam Lee"), src="b.md", line=1))
    body = build(s, "Sam Lee").body
    items = s.all()
    if any("possible_duplicate" in i.flags for i in items):
        assert "possibly the same as:" in body
    assert body.count("\n- ") == len(items)


def test_FU_D15_newlines_collapsed(tmp_path):
    s = make(tmp_path, ["Sam Lee"], occ('Fix "quotes"\nand\tlines', resolved("Sam Lee")))
    assert '- Fix "quotes" and lines - ' in build(s, "Sam Lee").body


def test_FU_D17_D18_many_items_deterministic(tmp_path):
    s = make(tmp_path, ["Sam Lee"], *[occ(f"Task number {i} {'x' * i}", resolved("Sam Lee"), line=i + 1)
                                       for i in range(200)])
    a, b = build(s, "Sam Lee"), build(s, "Sam Lee")
    assert a.body == b.body and a.body.count("\n- ") == 200


def test_FU_D20_unicode_preserved(tmp_path):
    s = make(tmp_path, ["Zoë Müller"], occ("Prüfe die Übersicht", resolved("Zoë Müller")))
    plan = build(s, "Zoë Müller")
    assert "Prüfe die Übersicht" in plan.body and plan.body.startswith("Hi Zoë,")


# ---- hard constraints / failures -----------------------------------------------------
def test_FU_H01_H05_only_create_draft_called(st):
    g = FakeGmail()
    for q in ["Priya Nair", "Sam", "Everyone", "Nobody Here"]:
        followup.run_followup(q, st, TODAY, lambda: g)
    assert {c[0] for c in g.calls} == {"create_draft"} and len(g.calls) == 2


def test_FU_D04_H07_draft_call_has_no_cc_or_from(st):
    g = FakeGmail()
    followup.run_followup("Sam Lee", st, TODAY, lambda: g)
    assert g.calls == [("create_draft", "sam.lee@coditas.com", "Action items — 1 open (0 overdue)",
                        build(st, "Sam Lee").body)]


def test_FU_H03_twice_two_drafts(st):
    g = FakeGmail()
    for _ in range(2):
        followup.run_followup("Sam Lee", st, TODAY, lambda: g)
    assert len(g.calls) == 2


def test_FU_H06_build_is_pure(st, tmp_path):
    before = st.dumps()
    build(st, "Priya Nair")
    assert st.dumps() == before and not (tmp_path / "d.json").exists()


def test_FU_E01_default_client_unavailable(st):
    r = followup.run_followup("Sam Lee", st, TODAY)
    assert r.exit_kind == "operational" and "Gmail connector not available/authorised; no draft created" in r.stderr


def test_FU_E03_tool_error_leaves_store_unchanged(st):
    before = st.dumps()
    r = followup.run_followup("Sam Lee", st, TODAY, lambda: FakeGmail(fail=RuntimeError("boom")))
    assert r.exit_kind == "operational" and st.dumps() == before and "boom" not in r.stderr


def test_FU_E05_timeout_warns_draft_may_exist(st):
    r = followup.run_followup("Sam Lee", st, TODAY, lambda: FakeGmail(fail=TimeoutError()))
    assert "may already exist" in r.stderr


def test_FU_E04_receipt_without_id_points_to_drafts(st):
    class Odd(FakeGmail):
        def create_draft(self, *a):
            return None

    r = followup.run_followup("Sam Lee", st, TODAY, lambda: Odd())
    assert r.exit_kind == "ok" and "check your Gmail Drafts folder" in r.stdout


def test_FU_E06_E07_success_report(st):
    r = followup.run_followup("Priya Nair", st, TODAY, lambda: FakeGmail())
    assert r.exit_kind == "ok"
    for part in ("Priya Nair", "priya.nair@coditas.com", "4 open (2 overdue)", "draft id r-1", "Nothing was sent"):
        assert part in r.stdout
    assert "Review prototype" in r.stdout  # unassigned listed at the end, informational


def test_FU_E08_nonzero_exit_means_no_draft(st):
    g = FakeGmail()
    for q in ["Everyone", "Nobody Here", "   "]:
        assert followup.run_followup(q, st, TODAY, lambda: g).exit_kind in ("operational", "usage")
    assert g.calls == []


def test_FU_T06_unassigned_run_reports_items_exit_operational(st):
    r = followup.run_followup("Everyone", st, TODAY)
    assert r.exit_kind == "operational" and "Review prototype" in r.stderr


def test_FU_A11_unknown_assigned_name_warns(tmp_path):
    s = make(tmp_path, [], occ("t", resolved("Jane Doe")))
    s.set_owner("A-0001", "Jane Doe")
    plan = followup.build_followup("Jane Doe", s, TODAY)
    # registry only learns names at ingest; an assigned unknown name is warned about
    assert isinstance(plan, followup.FollowupPlan) and plan.recipient == "jane.doe@coditas.com"
    assert plan.warnings and "unverified" in plan.warnings[0]
