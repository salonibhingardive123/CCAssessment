# Tasks: store

Plan: store/plan.md. Spec: store/spec.md. Tests: store/test-cases.md.

## A. Design decisions

- [ ] **ST-T01** Record decisions in plan section 3: format, default path, identity encoding (base name), id format, alias map, zero-byte rule, schema version policy, concurrency, temp file handling. (ST-U09, F03-F05, F10, F12, F15, F16, I03)

## B. Model and persistence

- [ ] **ST-T02** Define Occurrence, Item, store state (items, occurrences, aliases, id counter, overrides, known names, schema_version).
- [ ] **ST-T03** Deterministic serialiser (stable key and item order, LF, UTF-8) and loader. (ST-F08, F13, F14)
- [ ] **ST-T04** Load behaviour: missing -> empty; corrupt/zero-byte/newer schema -> typed error with path, file untouched. (ST-F01-F05)
- [ ] **ST-T05** Atomic save: temp file in same dir, flush, atomic replace, cleanup on failure, ignore stale temps; skip write when state unchanged. (ST-F06, F09, F16, F17, U11)
- [ ] **ST-T06** `--data` handling: nested dir creation, directory/unwritable path errors. (ST-F10, F11)
- [ ] **ST-T07** Run-level transaction wrapper: operate in memory, commit once, abort leaves bytes identical. (ST-F07)
- [ ] **ST-T08** Optional lock/concurrency behaviour, documented. (ST-F15)

## C. Identity, ids, upsert

- [ ] **ST-T09** Identity key with collision-safe encoding using `dedupe.normalise`. (ST-U05, U08, U09)
- [ ] **ST-T10** Id generator: sequential, zero-padded, grows past 9999, persisted counter, never recycled, deterministic order. (ST-I01-I05)
- [ ] **ST-T11** `upsert_occurrences`: new/unchanged/updated/reappeared counts; in-batch de-dup; null meeting dates; long/unicode text. (ST-U01-U07, U10, U15, U16)
- [ ] **ST-T12** `[x]` on first sight creates done (via checked); `[x]` on command-done keeps command. (ST-U13, U14)
- [ ] **ST-T13** Reword/vanish/return behaviours (new identity, old retained, same id on return). (ST-U04, M05)

## D. Reads

- [ ] **ST-T14** `get/all/find` with strict case-insensitive id parsing, malformed -> not found, alias resolution, deterministic order. (ST-G01-G07)

## E. Status and owner operations

- [ ] **ST-T15** `mark_done` with typed results (done, already done command/checked, not found); no code path to reopen. (ST-D01-D09)
- [ ] **ST-T16** Status precedence integration with `dedupe` (command > sticky > latest date > tie done). (ST-P01-P05, U12)
- [ ] **ST-T17** `set_owner` override persisted by identity, wins over ingest resolution, unknown id error. (ST-O01-O04)
- [ ] **ST-T18** `rebuild_groups`: idempotent, keeps ids, merge after assign with alias and done-merge. (ST-M01-M04, O05, O06)
- [ ] **ST-T19** Known-names registry: register, dedupe, persist, sorted. (ST-K01, OW-K01-K05)

## F. Tests

- [ ] **ST-T20** Byte-comparison test helper and fresh-temp-store fixture.
- [ ] **ST-T21** Tests for sections 1-6 (P1 first).
- [ ] **ST-T22** Persistence and fault-injection tests (section 7), incl. Windows rename semantics.
- [ ] **ST-T23** Id tests (section 8) and registry/privacy tests (section 9), including no-network static check. (ST-K02)
- [ ] **ST-T24** Property test: no operation sequence produces done -> open. (ST-D08)
- [ ] **ST-T25** Acceptance: re-ingest bytes identical; done survives `[ ]`; assign survives; bad `done` unchanged; two Priyas separate. (spec section 9)

## G. Done when

- [ ] All P1 green on Windows and POSIX; failure paths leave file byte-identical; decisions documented.
