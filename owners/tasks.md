# Tasks: owners

Plan: owners/plan.md. Spec: owners/spec.md. Tests: owners/test-cases.md.

## A. Design decisions

- [ ] **OW-T01** Record decisions in plan section 3 (cue mismatch, ambiguity precedence, unknown full names, multi-word/hyphen names, placeholder precedence, assign validation, keyword collision). (OW-R09, R18, R22, R25, A08, Q11, U06)

## B. Foundations

- [ ] **OW-T02** Define `Owner`, `OwnerState`, source enum; placeholder list as configurable constant. (OW-U05)
- [ ] **OW-T03** Name-folding helper (accent/case/whitespace/NBSP insensitive) separate from display name. (OW-R08, R20, R26)
- [ ] **OW-T04** Raw cleanup: strip `@`, trailing punctuation, parenthetical; extract first name + cue. (OW-R12, R13, R29)

## C. Resolution

- [ ] **OW-T05** Unassigned detection incl. null/empty/case/punctuation variants. (OW-U01-U04, U06, U07)
- [ ] **OW-T06** Exact full-name match against attendees then global set. (OW-R07, R08, R24)
- [ ] **OW-T07** Attendee first-name match and cue narrowing (initial, surname prefix). (OW-R01-R06, R10, R11, R19, R30)
- [ ] **OW-T08** Global fallback rules (no attendee list / no match) and ambiguity precedence. (OW-R14-R18)
- [ ] **OW-T09** Unresolved results with candidates (possibly empty); hyphen/multi-word handling; duplicate attendee dedupe. (OW-R09, R17, R21-R23, R25)
- [ ] **OW-T10** Guarantee `raw_text` preserved in all states; robustness for huge/control-char input. (OW-R27, R28, OW-U08)
- [ ] **OW-T11** Identity helper: resolved full name is the identity; two same-first-name people never conflated. (OW-R31)

## D. `assign`

- [ ] **OW-T12** Full-name normaliser: trim/collapse, adopt known spelling case/accent-insensitively; unknown accepted with warning; single-token and empty rejected. (OW-A05-A09)
- [ ] **OW-T13** Assign semantics: allowed on unresolved/unassigned/resolved (echo old -> new), unknown id error, latest wins. (OW-A01-A03, A13, A14) Needs `store/set_owner`.
- [ ] **OW-T14** Override persistence and precedence over later ingest resolution; merge after assign. (OW-A10, A11, A15) Needs `store/`, `dedupe/`.

## E. Query helpers and registry

- [ ] **OW-T15** `matches_owner_filter` with kind reporting; keyword normalisation. (OW-Q01-Q11)
- [ ] **OW-T16** `candidates_for_first_name` sorted, accent/case-insensitive. (OW-Q12-Q14)
- [ ] **OW-T17** Registry dedupe/order contract with `store/register_names`. (OW-K01-K05)

## F. Tests

- [ ] **OW-T18** Table tests for sections 1-2 (resolution, unassigned) from test-cases.md, P1 first.
- [ ] **OW-T19** Tests for `assign` (section 3) incl. store-level byte-identity on failure. (OW-A04)
- [ ] **OW-T20** Query helper and registry tests (sections 4-5).
- [ ] **OW-T21** Acceptance scenarios through ingest: standup with only Priya Shah, offsite with both Priyas, no-attendee standup, assign persistence.
- [ ] **OW-T22** Property/fuzz test: arbitrary raw strings never throw and preserve raw_text.

## G. Done when

- [ ] All P1 cases green; acceptance section 6 verified; decisions documented.
