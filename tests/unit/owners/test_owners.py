"""Table tests for owners/ (owners/test-cases.md). Persistence cases (OW-A04, A10,
A11, A15, K03) belong to store/ and ingest/ and are not covered here."""
import random
import string

import pytest

from actiontrack import owners
from actiontrack.owners import (
    InvalidName,
    Owner,
    assign,
    candidates_for_first_name,
    fold,
    matches_owner_filter,
    register_names,
    resolve,
    same_person,
)

NAIR, SHAH = "Priya Nair", "Priya Shah"
MEHTA, VERMA = "Rahul Mehta", "Rahul Verma"
BOTH_PRIYAS = [NAIR, SHAH]
ALL_KNOWN = [NAIR, SHAH, MEHTA, VERMA, "Anita Rao", "Sam Lee"]


def res(raw, attendees=None, global_names=ALL_KNOWN):
    return resolve(raw, attendees, global_names)


def assert_resolved(o, name, source):
    assert (o.state, o.full_name, o.source) == ("resolved", name, source), o


# ---- 1. resolution ----------------------------------------------------------
def test_OW_R01_unique_attendee_first_name():
    assert_resolved(res("Sam", ["Sam Lee", NAIR]), "Sam Lee", "attendee")


def test_OW_R02_only_one_priya_attending():
    assert_resolved(res("Priya", [SHAH, "Sam Lee"]), SHAH, "attendee")


def test_OW_R03_two_priyas_unresolved_with_candidates():
    o = res("Priya", BOTH_PRIYAS)
    assert (o.state, o.full_name, o.candidates, o.first_name) == ("unresolved", None, (NAIR, SHAH), "Priya")


@pytest.mark.parametrize("raw,name", [
    ("Priya N.", NAIR), ("Priya S", SHAH), ("Priya Na", NAIR), ("PRIYA N.", NAIR),
])
def test_OW_R04_R05_R06_R29_cue_resolves(raw, name):
    assert_resolved(res(raw, BOTH_PRIYAS), name, "initial")


@pytest.mark.parametrize("raw", ["Priya Nair", "priya nair", "PRIYA NAIR", "  priya   nair "])
def test_OW_R07_R08_full_name_keeps_stored_display(raw):
    assert_resolved(res(raw, BOTH_PRIYAS), NAIR, "attendee")


def test_OW_R09_cue_matches_nobody_fails_closed():
    o = res("Priya M.", BOTH_PRIYAS)
    assert (o.state, o.candidates) == ("unresolved", (NAIR, SHAH))


def test_OW_R10_R11_rahul():
    rahuls = [MEHTA, VERMA]
    o = res("Rahul", rahuls)
    assert (o.state, o.candidates) == ("unresolved", (MEHTA, VERMA))
    assert_resolved(res("Rahul V.", rahuls), VERMA, "initial")


@pytest.mark.parametrize("raw", ["@anita", "Anita,", "Anita.", "Anita (design)", "@Anita:", "Anita ( design"])
def test_OW_R12_R13_punctuation_stripped(raw):
    assert_resolved(res(raw, ["Anita Rao"]), "Anita Rao", "attendee")


def test_OW_R14_global_fallback_without_attendee_list():
    assert_resolved(res("Anita", None), "Anita Rao", "global")
    assert_resolved(res("Anita", []), "Anita Rao", "global")


def test_OW_R15_global_ambiguous_stays_unresolved():
    o = res("Priya", None)
    assert (o.state, o.candidates) == ("unresolved", (NAIR, SHAH))


def test_OW_R16_attendees_present_but_name_absent_uses_global():
    assert_resolved(res("Karan", ["Sam Lee"], ALL_KNOWN + ["Karan Joshi"]), "Karan Joshi", "global")


def test_OW_R17_unknown_name_unresolved_empty_candidates():
    o = res("Zed", ["Sam Lee"])
    assert (o.state, o.candidates, o.first_name) == ("unresolved", (), "Zed")


def test_OW_R18_global_never_overrides_attendee_ambiguity():
    o = res("Priya", BOTH_PRIYAS, BOTH_PRIYAS + ["Priya Rao"])
    assert (o.state, o.candidates) == ("unresolved", (NAIR, SHAH))


def test_OW_R19_cue_narrows_in_attendee_step():
    assert_resolved(res("Priya N", BOTH_PRIYAS, BOTH_PRIYAS + ["Priya Nagar"]), NAIR, "initial")


@pytest.mark.parametrize("raw", ["Zoë", "zoe", "ZOË"])
@pytest.mark.parametrize("stored", ["Zoe Müller", "Zoë Müller"])
def test_OW_R20_accent_insensitive_keeps_stored_spelling(raw, stored):
    assert_resolved(res(raw, [stored]), stored, "attendee")


def test_OW_R21_hyphenated_first_name_is_one_token():
    assert_resolved(res("anne-marie", ["Anne-Marie Lee"]), "Anne-Marie Lee", "attendee")
    o = res("Anne", ["Anne-Marie Lee"], ["Anne-Marie Lee"])
    assert (o.state, o.candidates) == ("unresolved", ())


