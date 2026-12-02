# Test cases: list

Source: list/spec.md. Fixed `today = 2026-10-05`.

## 1. Overdue definition

| ID | Case | Expected | Pri |
|---|---|---|---|
| LS-O01 | open, due 2026-10-04 | OVERDUE | P1 |
| LS-O02 | open, due 2026-10-05 (today) | not overdue | P1 |
| LS-O03 | open, due 2026-10-06 | not overdue | P1 |
| LS-O04 | done, due in the past | never overdue | P1 |
| LS-O05 | open, undated (no due text) | never overdue | P1 |
| LS-O06 | open, unparseable due (`soon`) | never overdue, still flagged | P1 |
| LS-O07 | Overdue is computed at query time: same store, `--today` changed | status changes, store bytes unchanged | P1 |
| LS-O08 | Month/year boundary (due 2026-09-30, today 2026-10-01; due 2025-12-31, today 2026-01-01) | overdue | P2 |
| LS-O09 | Low-confidence due date in past | overdue, with low-confidence marker | P2 |

## 2. Filters

| ID | Case | Expected | Pri |
|---|---|---|---|
| LS-F01 | `--status open` | open incl. overdue | P1 |
| LS-F02 | `--status done` | done only | P1 |
| LS-F03 | `--status overdue` | only open, dated, past-due | P1 |
| LS-F04 | `--status` case (`OPEN`) | accepted or usage error; documented | P2 |
| LS-F05 | `--status foo` | exit 2 usage | P1 |
| LS-F06 | `--due-before 2026-10-01` | strictly before; due on 10-01 excluded | P1 |
| LS-F07 | `--due-before` excludes undated and unparseable | yes | P1 |
| LS-F08 | `--due-before` invalid (`10/01/2026`, `2026-02-30`) | exit 2 | P1 |
| LS-F09 | `--due-before` includes done items unless status filter | yes | P2 |
| LS-F10 | Combined `--owner Sam --status open --due-before 2026-10-01` | AND of all three | P1 |
| LS-F11 | Repeated flags (`--owner A --owner B`) | usage error or last wins; documented | P2 |
| LS-F12 | `--status overdue --due-before <earlier than today>` | intersection | P2 |
| LS-F13 | No filters | all items | P1 |

## 3. `--owner`

| ID | Case | Expected | Pri |
|---|---|---|---|
| LS-W01 | `"Priya Nair"` | only resolved Priya Nair items; "N items for Priya Nair" | P1 |
| LS-W02 | `"priya nair"`, accent variants | same | P1 |
| LS-W03 | `Priya` | both Priyas + unresolved Priya; message states counts; grouped by person with separate headings | P1 |
| LS-W04 | `Priya` where only one Priya exists, no unresolved | simple output | P2 |
| LS-W05 | `unassigned` | Everyone/Team/Someone/TBD/none items with original owner text | P1 |
| LS-W06 | `unresolved` | unresolved items with candidates and `assign` hint | P1 |
| LS-W07 | Unknown name | "no items for X", exit 0 | P1 |
| LS-W08 | Empty string `--owner ""` | usage error or no match; documented | P2 |
| LS-W09 | Partial name `Pri` | no match | P1 |
| LS-W10 | Same-first-name people never merged under one heading | yes | P1 |
| LS-W11 | Owner name with regex/shell special characters (`.*`, `O'Brien`) | literal handling; no crash | P2 |

## 4. Output format

| ID | Case | Expected | Pri |
|---|---|---|---|
| LS-P01 | Columns `ID OWNER TASK DUE STATUS SOURCE` | present | P1 |
| LS-P02 | Owner display: resolved `Priya Nair`; unresolved `Priya (unresolved)`; unassigned `unassigned (Everyone)` | yes | P1 |
| LS-P03 | Due: ISO date; phrase shown when different; marker `~`/`(low confidence)`; undated `-` | yes | P1 |
| LS-P04 | Status `open` / `done` / `OVERDUE` tag (no colour needed) | yes | P1 |
| LS-P05 | Source: latest occurrence file; merged shows `+N more` | yes | P1 |
| LS-P06 | `--verbose` (if implemented) lists all sources | yes | P2 |
| LS-P07 | Flags inline: possible duplicate of id, unresolved owner, low-confidence date, weekday conflict | each shown | P1 |
| LS-P08 | Summary line: total / open / overdue / done / filtered | counts correct | P1 |
| LS-P09 | Header notes `today` only when overridden | yes | P1 |
| LS-P10 | Long task truncated with ellipsis at width 100; line never exceeds width | yes | P1 |
| LS-P11 | Truncation never cuts the ID or STATUS (key) columns | yes | P1 |
| LS-P12 | Unicode/accented names and tasks align acceptably; no crash with emoji/CJK | yes | P2 |
| LS-P13 | Output has no ANSI colour escape codes | none | P1 |
| LS-P14 | Task with newline/tab/control chars | sanitised on one row | P2 |
| LS-P15 | Output to stdout; errors to stderr | yes | P1 |
| LS-P16 | Golden-file comparison of full list for sample | matches | P1 |

## 5. Sorting

| ID | Case | Expected | Pri |
|---|---|---|---|
| LS-S01 | Order: overdue by due asc → open by due asc (undated last) → done; ties by id | yes | P1 |
| LS-S02 | Tie on due date and status | id ascending (numeric, `A-0010` after `A-0009`) | P1 |
| LS-S03 | Within owner groups the same ordering | yes | P1 |
| LS-S04 | Done items ordering among themselves | defined, deterministic | P2 |
| LS-S05 | Two runs identical output | byte-identical | P1 |

## 6. `done` presentation

| ID | Case | Expected | Pri |
|---|---|---|---|
| LS-X01 | done open item | "Marked A-0007 done: <task> (was open)" | P1 |
| LS-X02 | Already done via command | "A-0007 is already done (command)", exit 0 | P1 |
| LS-X03 | Already done via checkbox | "(checked)" | P1 |
| LS-X04 | Long/odd task text in message | no crash | P2 |

## 7. Empty / edge

| ID | Case | Expected | Pri |
|---|---|---|---|
| LS-E01 | Filters match nothing | "No items match." exit 0 | P1 |
| LS-E02 | Empty store | "No items. Run `actiontrack ingest <folder>` first." exit 0 | P1 |
| LS-E03 | Missing store file | treated as empty | P1 |
| LS-E04 | Store with 1000 items | completes quickly | P2 |
| LS-E05 | Done-only store with `--status overdue` | "No items match." | P2 |
| LS-E06 | list is read-only: store bytes identical before/after | yes | P1 |
| LS-E07 | Piped output (`| head`) closing early | no stack trace (broken pipe handled) | P2 |

## 8. Acceptance

- With today fixed, `--status overdue` returns only open, dated, past-due items.
- `--owner Priya` shows both Priyas separated plus unresolved, and says so.
- `--owner unassigned` lists "Everyone to review the prototype".
- Done and undated items never under `--status overdue`.
