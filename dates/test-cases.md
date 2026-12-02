# Test cases: dates

Source: dates/spec.md. Table-driven pure-function tests. Weeks Mon–Sun. Reference calendar (2026): 1 Sep = Tue; 9 Sep = Wed; 11 Sep = Fri; 14 Sep = Mon; 15 Sep = Tue; 16 Sep = Wed; 17 Sep = Thu; 12 Sep = Sat; 13 Sep = Sun.

## 1. `resolve_meeting_date(header_text, filename)`

| ID | Header | Filename | Expected | Pri |
|---|---|---|---|---|
| DT-M01 | `2026-09-01` | any | 2026-09-01, exact, source=header | P1 |
| DT-M02 | `9 September 2026` | – | 2026-09-09 exact | P1 |
| DT-M03 | `Monday, 14 September 2026` | – | 2026-09-14 exact, no flag | P1 |
| DT-M04 | `Tuesday, 14 September 2026` (wrong weekday) | – | date used; weekday conflict flagged (value ignores weekday) | P1 |
| DT-M05 | `9 Sep 2026`, `9 Sept 2026`, `Sep 9, 2026`, `9 SEPTEMBER 2026` | – | 2026-09-09 each | P1 |
| DT-M06 | `sometime last week` | `2026-09-15-sync.md` | 2026-09-15, low, source=filename, flag `low_confidence("from filename")` | P1 |
| DT-M07 | missing (null/empty) | `2026-09-15-sync.md` | same as above | P1 |
| DT-M08 | `sometime last week` | `untitled.md` | date null, source none, confidence none | P1 |
| DT-M09 | `2026-09-01` | `2026-09-15-x.md` | header wins; flag `header_filename_mismatch` containing both values | P1 |
| DT-M10 | `2026-09-15` | `2026-09-15-x.md` | no mismatch flag | P1 |
| DT-M11 | `2026-02-30` | – | unparseable; falls to filename/none | P1 |
| DT-M12 | `2026-02-29` (non-leap) / `2028-02-29` (leap) | – | invalid / valid | P1 |
| DT-M13 | `2026-13-01`, `2026-00-10`, `2026-09-00`, `2026-09-31` | – | unparseable | P1 |
| DT-M14 | impossible header + impossible filename date | – | none | P2 |
| DT-M15 | Filename date not leading (`notes-2026-09-15.md`) | – | not used (leading only) | P2 |
| DT-M16 | Filename `2026-9-5-x.md` (no zero-pad) | – | defined behaviour documented | P2 |
| DT-M17 | Header with whitespace/extra punctuation `  2026-09-01.  ` | – | parsed | P2 |
| DT-M18 | Header `1 Sept 2026` / month typo `Septmber` | – | Sept ok; typo unparseable | P2 |
| DT-M19 | Two-digit year `1/9/26`, slash dates `09/01/2026` | – | unparseable (not in accepted formats), never guessed | P1 |
| DT-M20 | Year 1999 / 2100 / 0000 | – | defined behaviour, no crash | P2 |
| DT-M21 | Non-English month (`1 septembre 2026`) | – | unparseable | P2 |
| DT-M22 | Non-ASCII digits / unicode dashes in ISO | – | unparseable, no crash | P2 |

## 2. `resolve_due` — explicit dates

