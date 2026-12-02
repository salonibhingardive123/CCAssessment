# Tasks: report

Plan: report/plan.md. Spec: report/spec.md. Tests: report/test-cases.md.

## A. Design decisions

- [ ] **RP-T01** Record decisions in plan section 3: headings, empty sections, wrap width, `(already known)` (omitted), trailing newline, parse-error truncation, no-candidates text. (RP-D03, F09, C03, C08)

## B. Foundations

- [ ] **RP-T02** Agree `IngestResult` and event kinds with `ingest/` (IN-T02); add a shared definition used by both.
- [ ] **RP-T03** Text helpers: `section`, `wrap` (hanging indent, width 100), `sanitize_line`, ordinal sort by (file, line). (RP-F01, F02, F05)

## C. Sections (in fixed order)

- [ ] **RP-T04** Header (folder, today, override note, no timestamp) and Summary (counts, arithmetic, "No changes since last ingest."). (RP-S04-S07, D02)
- [ ] **RP-T05** Files processed, Skipped (fixed vocabulary), Ignored. (RP-C01-C04)
- [ ] **RP-T06** Salvaged notes and Look-alikes (count + file + line per kind). (RP-C05, C06)
- [ ] **RP-T07** Ambiguous owners (id, file, raw, candidates, assign hint) and Unassigned items. (RP-C07-C09, C15)
- [ ] **RP-T08** Low-confidence dates and Date conflicts (show original text and chosen date; both values for mismatch). (RP-C10, C11)
- [ ] **RP-T09** Possible duplicates, Reappeared open after done, Next steps (only when N>0). (RP-C12-C14)
- [ ] **RP-T10** Section scaffolding guarantees: all 14 sections in order, `none` when empty, empty result handled. (RP-S01-S03)
- [ ] **RP-T11** Formatting guarantees: no ANSI, LF only, id and file on every item line, unicode and special-character filenames intact. (RP-F03, F04, F06-F09)

## D. Tests

- [ ] **RP-T12** Structure tests (section 1) with hand-built results.
- [ ] **RP-T13** Section-content tests (section 2) incl. offsite note scenario.
- [ ] **RP-T14** Formatting tests: line length, long tokens, shuffled-input determinism, large result of 1000 events. (section 3)
- [ ] **RP-T15** Determinism and purity tests (RP-D01-D05); golden report for sample folder (acceptance).
- [ ] **RP-T16** Event-kind coverage test: every ingest event kind appears in some section.
- [ ] **RP-T17** Exit-status relation checks handed to `cli/` suite (RP-X01, X02).

## E. Done when

- [ ] All P1 green; golden report approved; no I/O or clock use.
