"""dates: pure meeting-date and due-date resolution (dates/spec.md).

No I/O and no clock: "today" is never needed here. Weeks run Monday-Sunday,
Gregorian calendar only. Unparseable beats guessing.

Decisions (dates/plan.md section 3):
- ``end of week`` said on Sat/Sun -> Friday of the coming week.
- ``end of next week`` -> Friday of the Mon-Sun week after M's own week (so on
  Sat/Sun it equals ``end of week``).
- ``next <weekday>`` -> that weekday in the Mon-Sun week after M's week (D3).
- Blank due text is "no due text": raw=None, no flag.
- Year-less ``29 Feb`` whose assumed year is not a leap year: try the next year,
  else unparseable.
- Year-less dates (D12) are always low confidence, even with a matching weekday.
- Header formats: ISO, ``D Month YYYY``, ``Month D, YYYY``, optional ``Weekday,``
  prefix. Slash dates, 2-digit years and non-English months are unparseable.
- Filename date must be a leading zero-padded ISO date followed by a non-digit.
- Input longer than MAX_INPUT characters is unparseable.
"""

from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

Confidence = Literal["exact", "low", "none"]
Source = Literal["header", "filename", "none"]

MAX_INPUT = 1000

_MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
    "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7,
    "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
}
_WEEKDAYS = {
    "mon": 0, "monday": 0, "tue": 1, "tues": 1, "tuesday": 1,
    "wed": 2, "weds": 2, "wednesday": 2, "thu": 3, "thur": 3, "thurs": 3, "thursday": 3,
    "fri": 4, "friday": 4, "sat": 5, "saturday": 5, "sun": 6, "sunday": 6,
}
_MON = "|".join(sorted(_MONTHS, key=len, reverse=True))
_WD = "|".join(sorted(_WEEKDAYS, key=len, reverse=True))
_F = re.ASCII | re.IGNORECASE  # ASCII digits only; Unicode digits never match


@dataclass(frozen=True)
class Flag:
    kind: str  # low_confidence | weekday_date_conflict | header_filename_mismatch
    #            | year_assumed | no_anchor | unparseable
    detail: str = ""


@dataclass(frozen=True)
class MeetingDate:
    date: date | None
    confidence: Confidence
    source: Source
    flags: tuple[Flag, ...] = ()


@dataclass(frozen=True)
class DueDate:
    raw: str | None
    date: date | None
    confidence: Confidence
    flags: tuple[Flag, ...] = ()


# ---- calendar helpers -------------------------------------------------------
def _make(y: int, m: int, d: int) -> date | None:
    try:
        return date(y, m, d)
    except ValueError:  # impossible date or year outside 1..9999
        return None


def _monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def _last_day(d: date) -> date:
    return d.replace(day=calendar.monthrange(d.year, d.month)[1])


def _safe_add(d: date, days: int) -> date | None:
    try:
        return d + timedelta(days=days)
    except OverflowError:
        return None


def _yearless(month: int, day: int, anchor: date) -> date | None:
    """D12: anchor's year; more than 31 days before the anchor -> next year."""
    cand = _make(anchor.year, month, day)
    if cand is None:  # e.g. 29 Feb in a non-leap year
        return _make(anchor.year + 1, month, day)
    if (anchor - cand).days > 31:
        return _make(anchor.year + 1, month, day) or cand
    return cand


# ---- text helpers -----------------------------------------------------------
_ORD = re.compile(r"\b([0-9]{1,2})(?:st|nd|rd|th)\b", _F)
_WS = re.compile(r"\s+")
_PREFIX = re.compile(r"(?:by|due|on|before|from)\s+", _F)
_EDGE = " \t\r\n.,;:!?()[]-–—"


def _normalise(text: str) -> str:
    s = _WS.sub(" ", text.casefold()).strip(_EDGE)
    s = _ORD.sub(r"\1", s)
    while (m := _PREFIX.match(s)):
        s = s[m.end():].lstrip(_EDGE)
    return s.strip(_EDGE)


def _wd(name: str | None) -> int | None:
    return _WEEKDAYS[name.casefold()] if name else None


# Absolute-date patterns (fullmatch on normalised text).
_ISO = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})", _F)
_WDP = rf"(?:(?P<wd>{_WD}),?\s+)?"
_DMY = re.compile(rf"{_WDP}(?P<d>[0-9]{{1,2}})\s+(?P<m>{_MON})(?:,?\s+(?P<y>[0-9]{{4}}))?", _F)
_MDY = re.compile(rf"{_WDP}(?P<m>{_MON})\s+(?P<d>[0-9]{{1,2}})(?:,?\s+(?P<y>[0-9]{{4}}))?", _F)


def _match_dmy_mdy(s: str):
    return _DMY.fullmatch(s) or _MDY.fullmatch(s)


# ---- meeting date -----------------------------------------------------------
_FILE_ISO = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})(?![0-9])", _F)


def _parse_header(text: str) -> tuple[date, bool] | None:
    """Return (date, weekday_conflict) or None."""
    s = _WS.sub(" ", text).strip(_EDGE.replace("-", ""))
    m = _ISO.fullmatch(s)
    if m:
        d = _make(int(m[1]), int(m[2]), int(m[3]))
        return (d, False) if d else None
    m = _match_dmy_mdy(s)
    if m and m["y"]:
        d = _make(int(m["y"]), _MONTHS[m["m"].casefold()], int(m["d"]))
        if d is None:
            return None
        wd = _wd(m["wd"])
        return d, wd is not None and wd != d.weekday()
    return None


def _filename_date(filename: str | None) -> date | None:
    if not filename:
        return None
    base = re.split(r"[\\/]", filename)[-1]
    m = _FILE_ISO.match(base)
    return _make(int(m[1]), int(m[2]), int(m[3])) if m else None