| ID | Raw | Meeting M | Expected | Pri |
|---|---|---|---|---|
| DT-E01 | `2026-10-02` | 2026-09-01 | 2026-10-02 exact | P1 |
| DT-E02 | `10 Sep 2026`, `Sep 10, 2026` | any | 2026-09-10 exact | P1 |
| DT-E03 | `by Wed 16 Sep` | 2026-09-09 | 2026-09-16 exact, no flag | P1 |
| DT-E04 | `Wed 17 Sep` (17 Sep is Thu) | 2026-09-09 | 2026-09-17, exact + `weekday_date_conflict` | P1 |
| DT-E05 | `Oct 3rd` | 2026-09-09 | 2026-10-03, low, `year_assumed` | P1 |
| DT-E06 | `10 Sep` | 2026-09-09 | 2026-09-10 low | P1 |
| DT-E07 | `Oct 3rd` | 2026-12-10 | 2027-10-03 low (D12 rollover) | P1 |
| DT-E08 | `10 Sep` | 2026-10-12 (31 days before = boundary: 11 Sep) | boundary tests below | P1 |
| DT-E09 | year-less date exactly 31 days before M | M=2026-10-12, `11 Sep` | 2026-09-11 (not "more than 31") | P1 |
| DT-E10 | year-less date 32 days before M | M=2026-10-12, `10 Sep` | 2027-09-10 | P1 |
| DT-E11 | year-less date equal to M | M=2026-09-09, `9 Sep` | 2026-09-09 | P2 |
| DT-E12 | year-less date after M in same year | M=2026-01-05, `Dec 25` | 2026-12-25 | P2 |
| DT-E13 | `29 Feb` with M in 2027 (non-leap, assumed year) | – | if assumed year invalid: unparseable or next valid; no crash, documented | P1 |
| DT-E14 | `29 Feb` with M=2027-12-01 → next year 2028 | – | 2028-02-29 | P2 |
| DT-E15 | `31 Sep`, `30 Feb 2026` | any | unparseable | P1 |
| DT-E16 | `2026-10-02` with M=null | null | resolves (full year) exact | P1 |
| DT-E17 | `10 Sep 2026` with M=null | null | resolves | P1 |
| DT-E18 | `10 Sep` with M=null | null | null, `no_anchor` | P1 |
| DT-E19 | `from 9 Oct`, `by 9 Oct` | 2026-09-09 | 2026-10-09 low (year-less) | P1 |
| DT-E20 | Ordinals `1st, 2nd, 3rd, 4th, 11th, 22nd` | – | stripped correctly | P2 |
| DT-E21 | `Sept 3` / `SEPT 3` | – | parsed | P2 |
| DT-E22 | Weekday + year-less conflict (`Wed 17 Sep` M in 2026) when weekday matches another year | – | date wins; conflict computed against the assumed year | P2 |

## 3. `resolve_due` — relative phrases

M examples: Wed 2026-09-09, Fri 2026-09-11, Sat 2026-09-12, Sun 2026-09-13, Mon 2026-09-14.