def test_OW_R22_multiword_first_name_first_token_is_first_name():
    assert_resolved(res("Mary", ["Mary Ann Lee"]), "Mary Ann Lee", "attendee")
    assert_resolved(res("Mary Ann Lee", ["Mary Ann Lee"]), "Mary Ann Lee", "attendee")


def test_OW_R23_duplicate_attendee_entries_are_one_person():
    assert_resolved(res("Priya", [SHAH, "priya shah", "Priya  Shah"]), SHAH, "attendee")


def test_OW_R24_full_name_found_in_global_only():
    assert_resolved(res("Priya Nair", ["Sam Lee"]), NAIR, "global")


def test_OW_R25_unknown_full_name_unresolved_empty_candidates():
    o = res("Bob Stone", ["Sam Lee"])
    assert (o.state, o.candidates) == ("unresolved", ())


@pytest.mark.parametrize("raw", ["  Sam\t", " Sam ", "Sam\n"])
def test_OW_R26_whitespace_normalised(raw):
    assert_resolved(res(raw, ["Sam Lee"]), "Sam Lee", "attendee")


@pytest.mark.parametrize("raw", ["Sam", "Priya", "Everyone", "Zed", "@anita,", "", None])
def test_OW_R27_raw_text_always_preserved(raw):
    assert res(raw, BOTH_PRIYAS).raw_text == raw


def test_OW_R28_huge_and_control_char_input_never_crashes():
    for raw in ["A" * 10_000, "Sam" + "\x00" * 50, "\x07\x1b[31m", " ".join(["Priya"] * 5000)]:
        assert res(raw, BOTH_PRIYAS).state in {"resolved", "unresolved", "unassigned"}


def test_OW_R28_random_strings_never_crash():
    rng = random.Random(7)
    alphabet = string.printable + "éÅłøΩ "
    for _ in range(500):
        raw = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 40)))
        o = res(raw, BOTH_PRIYAS)
        assert o.raw_text == raw


def test_OW_R30_shared_initial_stays_ambiguous():
    o = res("Priya N.", [NAIR, "Priya Nagar"])
    assert (o.state, o.candidates) == ("unresolved", ("Priya Nagar", NAIR))


def test_OW_R31_identity_is_full_name_never_first_name():
    a, b = res("Priya N.", BOTH_PRIYAS), res("Priya S.", BOTH_PRIYAS)
    assert not same_person(a.full_name, b.full_name)
    assert same_person("priya  NAIR", NAIR) and same_person("Zoë Müller", "zoe muller")


# ---- 2. unassigned ----------------------------------------------------------
@pytest.mark.parametrize("raw", [
    "Everyone", "Team", "All", "Someone", "TBD", "Anyone", "N/A",
    "EVERYONE", "tbd", "N/a", "Everyone:", "@team", "TBD.", "  team  ",
])
def test_OW_U01_U02_U04_placeholders_unassigned(raw):
    o = res(raw, ["Sam Lee"])
    assert (o.state, o.full_name, o.candidates, o.raw_text) == ("unassigned", None, (), raw)


@pytest.mark.parametrize("raw", [None, "", "   ", "\t "])
def test_OW_U03_empty_is_unassigned(raw):
    o = res(raw, ["Sam Lee"])
    assert o.state == "unassigned" and o.raw_text == raw


def test_OW_U05_placeholder_list_is_a_constant(monkeypatch):
    monkeypatch.setattr(owners, "PLACEHOLDERS", owners.PLACEHOLDERS | {"nobody"})
    assert res("Nobody", ["Sam Lee"]).state == "unassigned"
    assert resolve("Sam", ["Sam Lee"], [], placeholders=frozenset({"sam"})).state == "unassigned"


def test_OW_U06_placeholder_beats_real_first_name():
    assert res("All", ["All Smith"]).state == "unassigned"


@pytest.mark.parametrize("raw", ["Everyone except Sam", "Team A"])
def test_OW_U07_non_exact_placeholder_falls_to_name_logic(raw):
    o = res(raw, ["Sam Lee"])
    assert (o.state, o.candidates) == ("unresolved", ())


def test_OW_U08_unassigned_has_no_name_to_derive_email_from():
    o = res("Everyone")
    assert o.full_name is None and o.first_name is None


# ---- 3. assign --------------------------------------------------------------
def unresolved():
    return res("Priya", BOTH_PRIYAS)


def test_OW_A01_assign_unresolved():
    r = assign(unresolved(), "Priya Nair", ALL_KNOWN)
    assert_resolved(r.owner, NAIR, "assign")
    assert r.owner.raw_text == "Priya" and r.known and r.warning is None


def test_OW_A02_assign_unassigned():
    r = assign(res("TBD"), "Sam Lee", ALL_KNOWN)
    assert_resolved(r.owner, "Sam Lee", "assign")
    assert r.owner.raw_text == "TBD"


