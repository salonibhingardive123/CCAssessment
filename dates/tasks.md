# Tasks: dates

Plan: dates/plan.md. Spec: dates/spec.md. Tests: dates/test-cases.md.

## A. Design decisions

- [ ] **DT-T01** Record decisions from plan section 3 (week rules, weekend EOW, abbreviations, empty due, 29 Feb, filename padding, mixed phrases, year bounds). (DT-R11, R19-R22, E13, M16, M20, U04, U07)

## B. Foundations

- [ ] **DT-T02** Define types: `Confidence`, `Flag`, `MeetingDate`, `DueDate`.
- [ ] **DT-T03** Calendar helpers: validity (leap years), add days, weekday, last day of month, Monday of week. (DT-M12, R05, R24)
- [ ] **DT-T04** Text normaliser: case-insensitive, strip prefixes (`by due on before`), trailing punctuation, ordinals, dashes/parens, whitespace. Raw preserved. (DT-P01-P05, E20, E21)
- [ ] **DT-T05** Month-name table incl. `Sept`; weekday-name table incl. abbreviations.

## C. `resolve_meeting_date`

- [ ] **DT-T06** Parse ISO, `D Month YYYY`, `Weekday, D Month YYYY`, `Month D, YYYY`; weekday ignored for value but conflict flagged. (DT-M01-M05)
- [ ] **DT-T07** Reject impossible/ambiguous formats (slashes, 2-digit year, non-English, unicode digits). (DT-M11-M13, M19, M21, M22)
- [ ] **DT-T08** Filename fallback (leading ISO only), `low_confidence("from filename")`; none case. (DT-M06-M08, M14, M15)
- [ ] **DT-T09** Header/filename mismatch: header wins, flag with both values. (DT-M09, M10)
- [ ] **DT-T10** Edge handling: whitespace/punctuation around header, extreme years, no throw. (DT-M17, M18, M20)

## D. `resolve_due`

- [ ] **DT-T11** Explicit absolute dates (ISO, `10 Sep 2026`, `Sep 10, 2026`); weekday + date conflict flag. (DT-E01-E04)
- [ ] **DT-T12** Year-less dates with D12 rule, 31-day boundary, leap-day handling, `year_assumed` flag, `no_anchor` when M null. (DT-E05-E19, E22)
- [ ] **DT-T13** `today/EOD/end of day`, `tomorrow` incl. month/year/leap rollover. (DT-R01-R05)
- [ ] **DT-T14** Bare weekday strictly after M (+7 on same day). (DT-R06-R11)
- [ ] **DT-T15** `next <weekday>` (following Mon-Sun week, low). (DT-R12-R16)
- [ ] **DT-T16** `end of week/EOW`, `end of next week`, weekend behaviour. (DT-R17-R22)
- [ ] **DT-T17** `end of month`, `mid-<month>` (D12), no business-day shifting. (DT-R23-R32)
- [ ] **DT-T18** Unresolvable phrases -> null, `none`, `unparseable`; null raw -> no flag; empty/whitespace rule. (DT-U01-U07)
- [ ] **DT-T19** Hardening: very long input, random bytes, linear-time matching, no throw. (DT-P08)

## E. Tests

- [ ] **DT-T20** Implement table tests DT-M01-M22 (P1 first).
- [ ] **DT-T21** Implement table tests DT-E01-E22.
- [ ] **DT-T22** Implement table tests DT-R01-R32.
- [ ] **DT-T23** Implement DT-P01-P08 and DT-U01-U08; purity test with mocked/different system dates. (DT-P07)
- [ ] **DT-T24** Acceptance tests DT-A01-A07 (feed TS-AC11, TS-AC12).
- [ ] **DT-T25** Fuzz test for TS-NF06 (random header/due strings never throw).
- [ ] **DT-T26** Mutation sanity checks (Friday +7, D12 boundary).

## F. Done when

- [ ] All P1 cases green; no clock import; decisions documented; DT-U08 cross-checked once `list/` exists.
