from datetime import date

import pytest

from actiontrack import clock


# CK-R: resolution order ------------------------------------------------------
def test_CK_R01_flag_only():
    t = clock.resolve_today("2026-10-05", None)
    assert (t.date, t.is_override) == (date(2026, 10, 5), True)


def test_CK_R02_env_only():
    assert clock.resolve_today(None, "2026-11-01").date == date(2026, 11, 1)


def test_CK_R03_flag_beats_env():
    assert clock.resolve_today("2026-10-05", "2026-11-01").date == date(2026, 10, 5)


def test_CK_R04_system_date_when_no_override():
    t = clock.resolve_today(None, None, system_today=lambda: date(2030, 1, 2))
    assert (t.date, t.is_override) == (date(2030, 1, 2), False)


def test_CK_R05_empty_env_is_unset():
    t = clock.resolve_today(None, "", system_today=lambda: date(2030, 1, 2))
    assert t.date == date(2030, 1, 2) and not t.is_override


def test_CK_R06_invalid_flag_never_falls_back_to_env():
    with pytest.raises(clock.ClockError, match="--today"):
        clock.resolve_today("5/10/2026", "2026-11-01")


def test_CK_R07_invalid_env_names_the_variable():
    with pytest.raises(clock.ClockError, match="ACTIONTRACK_TODAY"):
        clock.resolve_today(None, "garbage")


def test_CK_R08_invalid_env_ignored_when_flag_valid():
    assert clock.resolve_today("2026-10-05", "garbage").date == date(2026, 10, 5)


# CK-V: strict validation -----------------------------------------------------
@pytest.mark.parametrize("text", [
    "5/10/2026", "2026-10-5", "2026-1-05",                                   # V01, V02
    "2026-02-30", "2026-04-31", "2026-13-01", "2026-00-01", "2026-01-00",   # V03
    "2026-02-29",                                                            # V04 (not leap)
    "2026-10-05T10:00:00", "2026-10-05 ", " 2026-10-05", "20261005",        # V05
    "2026-10-05\n",                                                          # trailing newline
    "abc", "",                                                               # V06
    "２０２６-10-05", "+2026-10-05",                         # V08 unicode digits
    "0000-01-01",
])
def test_CK_V_rejected(text):
    with pytest.raises(ValueError):
        clock.parse_iso_date(text)


@pytest.mark.parametrize("text,expected", [
    ("2028-02-29", date(2028, 2, 29)),   # V04 leap year
    ("1900-01-01", date(1900, 1, 1)),    # V07 far past
    ("2999-12-31", date(2999, 12, 31)),  # V07 far future
    ("0001-01-01", date(1, 1, 1)),
])
def test_CK_V_accepted(text, expected):
    assert clock.parse_iso_date(text) == expected


# CK-B: guarantees ------------------------------------------------------------
def test_CK_B02_resolved_value_is_fixed_across_midnight():
    clock_calls = iter([date(2026, 10, 5), date(2026, 10, 6)])
    t = clock.resolve_today(None, None, system_today=lambda: next(clock_calls))
    assert [t.date for _ in range(5)] == [date(2026, 10, 5)] * 5


def test_CK_B03_value_is_a_date_not_a_datetime():
    t = clock.resolve_today("2026-10-05", None)
    assert type(t.date) is date


def test_CK_B04_override_note_only_when_overridden():
    assert clock.resolve_today("2026-10-05", None).override_note() == "using today = 2026-10-05 (override)"
    assert clock.resolve_today(None, None, system_today=lambda: date(2026, 1, 1)).override_note() is None