def test_OW_A03_assign_resolved_echoes_old_and_new():
    r = assign(res("Sam", ["Sam Lee"]), "Rahul Mehta", ALL_KNOWN)
    assert r.previous.full_name == "Sam Lee" and r.owner.full_name == MEHTA


@pytest.mark.parametrize("given", ["priya  nair", "  PRIYA NAIR ", "Priya Náir", "priya nair"])
def test_OW_A05_A06_known_spelling_used(given):
    r = assign(unresolved(), given, ALL_KNOWN)
    assert r.owner.full_name == NAIR and r.known


def test_OW_A07_unknown_full_name_accepted_with_warning():
    r = assign(unresolved(), "Jane  Doe", ALL_KNOWN)
    assert r.owner.full_name == "Jane Doe" and not r.known
    assert "no email can be derived reliably" in r.warning


def test_OW_A08_single_token_rejected():
    with pytest.raises(InvalidName):
        assign(unresolved(), "Priya", ALL_KNOWN)


@pytest.mark.parametrize("given", ["", "   ", "\t", None])
def test_OW_A09_empty_name_rejected(given):
    with pytest.raises(InvalidName):
        assign(unresolved(), given, ALL_KNOWN)


def test_OW_A13_latest_assign_wins():
    first = assign(unresolved(), "Priya Nair", ALL_KNOWN).owner
    assert assign(first, "Priya Shah", ALL_KNOWN).owner.full_name == SHAH


def test_OW_A14_assign_may_contradict_raw_text():
    r = assign(unresolved(), "Rahul Mehta", ALL_KNOWN)
    assert_resolved(r.owner, MEHTA, "assign")
    assert r.owner.raw_text == "Priya"


# ---- 4. query helpers -------------------------------------------------------
NAIR_O = res("Priya N.", BOTH_PRIYAS)
SHAH_O = res("Priya S.", BOTH_PRIYAS)
AMBIG_O = res("Priya", BOTH_PRIYAS)
RAHUL_O = res("Rahul V.", [MEHTA, VERMA])
TBD_O = res("TBD")


@pytest.mark.parametrize("q", ["Priya Nair", "priya nair", "PRIYA  NAIR", "Priya Náir"])
def test_OW_Q01_Q02_full_name_query(q):
    m = matches_owner_filter(NAIR_O, q)
    assert (m.match, m.kind) == (True, "full")


def test_OW_Q03_first_name_query_matches_resolved_and_unresolved():
    for o in (NAIR_O, SHAH_O, AMBIG_O):
        m = matches_owner_filter(o, "Priya")
        assert (m.match, m.kind) == (True, "first")


def test_OW_Q04_Q05_non_matches():
    assert not matches_owner_filter(RAHUL_O, "Priya").match
    assert not matches_owner_filter(NAIR_O, "Pri").match
    assert not matches_owner_filter(NAIR_O, "").match


def test_OW_Q06_Q07_unassigned_keyword():
    assert matches_owner_filter(TBD_O, "unassigned") == (True, "unassigned")
    assert not matches_owner_filter(NAIR_O, "unassigned").match
    assert matches_owner_filter(TBD_O, "  UNASSIGNED ").match  # Q10


def test_OW_Q08_unresolved_keyword():
    assert matches_owner_filter(AMBIG_O, "unresolved") == (True, "unresolved")
    assert not matches_owner_filter(NAIR_O, "unresolved").match


def test_OW_Q09_full_name_query_does_not_claim_ambiguous_item():
    assert not matches_owner_filter(AMBIG_O, "Priya Nair").match


def test_OW_Q11_keyword_wins_over_person_named_unassigned():
    person = Owner("Unassigned", "resolved", "Unassigned", "Unassigned", (), "global")
    assert not matches_owner_filter(person, "unassigned").match


def test_OW_Q12_Q13_Q14_candidates():
    assert candidates_for_first_name("Priya", ALL_KNOWN) == [NAIR, SHAH]
    assert candidates_for_first_name("PRIYA", reversed(ALL_KNOWN)) == [NAIR, SHAH]
    assert candidates_for_first_name("zed", ALL_KNOWN) == []
    assert candidates_for_first_name("zoe", ["Zoë Müller"]) == ["Zoë Müller"]


# ---- 5. known-names registry ------------------------------------------------
def test_OW_K01_K02_K05_register_dedupes_sorts_keeps_first_spelling():
    got = register_names(["Sam Lee", "Priya Shah"], ["priya  shah", "Zoë Müller", "zoe muller", NAIR, ""])
    assert got == [NAIR, SHAH, "Sam Lee", "Zoë Müller"]


def test_OW_K04_register_never_removes():
    assert register_names(ALL_KNOWN, []) == sorted(ALL_KNOWN)


# ---- fold -------------------------------------------------------------------
def test_fold_accents_case_whitespace():
    assert fold("  ZOË  Müller ") == "zoe muller"
    assert fold("Łukasz Øster") == fold("lukasz oster")
