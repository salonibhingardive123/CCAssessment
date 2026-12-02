# Module spec: dates

Source: requirements.md 5.3 (FR-D1–D8), D1, D2, D3, D9, D12, 6.4, 6.7, acceptance 11–12.

## 1. Purpose

Pure date logic: resolve the meeting date of a note, and resolve each due phrase into a calendar date relative to that meeting date. Records the original text, a confidence level and flags. It never reads the system clock; "today" is not needed here except by `list/`.

## 2. Data

```
Confidence = exact | low | none
MeetingDate { date: Date | null, confidence: exact | low | none, source: header | filename | none, flags: Flag[] }
DueDate     { raw: string | null, date: Date | null, confidence: Confidence, flags: Flag[] }
Flag = low_confidence(reason) | weekday_date_conflict | header_filename_mismatch
     | year_assumed | no_anchor | unparseable
```

All dates are calendar dates (no time, no timezone). Arithmetic uses the Gregorian calendar only; weeks run Monday to Sunday.

## 3. Meeting date (FR-D6, D9)

Inputs: raw header/front-matter date text, filename.

1. Parse header text. Accepted: ISO `2026-09-01`; `9 September 2026`; `Monday, 14 September 2026` (weekday ignored for value, checked for conflict); month-name variants (`Sep`, `Sept`). Result `confidence = exact`.
2. If header missing or unparseable (e.g. `sometime last week`), try a leading date in the filename (`2026-09-15-...md`). Result `confidence = low`, `source = filename`, flag `low_confidence("from filename")`.
3. If both fail: `date = null`, `source = none`. Items keep original text; relative due dates stay unresolved; flagged (FR-D6). Note is still ingested.
4. If header and filename dates both exist and differ: header wins, flag `header_filename_mismatch` with both values.
5. Impossible dates (`2026-02-30`) are treated as unparseable.

## 4. Due-date resolution (FR-D1–D5, D1–D3, D12)

Anchor `M` = meeting date. If `M` is null, only absolute phrases with a full year can resolve; everything else → `date = null`, flag `no_anchor`.

### 4.1 Explicit dates

| Phrase | Result | Confidence |
|---|---|---|
| ISO `2026-10-02` | as written | exact |
| `10 Sep 2026`, `Sep 10, 2026` | as written | exact |
| `Oct 3rd`, `10 Sep` (no year) | D12 rule below | low (`year_assumed`) |
| `by Wed 16 Sep` | date wins; weekday checked | exact, or exact + `weekday_date_conflict` |

**D12 year rule:** use `M`'s year; if that date is more than 31 days **before** `M`, use the next year. Always flag low-confidence.

**Weekday/date conflict (D3):** `Wed 17 Sep` where 17 Sep is not a Wednesday → use the date, flag `weekday_date_conflict`.

### 4.2 Relative phrases (all strictly deterministic)

| Phrase | Rule | Confidence |
|---|---|---|
| `today`, `EOD`, `end of day` | `M` | exact |
| `tomorrow` | `M + 1` | exact |
| bare weekday (`by Friday`, `Mon`) | next occurrence **strictly after** `M` (D2: `by Friday` said on a Friday → +7) | exact |
| `next <weekday>` | that weekday in the following Mon–Sun calendar week | low |
| `end of week` / `EOW` | Friday of `M`'s week (if `M` is Sat/Sun, Friday of the coming week—document) | low |
| `end of next week` | Friday of the following week | low |
| `end of month` | last day of `M`'s month | low |
| `mid-<month>` / `mid October` | the 15th (year per D12) | low |
| `from 9 Oct`, `by 9 Oct` | explicit-date rule | low (year-less) |

No business-day or holiday shifting (D3).

### 4.3 Unresolvable

Phrases with no usable anchor (`sometime last week`, `soon`, `ASAP`, `next quarter`): `date = null`, `confidence = none`, flag `unparseable`; original text kept. Item is treated as undated (never overdue, FR-D5) but flagged in the report.

### 4.4 No due text

`raw = null`, `date = null`, `confidence = none`, no flag. Undated; can never be overdue (FR-D5).

## 5. Parsing rules

- Case-insensitive; ignore leading `by`, `due`, `on`, `before`; strip trailing punctuation, ordinal suffixes (`3rd`), and surrounding dashes/parentheses.
- Month names: full and 3-letter, plus `Sept`.
- Pure function `resolve_due(raw_text, meeting_date) -> DueDate` and `resolve_meeting_date(header_text, filename) -> MeetingDate`. Easy to table-test.
- Raw text always preserved in the result (FR-D3).

## 6. Acceptance checks (fixed meeting dates)

- Friday meeting, `by Friday` → +7 days.
- `next Tuesday` said Wed 2026-09-09 → Tuesday 2026-09-15 (low).
- `end of month` → last day of month (low).
- `Wed 17 Sep` with 17 Sep not a Wednesday → 17 Sep + conflict flag.
- `Oct 3rd` in a December meeting → October of next year, low.
- No header, filename `2026-09-15-...` → date from filename, low; header/filename mismatch → header wins and flagged.
- Note with neither: relative phrases unresolved, flagged, items still present.

## 7. Out of scope

Times of day, time zones, locales other than English, business-day/holiday calendars, recurring dates, natural-language beyond the listed phrases.
