# Tasks: parser

Plan: parser/plan.md. Spec: parser/spec.md. Tests: parser/test-cases.md.

## A. Design decisions

- [ ] **PA-T01** Record decisions in plan section 3 (empty attendees, duplicate Date, checkbox strictness, numbered lists, empty task, multi-owner, two dates, fence closing, unclosed constructs). (PA-M12, M14, I15-I18, S12, S15, N06, N07, N10, N11)

## B. Foundations

- [ ] **PA-T02** Define `ParsedNote`, `RawItem`, skipped-lookalike record types.
- [ ] **PA-T03** Pre-processing: BOM strip, CRLF/CR normalisation, 1-based line tracking, tab/trailing-space handling. (PA-R01-R03, R10, I13)
- [ ] **PA-T04** Top-level safety wrapper: never throws, returns partial result + warning. (PA-R04, R05)

## C. Metadata

- [ ] **PA-T05** Header-line parser: `# Meeting:`, `Date:`, `Attendees:`, case/bold tolerant. (PA-M01-M04, M08)
- [ ] **PA-T06** YAML front-matter mini-parser (flow + block lists), start-of-file only, malformed fallback + warning, precedence over header lines. (PA-M05-M07, M09, M13)
- [ ] **PA-T07** Attendee cleaning and `attendees_present` semantics; duplicate Date rule; no-header salvage case. (PA-M10-M12, M14, M15, M11)

## D. Look-alike exclusion (state machine)

- [ ] **PA-T08** Fenced code blocks (``` and ~~~, language tag, closing rules, unclosed). (PA-N03-N07)
- [ ] **PA-T09** HTML comments (single-line, multi-line, unclosed, same-line remainder). (PA-N08-N11)
- [ ] **PA-T10** Blockquotes at any depth, incl. `>- [ ]` and `>> `. (PA-N01, N02)
- [ ] **PA-T11** Record skipped look-alikes (line + kind) and ensure state resets after fence/comment ends; `ACTION:` also excluded inside them. (PA-N13-N15)
- [ ] **PA-T12** Ensure plain bullets, headings, prose decisions yield no item. (PA-N12)

## E. Item recognition

- [ ] **PA-T13** Checkbox items: `-`, `*`, `+`, `[ ]`, `[x]`, `[X]`, any nesting depth, strictness rules. (PA-I01-I04, I15-I18)
- [ ] **PA-T14** ACTION lines (case-insensitive, optional bullet). (PA-I05, I06)
- [ ] **PA-T15** Table parser: header detection, reordered/mixed-case columns, separator skip, missing Due, empty owner, escaped pipes, non-matching tables ignored. (PA-I07-I12)
- [ ] **PA-T16** Preserve source order across mixed forms and set `form` field. (PA-I14)

## F. Splitting

- [ ] **PA-T17** Owner extraction: `Owner to`, `Owner:`, `task — Owner`, `@` strip, initial/full-name preservation, placeholders returned as written, unicode. (PA-S01-S04, S08, S14, S16)
- [ ] **PA-T18** Due extraction: `by`, `due`, dash + date, ISO anywhere, `from <date>`, vague phrases verbatim. (PA-S05-S07, S11, S12, S17)
- [ ] **PA-T19** Uncertain-split fallback (whole line task, owner null), minimal markup stripping, multi-owner handling. (PA-S09, S10, S13, S15)

## G. Robustness and tests

- [ ] **PA-T20** Unit tests for all P1 IDs in sections 1-5 of test-cases.md.
- [ ] **PA-T21** Fixture tests against sample notes (09-30 offsite, incident-review, security-review, commented line, untitled, date variants). (PA-F01-F04)
- [ ] **PA-T22** Fuzz and performance: random bytes, 1 MB line, 100k lines, 1000-deep nesting, determinism. (PA-R05-R08, TS-NF05)
- [ ] **PA-T23** Purity check: no filesystem or clock access in module. (PA-R09)
- [ ] **PA-T24** Review P2 cases and document outcomes where "defined behaviour" is required.

## H. Done when

- [ ] All P1 green; fuzz never throws; skipped look-alikes exposed to ingest; decisions documented.
