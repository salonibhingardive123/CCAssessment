"""Table tests for dates/ (dates/test-cases.md). Reference calendar 2026:
1 Sep Tue, 9 Sep Wed, 11 Sep Fri, 12 Sat, 13 Sun, 14 Mon, 15 Tue, 16 Wed, 17 Thu."""
import random
import re
from datetime import date
from pathlib import Path

import pytest

from actiontrack import dates
from actiontrack.dates import resolve_due, resolve_meeting_date

D = date
WED, FRI, SAT, SUN, MON = D(2026, 9, 9), D(2026, 9, 11), D(2026, 9, 12), D(2026, 9, 13), D(2026, 9, 14)


def kinds(result):
    return {f.kind for f in result.flags}


# ---- resolve_meeting_date ---------------------------------------------------
@pytest.mark.parametrize("header,expected", [
    ("2026-09-01", D(2026, 9, 1)),                       # M01
    ("9 September 2026", WED),                           # M02
    ("Monday, 14 September 2026", MON),                  # M03
    ("9 Sep 2026", WED), ("9 Sept 2026", WED), ("Sep 9, 2026", WED),
    ("9 SEPTEMBER 2026", WED),                           # M05
    ("  2026-09-01.  ", D(2026, 9, 1)),                  # M17
    ("2028-02-29", D(2028, 2, 29)),                      # M12 leap
    ("1999-01-01", D(1999, 1, 1)), ("2100-12-31", D(2100, 12, 31)),  # M20
])
def test_DT_M_header_formats(header, expected):
    m = resolve_meeting_date(header, "x.md")
    assert (m.date, m.confidence, m.source) == (expected, "exact", "header")
    assert not kinds(m)


def test_DT_M04_weekday_conflict_flagged_date_used():
    m = resolve_meeting_date("Tuesday, 14 September 2026", None)
    assert m.date == MON and "weekday_date_conflict" in kinds(m) and m.confidence == "exact"


@pytest.mark.parametrize("header", [
    "2026-02-30", "2026-02-29", "2026-13-01", "2026-00-10", "2026-09-00", "2026-09-31",  # M11-13
    "1/9/26", "09/01/2026", "1 septembre 2026", "Septmber 9, 2026", "9 Septmber 2026",   # M18/19/21
    "２０２６-09-01", "2026\u201309\u201301", "0000-01-01",                                # M22
    "sometime last week", "",
])
def test_DT_M_unparseable_header_no_filename(header):
    m = resolve_meeting_date(header, "untitled.md")
    assert m.date is None and m.confidence == "none" and m.source == "none"
    assert "no_anchor" in kinds(m)


@pytest.mark.parametrize("header", ["sometime last week", None, "", "2026-02-30"])
def test_DT_M06_M07_filename_fallback(header):
    m = resolve_meeting_date(header, "2026-09-15-sync.md")
    assert (m.date, m.confidence, m.source) == (D(2026, 9, 15), "low", "filename")
    assert any(f.kind == "low_confidence" and f.detail == "from filename" for f in m.flags)


def test_DT_M09_mismatch_header_wins():
    m = resolve_meeting_date("2026-09-01", "2026-09-15-x.md")
    assert m.date == D(2026, 9, 1) and m.source == "header" and m.confidence == "exact"
    f = next(f for f in m.flags if f.kind == "header_filename_mismatch")
    assert "2026-09-01" in f.detail and "2026-09-15" in f.detail


def test_DT_M10_agreement_no_flag():
    assert not kinds(resolve_meeting_date("2026-09-15", "2026-09-15-x.md"))


@pytest.mark.parametrize("filename", [
    "notes-2026-09-15.md",   # M15 not leading
    "2026-9-5-x.md",         # M16 no zero padding
    "2026-09-150-x.md", "2026-02-30-x.md", "untitled.md", None, "",
])
def test_DT_M_filename_not_used(filename):
    assert resolve_meeting_date(None, filename).date is None


def test_DT_M_filename_with_directories_and_variants():
    assert resolve_meeting_date(None, "notes/2026-09-15.md").date == D(2026, 9, 15)
    assert resolve_meeting_date(None, "C:\\n\\2026-09-15_sync.md").date == D(2026, 9, 15)


