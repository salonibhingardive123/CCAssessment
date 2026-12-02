# Tasks: list

Plan: list/plan.md. Spec: list/spec.md. Tests: list/test-cases.md.

Depends on: store (reads), clock (today), owners (filter helpers).

## A. Design decisions

- [ ] **LS-T01** Record decisions in plan section 3: status case, repeated flags, empty owner, grouping format, verbose, truncation, wide chars, done ordering, flag display. (LS-F04, F11, W08, P06, P10-P12, S04)

## B. Core logic

- [ ] **LS-T02** Overdue computation at query time (open, dated, strictly before today); never persisted. (LS-O01-O09)
- [ ] **LS-T03** Status filter (`open` includes overdue, `done`, `overdue`). (LS-F01-F05)
- [ ] **LS-T04** `--due-before` filter (strict, excludes undated/unparseable, ISO validation via shared parser). (LS-F06-F09)
- [ ] **LS-T05** Owner filter using `owners.matches_owner_filter` and all five modes with messages. (LS-W01-W11)
- [ ] **LS-T06** AND-combination of filters and no-filter default. (LS-F10, F12, F13)
- [ ] **LS-T07** Deterministic sort (overdue by due, open by due with undated last, done; numeric id tie-break), also within groups. (LS-S01-S05)

## C. Rendering

- [ ] **LS-T08** Fixed-width table renderer: columns, truncation with ellipsis at width 100, never cut ID/STATUS, control-char sanitising, no ANSI. (LS-P01, P10-P14)
- [ ] **LS-T09** Cell formatting: owner display variants, due display with original phrase and low-confidence marker, status tags, source with `+N more`. (LS-P02-P05)
- [ ] **LS-T10** Inline flags (possible duplicate of id, unresolved owner, low-confidence date, weekday conflict). (LS-P07)
- [ ] **LS-T11** Summary line, override header note, grouped output for first-name queries, `--verbose` detail. (LS-P06, P08, P09, W03, W10)
- [ ] **LS-T12** Empty/edge messages ("No items match.", "No items. Run ... first.", missing store). (LS-E01-E05)
- [ ] **LS-T13** `done` presentation messages (open->done, already done via command/checked). (LS-X01-X04)
- [ ] **LS-T14** stdout/stderr separation hooks for cli, broken-pipe tolerance. (LS-P15, E07)

## D. Tests

- [ ] **LS-T15** Overdue and filter tables (sections 1-2).
- [ ] **LS-T16** Owner tests (section 3) using Priya Nair/Shah and unresolved fixtures.
- [ ] **LS-T17** Output format tests and golden file for the sample (section 4, LS-P16).
- [ ] **LS-T18** Sorting tests (section 5) and read-only byte check (LS-E06) and `--today` change test (LS-O07).
- [ ] **LS-T19** Performance check with 1000 items. (LS-E04)
- [ ] **LS-T20** Acceptance checks from spec section 8; cross-check DT-U08 and CK-C01-C03.

## E. Done when

- [ ] All P1 green; golden output approved; list never writes to the store.
