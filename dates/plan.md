# Plan: dates

Sources: dates/spec.md, dates/test-cases.md.

## 1. Goal

Pure functions `resolve_meeting_date(header_text, filename)` and `resolve_due(raw_text, meeting_date)`. No system clock, no I/O. Raw text always preserved; every result carries confidence and flags.

## 2. Dependencies and order

- Depends on: nothing (leaf, pure). Shares the strict date-validity helper idea with `clock/`.
- Consumed by: `ingest/` (both functions), `store/` (stores results), `list/`, `followup/` (display only).
- Build early, in parallel with `clock/` and `parser/`.

## 3. Design decisions to fix (before coding)

| Topic | Proposed decision | Cases |
|---|---|---|
| Week definition | Mon-Sun, Gregorian only | R12-R22 |
| `end of week` on Sat/Sun | Friday of the coming week | R19, R20 |
| `end of next week` on Sat/Sun | Friday of the week after M's Mon-Sun week | R22 |
| Weekday abbreviations | Mon Monday Tue Tues Tuesday Wed Weds Wednesday Thu Thur Thurs Thursday Fri Friday Sat Saturday Sun Sunday all supported | R11 |
| Empty / whitespace due string | Treated as no due text (null-equivalent, no flag) | U04 |
| `29 Feb` where assumed year not leap | Roll to next year that is valid? Proposed: unparseable with `unparseable` flag, no guessing | E13 |
| Filename without zero padding (`2026-9-5-x.md`) | Not a leading ISO date: not used | M16 |
| Two-digit year, slash dates, non-English months | Unparseable, never guessed | M19, M21 |
| `before Friday` | Same as `Friday` per rules | P06 |
| Mixed (`Friday or Monday`) | Unparseable | U07 |
| Header trailing punctuation/whitespace | Trimmed | M17 |
| Years outside 1900-2100 | Accept any 4-digit calendar-valid year, no crash | M20 |
| Weekday conflict with year-less date | Check against assumed year | E22 |

## 4. Approach

1. **Calendar helpers**: `is_valid_date(y,m,d)`, `add_days`, `weekday(date)`, `last_day_of_month`, `monday_of_week`. Hand-rolled or stdlib; no locale dependence.
2. **Normaliser** (spec section 5): casefold, collapse whitespace, strip leading `by/due/on/before/from` per spec, strip trailing punctuation, ordinal suffixes, surrounding dashes/parens. Keep `raw` untouched.
3. **Meeting date**: ordered strategy list: ISO, `D Month YYYY` (with optional weekday prefix, `Sept` variant, case-insensitive), `Month D, YYYY`. Weekday mismatch -> flag (DT-M04). Fallback to leading filename ISO (low, `low_confidence("from filename")`). Mismatch flag carries both values. Impossible dates are unparseable.
4. **Due resolution**: ordered matcher table: absolute (ISO, day-month-year, month-day-year) -> year-less dates (D12, low, `year_assumed`) -> relative keywords (today/EOD, tomorrow, bare weekday strictly after M, `next <weekday>`, EOW, end of next week, end of month, mid-month) -> unresolvable. No anchor: only full-year absolute dates resolve; else `no_anchor`.
5. **D12 boundary**: assumed year = M.year; if candidate < M - 31 days then year+1 (candidate exactly 31 days before stays in year).
6. **Bounds**: use linear-time matching (no catastrophic regex); cap input length for safety (DT-P08).

## 5. Test strategy

- Table-driven tests copied one-to-one from dates/test-cases.md (DT-M, E, R, P, U, A) with fixed anchors; reference calendar in file header.
- Property/fuzz: random strings never throw (DT-P08, TS-NF06); purity test with different system dates (DT-P07).
- Mutation sanity: Friday +7 to +0, `<=` boundary in D12 must fail tests.

## 6. Risks

- Ambiguous semantics (`next <weekday>`, EOW on weekends): lock decisions in section 3 first, then write tests.
- Over-eager parsing (guessing): enforce "unparseable over guess" rule.

## 7. Definition of done

All P1 cases pass; every decision in section 3 documented in code comments/docs; module has no import of any clock facility.