# ---- resolve_due: explicit --------------------------------------------------
@pytest.mark.parametrize("raw,m,expected,conf", [
    ("2026-10-02", D(2026, 9, 1), D(2026, 10, 2), "exact"),          # E01
    ("10 Sep 2026", WED, D(2026, 9, 10), "exact"),                   # E02
    ("Sep 10, 2026", None, D(2026, 9, 10), "exact"),                 # E02/E17
    ("2026-10-02", None, D(2026, 10, 2), "exact"),                   # E16
    ("by Wed 16 Sep", WED, D(2026, 9, 16), "low"),                   # E03 (year-less => low)
    ("Oct 3rd", WED, D(2026, 10, 3), "low"),                         # E05
    ("10 Sep", WED, D(2026, 9, 10), "low"),                          # E06
    ("Oct 3rd", D(2026, 12, 10), D(2027, 10, 3), "low"),             # E07 / A05
    ("11 Sep", D(2026, 10, 12), D(2026, 9, 11), "low"),              # E09 exactly 31 days
    ("10 Sep", D(2026, 10, 12), D(2027, 9, 10), "low"),              # E10 32 days
    ("9 Sep", WED, WED, "low"),                                      # E11
    ("Dec 25", D(2026, 1, 5), D(2026, 12, 25), "low"),               # E12
    ("29 Feb", D(2027, 12, 1), D(2028, 2, 29), "low"),               # E14
    ("from 9 Oct", WED, D(2026, 10, 9), "low"),                      # E19
    ("by 9 Oct", WED, D(2026, 10, 9), "low"),
    ("1st Oct", WED, D(2026, 10, 1), "low"), ("22nd Oct", WED, D(2026, 10, 22), "low"),
    ("11th Oct", WED, D(2026, 10, 11), "low"),                       # E20
    ("SEPT 3", D(2026, 8, 1), D(2026, 9, 3), "low"),                 # E21
])
def test_DT_E_explicit(raw, m, expected, conf):
    r = resolve_due(raw, m)
    assert (r.date, r.confidence, r.raw) == (expected, conf, raw)
    assert ("year_assumed" in kinds(r)) == (conf == "low")


def test_DT_E03_no_conflict_flag_when_weekday_matches():
    r = resolve_due("by Wed 16 Sep", WED)
    assert r.date == D(2026, 9, 16) and "weekday_date_conflict" not in kinds(r)


def test_DT_E03_full_year_with_weekday_is_exact():
    r = resolve_due("Wed 16 Sep 2026", WED)
    assert (r.date, r.confidence) == (D(2026, 9, 16), "exact") and not r.flags


def test_DT_E04_weekday_conflict():
    r = resolve_due("Wed 17 Sep", WED)
    assert r.date == D(2026, 9, 17) and "weekday_date_conflict" in kinds(r)


def test_DT_E13_feb29_non_leap_year_rolls_to_next_valid_or_unparseable():
    r = resolve_due("29 Feb", D(2027, 1, 10))   # documented: next year if assumed year invalid
    assert r.date == D(2028, 2, 29)
    r = resolve_due("29 Feb", D(2029, 1, 10))   # 2029 and 2030 invalid -> unparseable
    assert r.date is None and "unparseable" in kinds(r)


@pytest.mark.parametrize("raw", ["31 Sep", "30 Feb 2026", "2026-02-30", "Feb 30"])
def test_DT_E15_impossible(raw):
    r = resolve_due(raw, WED)
    assert r.date is None and r.confidence == "none" and "unparseable" in kinds(r)


def test_DT_E18_yearless_without_anchor():
    r = resolve_due("10 Sep", None)
    assert r.date is None and r.confidence == "none" and "no_anchor" in kinds(r)


def test_DT_E22_conflict_checked_against_assumed_year():
    assert "weekday_date_conflict" not in kinds(resolve_due("Thu 17 Sep", WED))  # 2026: Thu
    assert "weekday_date_conflict" in kinds(resolve_due("Wed 17 Sep", WED))
    # Assumed year rolls to 2027 (17 Sep 2027 is a Friday).
    assert "weekday_date_conflict" not in kinds(resolve_due("Fri 17 Sep", D(2026, 12, 1)))


