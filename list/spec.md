# Module spec: list

Source: requirements.md 5.5 (FR-L1–L6), 5.6 (FR-X1–X3 for `done` output), FR-O6, FR-D5, 7.5, NFR-2, NFR-4.

## 1. Purpose

Read-only querying and display of items: filtering, overdue calculation, sorting, and plain-terminal rendering. Also the home of the `done` presentation logic (the state change itself is in `store/`).

## 2. Inputs

- Store items, `today` (from `clock/`), filters: `--owner`, `--status`, `--due-before`. Filters combine with AND (FR-L2).

## 3. Overdue (FR-L3)

`overdue = status is open AND due.date is not null AND due.date < today`

- Strictly before today: due today is not overdue.
- Done items never overdue. Undated items (including unresolvable phrases) never overdue.
- Computed at query time, never stored.

## 4. Filters

### `--status open|done|overdue`

- `open`: status open (overdue items are open too, so they are included).
- `done`: status done.
- `overdue`: per section 3.
- Invalid value → usage error (handled by `cli/`).

### `--due-before <date>`

Items with a resolved due date strictly before the given date. Undated items are excluded (they have nothing to compare). Date format ISO; invalid → usage error.

### `--owner <name>` (FR-L5, FR-L6, FR-O6)

| Query | Matches | Message |
|---|---|---|
| Full name (`"Priya Nair"`) | resolved items of exactly that person (case/accent-insensitive) | "N items for Priya Nair" |
| First name (`Priya`) | resolved items of **every** person with that first name, **plus** unresolved "Priya" items | states that the query matched Priya Nair, Priya Shah and K unresolved items, and groups output by person so they are never merged under one heading |
| `unassigned` | items whose owner is unassigned (Everyone, Team, Someone, TBD, none) | lists with original owner text |
| `unresolved` | items with unresolved owners, showing candidates | points to `assign` |
| Unknown name | no match | "no items for X" with exit 0 |

Matching logic lives in `owners/` (`matches_owner_filter`).

## 5. Output (FR-L1, FR-L4, 7.5)

Default columns: `ID  OWNER  TASK  DUE  STATUS  SOURCE`.

- OWNER: full name; `Priya (unresolved)`; `unassigned (Everyone)` showing original text.
- DUE: ISO date plus the original phrase when different, with a `~` or `(low confidence)` marker for low-confidence dates; `-` or "no due date" when undated.
- STATUS: `open`, `done`, or `OVERDUE` (a visible tag, not colour-only, FR-L4).
- SOURCE: file name of the latest occurrence; if merged, `+N more` with the full list in a detail view (`--verbose` optional).
- Flags shown inline or in a trailing column: `possible duplicate of <id>`, `unresolved owner`, `low-confidence date`, `weekday/date conflict`.
- A summary line: counts total / open / overdue / done / filtered.
- Header notes the `today` value when it was overridden.

### Sorting (NFR-4)

Deterministic: overdue first by due date ascending, then open by due date ascending (undated last), then done; ties by id. Within owner groups when grouped.

### Plain terminal (NFR-2)

Fixed-width columns truncated with an ellipsis at a sensible width (default 100), no colour dependency, no unicode requirement beyond basic text.

## 6. `done <id>` presentation (FR-X1–X3)

The store performs the change; `list/` supplies the message: "Marked A-0007 done: <task> (was open)". Already done: "A-0007 is already done (<via>)", exit 0. Unknown id is handled as an error by `cli/`.

## 7. Empty and edge results

- No items match → "No items match." exit 0.
- Empty store → "No items. Run `actiontrack ingest <folder>` first."

## 8. Acceptance checks

- With today fixed, `list --status overdue` returns only open, dated, past-due items (acceptance 5).
- `--owner Priya` shows both Priyas separated plus unresolved Priya items, and says so (acceptance 7).
- `--owner unassigned` lists "Everyone to review the prototype" etc. (acceptance 13 supports `followup`).
- Combined `--owner Sam --status open --due-before 2026-10-01` applies all three (AND).
- Done items and undated items never appear under `--status overdue`.

## 9. Out of scope

Editing from list, interactive paging, colours, export formats (JSON/CSV may be added later), full-text search.
