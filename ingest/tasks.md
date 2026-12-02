# Tasks: ingest

Plan: ingest/plan.md. Spec: ingest/spec.md. Tests: ingest/test-cases.md.

Depends on: parser, dates, owners, dedupe, store, clock (see plan section 2).

## A. Design decisions

- [ ] **IN-T01** Record decisions in plan section 3: recursion, hidden files, sort order, decoding, size limit, identity by base name, registry union, symlinks, locked files. (IN-D04-D06, D12, D13, D15, F04, F06, F08, R10, R12, T06)

## B. Contracts

- [ ] **IN-T02** Define `IngestResult` and event type list (shared with `report/`): kinds from spec section 6; event shape `{file, kind, detail}` plus line where applicable.
- [ ] **IN-T03** Define run context (today, store handle, folder) and error types (run-level vs per-file).

## C. Discovery and reading

- [ ] **IN-T04** Folder validation: missing, not a directory, unreadable -> run error exit 1, store untouched. (IN-D08-D10, X04)
- [ ] **IN-T05** Directory listing, ordinal sort, `.md` case-insensitive filter, `file_ignored` for others and subdirectories, path handling (spaces, unicode, relative). (IN-D01-D07, D11-D14)
- [ ] **IN-T06** File reading: empty/whitespace -> skipped(empty); NUL/invalid UTF-8/UTF-16/too large -> skipped(not readable); BOM, CRLF ok; locked files skipped. (IN-F01-F08, D15)
- [ ] **IN-T07** Per-file containment wrapper turning any exception into `skipped: parse error: <msg>`. (IN-X01, X02, X08)

## D. Two-pass pipeline

- [ ] **IN-T08** Pass 1: parse all readable files, collect attendees only from successfully parsed notes. (IN-T01-T04, F10)
- [ ] **IN-T09** Known-names registry update (store registry union). (IN-T03, T06)
- [ ] **IN-T10** Pass 2: meeting date resolution + mismatch/low-confidence events; salvage of unknown-date notes. (IN-P01-P04)
- [ ] **IN-T11** Owner resolution per item with ambiguous/unassigned events. (IN-P07, P08, T05)
- [ ] **IN-T12** Due resolution with low-confidence, conflict, unparseable events; undated items never overdue. (IN-P05, P06, P13)
- [ ] **IN-T13** Build occurrences with D13 identity inputs and `[x]` status; look-alike `item_skipped` events with file and line. (IN-P09-P11)
- [ ] **IN-T14** Upsert into in-memory store, then rebuild groups and possible duplicates after all files; emit duplicate and reappeared events. (IN-U01-U03, R02, R08)
- [ ] **IN-T15** Single atomic commit at the end; skip write if no changes; "no changes" detection. (IN-R01, X03)
- [ ] **IN-T16** Deterministic event sorting (file, then line) and stable result assembly. (IN-P12, N02)

## E. Re-run behaviour

- [ ] **IN-T17** Verify and document: unchanged re-ingest, done retained, assign retained, reword = new occurrence, added/removed notes, tick/untick, header date change. (IN-R01-R12)

## F. Tests

- [ ] **IN-T18** Integration test harness: temp folder builder, temp store, fixed today, fault-injection hooks.
- [ ] **IN-T19** Tests for discovery, read/empty/binary (IN-D, IN-F).
- [ ] **IN-T20** Tests for pipeline correctness and two-pass (IN-P, IN-T).
- [ ] **IN-T21** Tests for re-run safety and dedupe integration (IN-R, IN-U).
- [ ] **IN-T22** Fault-injection tests for failure handling and atomicity (IN-X01-X08).
- [ ] **IN-T23** Performance and determinism tests (IN-N01-N04); sample-folder acceptance (spec section 9).
- [ ] **IN-T24** Confirm ingest never prompts and never opens network connections. (IN-X07, N03)

## G. Done when

- [ ] All P1 green; sample run matches acceptance 1-4, 8; parser exception injection verified; decisions documented.