# ---- resolve_due: relative --------------------------------------------------
@pytest.mark.parametrize("raw", ["today", "EOD", "end of day", "by EOD"])
def test_DT_R01_today(raw):
    r = resolve_due(raw, WED)
    assert (r.date, r.confidence) == (WED, "exact")


@pytest.mark.parametrize("m,expected", [
    (WED, D(2026, 9, 10)), (D(2026, 9, 30), D(2026, 10, 1)),
    (D(2026, 12, 31), D(2027, 1, 1)), (D(2028, 2, 28), D(2028, 2, 29)),
])
def test_DT_R02_R05_tomorrow(m, expected):
    r = resolve_due("by tomorrow", m)
    assert (r.date, r.confidence) == (expected, "exact")


@pytest.mark.parametrize("raw,m,expected", [
    ("by Friday", FRI, D(2026, 9, 18)),    # R06 / A01 (D2)
    ("by Friday", WED, FRI),               # R07
    ("by Friday", SAT, D(2026, 9, 18)),    # R08
    ("Mon", MON, D(2026, 9, 21)),          # R09
    ("Mon", SUN, MON),                     # R10
])
def test_DT_R06_R10_bare_weekday(raw, m, expected):
    r = resolve_due(raw, m)
    assert (r.date, r.confidence) == (expected, "exact") and not r.flags


@pytest.mark.parametrize("names,wd", [
    (["Mon", "Monday"], 0), (["Tue", "Tues", "Tuesday"], 1), (["Wed", "Weds", "Wednesday"], 2),
    (["Thu", "Thur", "Thurs", "Thursday"], 3), (["Fri", "Friday"], 4), (["Sat", "Saturday"], 5),
    (["Sun", "Sunday"], 6),
])
def test_DT_R11_weekday_names(names, wd):
    for n in names:
        r = resolve_due(n, WED)
        assert r.date is not None and r.date.weekday() == wd and WED < r.date <= D(2026, 9, 16)


@pytest.mark.parametrize("raw,m,expected", [
    ("next Tuesday", WED, D(2026, 9, 15)),    # R12 / A02
    ("next Monday", WED, MON),                # R13
    ("next Wednesday", WED, D(2026, 9, 16)),  # R14
    ("next Friday", MON, D(2026, 9, 25)),     # R15
    # R16: Sun 13 Sep is in week Mon 7-Sun 13; following week is 14-20 -> Mon 14 (D3).
    # (test-cases.md says 21; that contradicts D3 and is treated as a doc error.)
    ("next Monday", SUN, MON),
])
def test_DT_R12_R16_next_weekday(raw, m, expected):
    r = resolve_due(raw, m)
    assert (r.date, r.confidence) == (expected, "low")
    assert "low_confidence" in kinds(r)


@pytest.mark.parametrize("raw,m,expected", [
    ("end of week", WED, FRI), ("EOW", WED, FRI),                        # R17
    ("end of week", FRI, FRI),                                           # R18
    ("end of week", SAT, D(2026, 9, 18)), ("end of week", SUN, D(2026, 9, 18)),  # R19/20
    ("end of next week", WED, D(2026, 9, 18)),                           # R21
    ("end of next week", SUN, D(2026, 9, 18)),                           # R22: following Mon-Sun week
    ("by end of next week", MON, D(2026, 9, 25)),
])
def test_DT_R17_R22_week_ends(raw, m, expected):
    r = resolve_due(raw, m)
    assert (r.date, r.confidence) == (expected, "low")


@pytest.mark.parametrize("m,expected", [
    (WED, D(2026, 9, 30)), (D(2026, 2, 10), D(2026, 2, 28)), (D(2028, 2, 10), D(2028, 2, 29)),
    (D(2026, 9, 30), D(2026, 9, 30)), (D(2026, 12, 15), D(2026, 12, 31)),
    (D(2026, 5, 10), D(2026, 5, 31)),   # R32 falls on Sunday: no shifting
])
def test_DT_R23_R26_R32_end_of_month(m, expected):
    r = resolve_due("end of month", m)
    assert (r.date, r.confidence) == (expected, "low")