| ID | Raw | M | Expected | Conf | Pri |
|---|---|---|---|---|---|
| DT-R01 | `today`, `EOD`, `end of day`, `by EOD` | any | M | exact | P1 |
| DT-R02 | `tomorrow` | 2026-09-09 | 2026-09-10 | exact | P1 |
| DT-R03 | `tomorrow` | 2026-09-30 | 2026-10-01 (month rollover) | exact | P1 |
| DT-R04 | `tomorrow` | 2026-12-31 | 2027-01-01 (year rollover) | exact | P1 |
| DT-R05 | `tomorrow` | 2028-02-28 | 2028-02-29 (leap) | exact | P2 |
| DT-R06 | `by Friday` | Fri 2026-09-11 | 2026-09-18 (+7, D2) | exact | P1 |
| DT-R07 | `by Friday` | Wed 2026-09-09 | 2026-09-11 | exact | P1 |
| DT-R08 | `by Friday` | Sat 2026-09-12 | 2026-09-18 | exact | P1 |
| DT-R09 | `Mon` | Mon 2026-09-14 | 2026-09-21 | exact | P1 |
| DT-R10 | `Mon` | Sun 2026-09-13 | 2026-09-14 | exact | P1 |
| DT-R11 | each weekday name: `Mon Monday Tue Tues Tuesday Wed Weds Wednesday Thu Thur Thurs Thursday Fri Friday Sat Saturday Sun Sunday` | fixed | resolves or documented unsupported abbreviations | – | P2 |
| DT-R12 | `next Tuesday` | Wed 2026-09-09 | 2026-09-15, low | low | P1 |
| DT-R13 | `next Monday` | Wed 2026-09-09 | 2026-09-14 (following week) | low | P1 |
| DT-R14 | `next Wednesday` | Wed 2026-09-09 | 2026-09-16 | low | P1 |
| DT-R15 | `next Friday` | Mon 2026-09-14 | 2026-09-25 (following Mon–Sun week, not this Friday) | low | P1 |
| DT-R16 | `next Monday` | Sun 2026-09-13 | following week Mon 2026-09-21 (week of Sun is Mon 7–Sun 13) | low | P1 |
| DT-R17 | `end of week`, `EOW` | Wed 2026-09-09 | Fri 2026-09-11 | low | P1 |
| DT-R18 | `end of week` | Fri 2026-09-11 | 2026-09-11 (same Friday) | low | P1 |
| DT-R19 | `end of week` | Sat 2026-09-12 | Fri 2026-09-18 (documented) | low | P1 |
| DT-R20 | `end of week` | Sun 2026-09-13 | Fri 2026-09-18 | low | P1 |
| DT-R21 | `end of next week` | Wed 2026-09-09 | 2026-09-18 | low | P1 |
| DT-R22 | `end of next week` | Sun 2026-09-13 | defined (Friday of following week relative to M's week; document) | low | P2 |
| DT-R23 | `end of month` | 2026-09-09 | 2026-09-30 | low | P1 |
| DT-R24 | `end of month` | 2026-02-10 / 2028-02-10 | 2026-02-28 / 2028-02-29 | low | P1 |
| DT-R25 | `end of month` | last day of month (2026-09-30) | 2026-09-30 | low | P2 |
| DT-R26 | `end of month` | 2026-12-15 | 2026-12-31 | low | P2 |
| DT-R27 | `mid-October`, `mid October`, `mid-oct` | 2026-09-09 | 2026-10-15 low | low | P1 |
| DT-R28 | `mid-September` | 2026-09-09 | 2026-09-15 | low | P2 |
| DT-R29 | `mid-June` | 2026-12-10 | 2027-06-15 (D12) | low | P1 |
| DT-R30 | `mid-<month>` 31+ days before M boundary | – | follows D12 | low | P2 |
| DT-R31 | Any relative phrase with M=null | null | date null, `no_anchor` | none | P1 |
| DT-R32 | No weekend/holiday shifting: `end of month` falling on Sunday | 2026-05-10 → 2026-05-31 (Sun) | unchanged | – | P1 |

## 4. Parsing rules / normalisation

| ID | Raw | Expected | Pri |
|---|---|---|---|
| DT-P01 | `BY FRIDAY`, `by friday`, `By Friday` | same result | P1 |
| DT-P02 | prefixes `by`, `due`, `on`, `before` (`due 2026-10-02`, `on Monday`, `before 10 Oct`) | stripped | P1 |
| DT-P03 | trailing punctuation `Friday.`, `Friday,`, `(Friday)`, `- Friday -` | stripped | P1 |
| DT-P04 | extra whitespace / tabs `  by   Friday  ` | handled | P2 |
| DT-P05 | `raw` always preserved exactly as input (including prefix/case/punctuation) | `DueDate.raw == input` | P1 |
| DT-P06 | `before Friday` semantics | resolves as Friday per rules (no "day before"); documented | P2 |
| DT-P07 | Purity: same inputs → same output, no system clock read (run with mocked clock/different real date) | identical | P1 |
| DT-P08 | Very long string (100KB), random bytes | no throw, unparseable | P1 |

## 5. Unresolvable / none

| ID | Raw | Expected | Pri |
|---|---|---|---|
| DT-U01 | `sometime last week` | date null, none, flag `unparseable`, raw kept | P1 |
| DT-U02 | `soon`, `ASAP`, `next quarter`, `TBD`, `whenever`, `Q4` | same | P1 |
| DT-U03 | null raw | date null, none, **no flag**, raw null | P1 |
| DT-U04 | empty string / whitespace | treated as no due text (document) or unparseable; no crash | P1 |
| DT-U05 | `next week` / `this week` / `last Friday` (not in listed phrases) | unparseable (no guessing), flag | P1 |
| DT-U06 | `in 3 days`, `2 weeks`, `12:00`, `5pm` | unparseable / time ignored per scope | P2 |
| DT-U07 | Mixed `Friday or Monday` | unparseable or deterministic first; documented | P2 |
| DT-U08 | Unresolved item is never treated as overdue (cross-check in list tests) | – | P1 |

## 6. Acceptance (from spec)

| ID | Case | Expected |
|---|---|---|
| DT-A01 | Friday meeting, `by Friday` | +7 days |
| DT-A02 | `next Tuesday` said Wed 2026-09-09 | 2026-09-15 low |
| DT-A03 | `end of month` | last day, low |
| DT-A04 | `Wed 17 Sep` mismatch | 17 Sep + conflict flag |
| DT-A05 | `Oct 3rd`, December meeting | Oct next year, low |
| DT-A06 | No header, filename `2026-09-15-...` | filename date low; mismatch → header wins and flagged |
| DT-A07 | Neither header nor filename date | relative phrases unresolved and flagged; items still present |
