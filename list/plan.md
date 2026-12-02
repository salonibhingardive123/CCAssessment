# Plan: list

Sources: list/spec.md, list/test-cases.md.

## 1. Goal

Read-only querying and rendering of items: overdue calculation, AND-combined filters, owner modes, deterministic sorting, plain-terminal output, plus `done` message text.

## 2. Dependencies and order

- Depends on: `store` (read API), `clock` (today), `owners` (`matches_owner_filter`, candidates), shared strict-date parser (from `clock`).
- Consumed by: `cli/`.
- Build after `store` read API and `owners` query helpers are stable.

## 3. Design decisions to fix

| Topic | Proposed decision | Cases |
|---|---|---|
| `--status` case | Case-insensitive accepted (`OPEN` ok) | LS-F04 |
| Repeated flags | Usage error (cli enforces) | LS-F11 |
| `--owner ""` | Usage error | LS-W08 |
| Grouped output | When query is a first name matching >1 person or unresolved: group headings per person, plus `Priya (unresolved)` group | LS-W03, W10 |
| Verbose view | `--verbose` implemented: lists all source files per item | LS-P06 |
| Truncation | Width 100; TASK column shrinks; ID/STATUS never cut | LS-P10, P11 |
| Wide chars | Width measured in code points; CJK may misalign, documented | LS-P12 |
| Done ordering | Among done: by id | LS-S04 |
| Flags display | Trailing `FLAGS` text after row or in a second indented line | LS-P07 |
| Header override note | Printed first line only when overridden | LS-P09 |

## 4. Approach

1. `compute_view(items, today)` adds `overdue` computed at query time (open and due.date < today).
2. Filter pipeline (AND): owner (via owners helper, returning match kind), status, due-before (strictly before, undated excluded).
3. Sort key: (rank: overdue=0, open=1, done=2; due date asc with undated last; numeric id) applied also within owner groups.
4. Renderer: fixed-width columns `ID OWNER TASK DUE STATUS SOURCE`; sanitise control chars; truncate with `...`; no ANSI; summary line (total/open/overdue/done/filtered); header override note; empty-state messages.
5. Owner messages: full name ("N items for X"), first name (counts of each person + unresolved), `unassigned` (original owner text), `unresolved` (candidates + assign hint), unknown ("no items for X").
6. `done` messages: "Marked A-0007 done: <task> (was open)", "A-0007 is already done (command|checked)".
7. Handle broken pipe gracefully (cli-level) and ensure read-only (no store write).

## 5. Test strategy

- Fixed today 2026-10-05; hand-built store fixtures + sample-derived golden file (LS-P16).
- Table tests for overdue boundaries, filter combos, owner modes, sorting (numeric id tie).
- Read-only byte check of store (LS-E06); `--today` change alters output but not store (LS-O07).
- Cross-check with `dates` (unparseable never overdue, DT-U08).

## 6. Risks

- Owner-mode grouping logic is the most intricate output; cover with golden outputs.
- Column width calculations with unicode; keep simple and documented.

## 7. Definition of done

All P1 cases pass; acceptance checks in spec section 8 verified; golden output for sample approved.