def resolve_meeting_date(header_text: str | None, filename: str | None) -> MeetingDate:
    header = None
    has_header_text = bool(header_text and header_text.strip())
    if has_header_text and len(header_text) <= MAX_INPUT:
        header = _parse_header(header_text)
    fdate = _filename_date(filename)

    if header is not None:
        d, conflict = header
        flags: list[Flag] = []
        if conflict:
            flags.append(Flag("weekday_date_conflict", "weekday does not match date"))
        if fdate is not None and fdate != d:
            flags.append(Flag("header_filename_mismatch",
                              f"header {d.isoformat()} vs filename {fdate.isoformat()}"))
        return MeetingDate(d, "exact", "header", tuple(flags))

    flags = [Flag("unparseable", "header date")] if has_header_text else []
    if fdate is not None:
        flags.append(Flag("low_confidence", "from filename"))
        return MeetingDate(fdate, "low", "filename", tuple(flags))
    flags.append(Flag("no_anchor", "meeting date unknown"))
    return MeetingDate(None, "none", "none", tuple(flags))


# ---- due date ---------------------------------------------------------------
_TODAY = {"today", "eod", "end of day"}
_EOW = {"end of week", "eow"}
_NEXT_WD = re.compile(rf"next\s+(?P<wd>{_WD})", _F)
_BARE_WD = re.compile(rf"(?P<wd>{_WD})", _F)
_MID = re.compile(rf"mid[\s-]+(?P<m>{_MON})", _F)


def _unparseable(raw: str, detail: str = "") -> DueDate:
    return DueDate(raw, None, "none", (Flag("unparseable", detail),))


def _no_anchor(raw: str) -> DueDate:
    return DueDate(raw, None, "none", (Flag("no_anchor", "meeting date unknown"),))


def _low(raw: str, d: date | None, reason: str, *extra: Flag) -> DueDate:
    if d is None:
        return _unparseable(raw)
    return DueDate(raw, d, "low", (Flag("low_confidence", reason), *extra))


def resolve_due(raw_text: str | None, meeting_date: date | None) -> DueDate:
    if raw_text is None or not raw_text.strip():
        return DueDate(None, None, "none", ())
    raw = raw_text
    if len(raw) > MAX_INPUT:
        return _unparseable(raw, "too long")
    s = _normalise(raw)
    M = meeting_date

    # Absolute ISO.
    m = _ISO.fullmatch(s)
    if m:
        d = _make(int(m[1]), int(m[2]), int(m[3]))
        return DueDate(raw, d, "exact", ()) if d else _unparseable(raw, "impossible date")

    # Day-month / month-day, optional weekday and year.
    m = _match_dmy_mdy(s)
    if m:
        month, day, wd = _MONTHS[m["m"].casefold()], int(m["d"]), _wd(m["wd"])
        if m["y"]:
            d = _make(int(m["y"]), month, day)
            if d is None:
                return _unparseable(raw, "impossible date")
            flags = (Flag("weekday_date_conflict", "weekday does not match date"),) \
                if wd is not None and wd != d.weekday() else ()
            return DueDate(raw, d, "exact", flags)
        if M is None:
            return _no_anchor(raw)
        d = _yearless(month, day, M)
        if d is None:
            return _unparseable(raw, "impossible date")
        flags = [Flag("year_assumed", f"assumed {d.year}")]
        if wd is not None and wd != d.weekday():
            flags.append(Flag("weekday_date_conflict", "weekday does not match date"))
        return DueDate(raw, d, "low", tuple(flags))

    # Relative phrases need an anchor.
    rel = _relative(s, M, raw)
    return rel if rel is not None else _unparseable(raw)


def _relative(s: str, M: date | None, raw: str) -> DueDate | None:
    wd_m = _BARE_WD.fullmatch(s)
    nx_m = _NEXT_WD.fullmatch(s)
    mid_m = _MID.fullmatch(s)
    kind = (
        "today" if s in _TODAY else
        "tomorrow" if s == "tomorrow" else
        "eow" if s in _EOW else
        "eonw" if s == "end of next week" else
        "eom" if s == "end of month" else
        "wd" if wd_m else "nextwd" if nx_m else "mid" if mid_m else None
    )
    if kind is None:
        return None
    if M is None:
        return _no_anchor(raw)

    if kind == "today":
        return DueDate(raw, M, "exact", ())
    if kind == "tomorrow":
        d = _safe_add(M, 1)
        return DueDate(raw, d, "exact", ()) if d else _unparseable(raw)
    if kind == "wd":  # strictly after M, even on the same weekday (D2, D3)
        delta = (_WEEKDAYS[wd_m["wd"].casefold()] - M.weekday()) % 7 or 7
        d = _safe_add(M, delta)
        return DueDate(raw, d, "exact", ()) if d else _unparseable(raw)
    if kind == "nextwd":
        d = _safe_add(_monday(M), 7 + _WEEKDAYS[nx_m["wd"].casefold()])
        return _low(raw, d, "next weekday")
    if kind == "eow":
        weeks = 1 if M.weekday() >= 5 else 0
        return _low(raw, _safe_add(_monday(M), 7 * weeks + 4), "end of week")
    if kind == "eonw":
        return _low(raw, _safe_add(_monday(M), 11), "end of next week")
    if kind == "eom":
        return _low(raw, _last_day(M), "end of month")
    d = _yearless(_MONTHS[mid_m["m"].casefold()], 15, M)  # mid-<month>
    return _low(raw, d, "mid-month", Flag("year_assumed", f"assumed {d.year}")) if d \
        else _unparseable(raw)
