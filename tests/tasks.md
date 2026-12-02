# Tasks: tests

Plan: tests/plan.md. Spec: tests/spec.md. Tests: tests/test-cases.md.

## A. Design decisions

- [ ] **TS-T01** Record decisions in plan section 3: default today, directory layout, golden workflow, naming, traceability, fake client placement. (TS-H03, H04, H05, H07)

## B. Harness (do first)

- [ ] **TS-T02** Temp-dir/temp-store fixture giving a fresh store per test; supports random order and parallel runs. (TS-H01)
- [ ] **TS-T03** CLI runner returning stdout, stderr, exit code and store bytes; byte-compare helper.
- [ ] **TS-T04** Shared fake Gmail client recording calls; send/forward/reply fail the test if touched. (TS-NF04, FU-H05)
- [ ] **TS-T05** Fault-injection helpers (parser throw, dates throw, store commit throw, rename failure) and fake system date helper (2000/2030). (TS-NF07, ST-F06, IN-X01)
- [ ] **TS-T06** Copy-on-write helper so sample notes stay read-only; checksum check before and after the suite. (TS-H02)

## C. Fixtures and goldens

- [ ] **TS-T07** Build purpose-built fixture notes: header variants, YAML, each checkbox style, tables, quoted/fenced/commented, CRLF, BOM, empty, binary, no-header. (TS-H08)
- [ ] **TS-T08** Build the people fixture pair with two Priyas and two Rahuls (+ Anita Rao, Sam Lee). (TS-H08)
- [ ] **TS-T09** Create golden outputs (list and ingest report for the sample) and document the update workflow. (TS-H07, LS-P16, RP golden)

## D. Acceptance suite (requirements section 9)

- [ ] **TS-T10** TS-AC01 and AC02 (ingest sample, look-alikes).
- [ ] **TS-T11** TS-AC03 (09-30 offsite items, Everyone unassigned, Priya/Rahul unresolved).
- [ ] **TS-T12** TS-AC04 (re-ingest identical, done survives).
- [ ] **TS-T13** TS-AC05 (overdue with fixed today).
- [ ] **TS-T14** TS-AC06, AC07, AC09, AC10, AC13 (followup with fake client, same-first-name, ambiguous, collision, unassigned).
- [ ] **TS-T15** TS-AC08 (assign persistence and unknown id).
- [ ] **TS-T16** TS-AC11 and AC12 (date conventions, filename fallback).

## E. Non-functional suite

- [ ] **TS-T17** TS-NF01 timing (<5 s) and TS-NF02 determinism (store and report bytes).
- [ ] **TS-T18** TS-NF03 static scan for send/forward/reply names and TS-NF04 runtime assertion across all followup scenarios.
- [ ] **TS-T19** TS-NF05 and NF06 fuzz tests (parser, dates, owners).
- [ ] **TS-T20** TS-NF07 fake-date run, TS-NF08 network-disabled run, TS-NF09 Windows/Linux and CRLF parity, TS-NF10 privacy log check.

## F. Cross-module scenarios

- [ ] **TS-T21** TS-X01-X05 (assign-merge alias, reword after done, unknown-date item, accent spellings, early `--today`).
- [ ] **TS-T22** TS-X06-X10 (far-future today, crash then clean re-run, `--data` from other cwd, unresolved overdue, identical text across two folders).

## G. Hygiene and traceability

- [ ] **TS-T23** Lint: every test sets explicit today; test names carry requirement ids. (TS-H03, H04)
- [ ] **TS-T24** Traceability table generator and gap-failing script (requirement id -> tests). (TS-H05)
- [ ] **TS-T25** Failure-output readability check (input, expected, actual). (TS-H06)
- [ ] **TS-T26** Mutation sanity checks (overdue `<` to `<=`, Friday +7 to +0). (TS-H09)
- [ ] **TS-T27** Flakiness run: 20 consecutive green runs. (TS-H10)

## H. Manual

- [ ] **TS-T28** Execute the manual Gmail smoke checklist once and record results.

## I. Done when

- [ ] All P1 cases green; traceability script reports no gaps; flakiness run green; smoke test recorded.
