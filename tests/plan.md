# Plan: tests

Sources: tests/spec.md, tests/test-cases.md. Module-level cases live in each module's own test-cases.md; this plan covers the harness, fixtures, acceptance, non-functional and cross-module suites.

## 1. Goal

Prove every requirement: deterministic, isolated, offline tests with a fixed today, a fake Gmail client, and a traceability table so no requirement is left unproven.

## 2. Dependencies and order

- Harness, fixtures and helpers are built **first** (everything else uses them).
- Acceptance and cross-module suites are completed **last**, once `cli/` is wired.
- Depends on every module for end-to-end checks; no module depends on this one.

## 3. Design decisions to fix

| Topic | Proposed decision | Cases |
|---|---|---|
| Default today | `2026-10-05`, passed explicitly in every test | TS-H03 |
| Layout | `tests/unit/<module>/`, `tests/integration/`, `tests/acceptance/`, `tests/contract/`, `tests/fixtures/`, `tests/golden/` | spec section 4 |
| Sample notes | Read-only; tests copy into a temp dir before mutating | TS-H02 |
| Golden update workflow | One documented command regenerates goldens; diffs reviewed manually | TS-H07 |
| Test naming | `<REQ-ID> <kebab-description>` | TS-H04 |
| Traceability | Generated table (requirement id -> tests) plus a script that fails on gaps | TS-H05 |
| Fake Gmail client | Shared in `tests/contract/`; records calls; send/forward/reply fail the test | TS-NF04 |
| Time/system date faking | Helper to fake system date to 2000 / 2030 | TS-NF07 |

## 4. Approach

1. **Harness**: temp-dir fixture (fresh store per test), CLI runner (stdout, stderr, exit code, store bytes), byte-compare helper, fault-injection helpers, fake Gmail client, fake system clock.
2. **Fixtures**: purpose-built notes (one behaviour each): header variants, YAML, each checkbox style, table forms, quoted/fenced/commented, CRLF, BOM, empty, binary, no-header, two Priyas + two Rahuls (TS-H08); golden list and report outputs.
3. **Module suites**: delegated to each module's tasks; this module provides the shared helpers and the coverage matrix check.
4. **Acceptance suite**: TS-AC01-AC13 against the sample folder `notes_extracted/` (36 files).
5. **Non-functional**: timing (<5 s), byte determinism, static send-mail scan, fake-client runtime assertion, fuzz, fake-date runs, network-disabled run, CRLF/Windows parity, privacy log check.
6. **Cross-module scenarios**: TS-X01-X10.
7. **Hygiene checks**: random-order/parallel run, sample checksum before/after, lint for explicit today and test-name ids, mutation sanity, 20x flakiness run.
8. **Manual smoke checklist** documented for the real Gmail connector.

## 5. Test strategy

- Test pyramid: unit (module suites) -> integration (ingest/store/list/cli) -> acceptance (13 criteria) -> contract (followup fake client).
- CI order: lint/static checks -> unit -> integration -> acceptance -> non-functional.

## 6. Risks

- Flaky timing assertions: generous 5 s limit, single measure.
- Golden files hiding regressions: require human review in diffs.
- Environment differences (Windows vs Linux): run suite on both, with CRLF checkout fixtures.

## 7. Definition of done

All P1 cases in tests/test-cases.md pass; traceability script reports no gaps; flakiness run green; manual smoke checklist completed once.
