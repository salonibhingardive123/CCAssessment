# Module spec: tests

Source: requirements.md section 9 (acceptance criteria), section 6 (edge cases), 7.2, 7.3, NFR-1, NFR-4.

## 1. Purpose

Proves every requirement. Tests are drawn from the sample notes (`notes_extracted/`, 36 files) plus small hand-made fixtures. No test depends on the real date or on a real Gmail account.

## 2. Layers

| Layer | Scope | Needs |
|---|---|---|
| Unit | one module's pure functions: `parser`, `dates`, `owners`, `dedupe`, `report`, `followup` (compose, address) | inline text fixtures |
| Integration | `ingest` + `store` + `list` against a temp data file; CLI commands end to end | temp dir, fixed `--today` |
| Acceptance | the 13 criteria of requirements section 9 run against the full sample folder | sample notes |
| Contract | `followup` with a **fake Gmail client** | recorded calls |

## 3. Ground rules

- **Fixed today:** every test passes an explicit today (`clock/` override). Suggested default: `2026-10-05` (document the choice).
- **Isolated store:** each test creates a fresh temp data file; no shared state.
- **No network, no real mailbox.** `followup` tests inject a fake connector.
- **Deterministic:** repeated runs give identical outputs; compare serialised store bytes where relevant (NFR-4).
- Sample notes are read-only inputs; tests copy to a temp folder when they need to modify or add files.

## 4. Fixtures

- `fixtures/` holds small purpose-built notes (one behaviour per file) in addition to the sample set: header variants, YAML front matter, each checkbox style, table forms, quoted/fenced/commented look-alikes, CRLF, BOM, empty, binary, no-header.
- A `fixtures/people.md`-style note pair with two Priyas and two Rahuls for owner tests.
- Golden outputs (expected `list` and report text) stored beside the fixtures for diff-style assertions.

## 5. Coverage matrix

| Area | Must test |
|---|---|
| parser | each item form (FR-I4); non-items (FR-I5, I7); `[x]`; metadata variants (FR-I3); CRLF/BOM; never throws |
| dates | every rule in `dates/` section 4 with fixed anchors; D2 Friday-on-Friday = +7; next Tuesday; end of month; mid-October; year rollover (D12); weekday conflict; filename fallback; header/filename mismatch; unknown meeting date |
| owners | attendee match; initial cue; global fallback; unresolved with candidates; unassigned set; FR-O6; accent/case insensitivity |
| assign | success; unknown id (exit 1, unchanged store); persists across re-ingest with no duplicate |
| dedupe | exact merge across three meetings; not merged across same-first-name people; possible-duplicate flags; idempotent |
| store | stable ids; sticky done; atomic write (simulate failure before commit); identical bytes on re-ingest; corrupt file handling |
| list | overdue definition (due today not overdue); filters AND; owner modes (full, first, unassigned, unresolved); sorting; plain-text overdue marker |
| followup | subject/body format; overdue/open sections; no CC/signature; address derivation (accents, hyphens, spaces); collision; unresolved fail-closed; unassigned reporting; no open items; connector failure leaves no state; **fake client asserts only create-draft is called** |
| report | all sections present, fixed order, deterministic |
| cli | exit codes 0/1/2; stdout vs stderr; usage errors; `--today` validation |

## 6. Acceptance tests (requirements section 9)

1. Ingest sample folder: no crash; report lists empty file, garbage file, ignored `.txt`, salvaged `untitled.md`.
2. Quoted, fenced and commented look-alikes yield no items.
3. 09-30 offsite yields items from all five syntaxes; `Everyone` unassigned; `Priya`/`Rahul` unresolved.
4. Re-ingest changes nothing; `done` survives re-ingest.
5. `list --status overdue` with fixed today returns only open, dated, past-due items.
6. `followup` for a resolved person creates exactly one draft, never sends, with Overdue and Open sections.
7. Same-first-name people never conflated in `list` or `followup`.
8. `assign <id> "Priya Nair"` persists across re-ingest; unknown id errors with no change.
9. `followup Priya` creates no draft, exits non-zero, lists both Priyas and unresolved items.
10. Same-address collision: no draft for either.
11. Date conventions with a fixed today (Friday/Friday, next Tuesday, end of month, weekday mismatch).
12. Filename-date fallback flagged low-confidence; mismatch flagged and header wins.
13. `followup` output lists unassigned items without emailing them.

## 7. Non-functional checks

- NFR-1: ingest of the 36-file sample completes in a few seconds (assert a generous timeout, e.g. 5 s, to avoid flakiness).
- 7.3 / D8: static check that no source file references any send-mail tool name; plus the runtime fake-client assertion.
- 7.1: fuzz-style test feeding random bytes, extremely long lines and deeply nested lists through `parser`; must not throw.

## 8. Conventions

- Test names state the requirement id they cover (e.g. `FR-D2 by-friday-on-friday-resolves-next-week`).
- A traceability table (requirement id → test name) is generated or maintained here so no requirement is left unproven.
- Failing test output must show input, expected and actual in plain text.

## 9. Out of scope

Load/stress testing, UI testing, testing against a live Gmail account (a manual smoke-test checklist may be documented instead, creating one real draft and confirming nothing is sent).