@pytest.mark.parametrize("raw,m,expected", [
    ("mid-October", WED, D(2026, 10, 15)), ("mid October", WED, D(2026, 10, 15)),
    ("mid-oct", WED, D(2026, 10, 15)), ("mid-September", WED, D(2026, 9, 15)),
    ("mid-June", D(2026, 12, 10), D(2027, 6, 15)),                    # R29
    ("mid-September", D(2026, 10, 16), D(2026, 9, 15)),               # exactly 31 days: stays
    ("mid-September", D(2026, 10, 17), D(2027, 9, 15)),               # 32 days: rolls (D12)
])
def test_DT_R27_R30_mid_month(raw, m, expected):
    r = resolve_due(raw, m)
    assert (r.date, r.confidence) == (expected, "low")


@pytest.mark.parametrize("raw", ["today", "tomorrow", "Friday", "next Tuesday", "end of week",
                                 "end of next week", "end of month", "mid-October", "EOD"])
def test_DT_R31_relative_needs_anchor(raw):
    r = resolve_due(raw, None)
    assert r.date is None and r.confidence == "none" and "no_anchor" in kinds(r) and r.raw == raw


# ---- normalisation ----------------------------------------------------------
@pytest.mark.parametrize("raw", ["BY FRIDAY", "by friday", "By Friday", "due Friday", "on Friday",
                                 "before Friday", "Friday.", "Friday,", "(Friday)", "- Friday -",
                                 "  by   Friday  ", "by\tFriday", "due by Friday"])
def test_DT_P_normalisation(raw):
    r = resolve_due(raw, WED)
    assert r.date == FRI and r.raw == raw


def test_DT_P02_prefix_with_dates():
    assert resolve_due("due 2026-10-02", WED).date == D(2026, 10, 2)
    assert resolve_due("before 10 Oct", WED).date == D(2026, 10, 10)


def test_DT_P05_raw_preserved_none():
    assert resolve_due(None, WED).raw is None


# ---- unresolvable -----------------------------------------------------------
@pytest.mark.parametrize("raw", ["sometime last week", "soon", "ASAP", "next quarter", "TBD",
                                 "whenever", "Q4", "next week", "this week", "last Friday",
                                 "in 3 days", "2 weeks", "12:00", "5pm", "Friday or Monday"])
def test_DT_U_unparseable(raw):
    r = resolve_due(raw, WED)
    assert (r.date, r.confidence, r.raw) == (None, "none", raw) and "unparseable" in kinds(r)


def test_DT_U03_none_raw_no_flag():
    r = resolve_due(None, WED)
    assert (r.date, r.confidence, r.raw, r.flags) == (None, "none", None, ())


@pytest.mark.parametrize("raw", ["", "   ", "\t\n"])
def test_DT_U04_blank_is_no_due_text(raw):
    r = resolve_due(raw, WED)
    assert (r.date, r.confidence, r.raw, r.flags) == (None, "none", None, ())


def test_DT_A07_neither_header_nor_filename():
    m = resolve_meeting_date("sometime last week", "untitled.md")
    r = resolve_due("by Friday", m.date)
    assert m.date is None and r.date is None and "no_anchor" in kinds(r) and r.raw == "by Friday"


def test_DT_A06_filename_then_relative_due():
    m = resolve_meeting_date(None, "2026-09-15-sync.md")
    assert resolve_due("by Friday", m.date).date == D(2026, 9, 18)


# ---- robustness -------------------------------------------------------------
def test_DT_P07_purity_no_clock():
    src = Path(dates.__file__).read_text(encoding="utf-8")
    assert not re.search(r"date\.today|datetime\.now|import time|import .*clock|from .*clock", src)
    assert resolve_due("by Friday", WED) == resolve_due("by Friday", WED)


def test_DT_P08_long_and_random_inputs_never_throw():
    assert resolve_due("x" * 100_000, WED).date is None
    assert resolve_due("by " * 50_000, WED).date is None
    assert resolve_meeting_date("9 " * 50_000, "f").date is None
    rng = random.Random(1234)
    alphabet = list("abcdefg 0123456789-,./:()") + ["Σ", "É", "\x00", "\n"] + \
        "by Friday next end of month mid Oct Sept ".split(" ")
    for _ in range(3000):
        s = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 40)))
        for m in (None, WED):
            resolve_due(s, m)
        resolve_meeting_date(s, s)
    for _ in range(300):
        resolve_due(bytes(rng.randrange(256) for _ in range(50)).decode("latin-1"), WED)
