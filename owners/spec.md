# Module spec: owners

Source: requirements.md 5.2 (FR-O1–O6), FR-U4, FR-L5, D1 (stakeholder decision 1), D4, D5, D7, 6.3.

## 1. Purpose

Decides who an item belongs to. Classifies every raw owner string as **resolved** (a full name), **unresolved** (ambiguous first name) or **unassigned** (group/placeholder/none), and implements the `assign` correction. Guarantees that people sharing a first name are never conflated.

## 2. Data

```
OwnerState = resolved | unresolved | unassigned
Owner {
  raw_text:   string | null      # always kept (FR-O4)
  state:      OwnerState
  full_name:  string | null      # only when resolved
  first_name: string | null      # for unresolved display, e.g. "Priya (unresolved)"
  candidates: string[]           # full names that could match (unresolved only)
  source:     attendee | initial | global | assign
}
```

## 3. Resolution algorithm (FR-O2, O3)

Inputs: raw owner text, the note's attendee list, the global known-names set (all attendees across all notes, collected by `ingest/` pass 1).

1. **Normalise** raw text: strip `@`, trailing punctuation and `(...)`, collapse whitespace, casefold for comparison. Extract `first` and optional `cue` (an initial like `N.` or a surname/surname-prefix).
2. **Unassigned check** (FR-O4): empty/`null`, or one of `everyone`, `team`, `all`, `someone`, `tbd`, `anyone`, `n/a` (list is configurable constant) → `unassigned`; keep raw text. Never emailed (D4).
3. **Attendee match** (a): attendees whose first name equals `first`. Exactly one → resolved (`source = attendee`).
4. **Cue match** (b): if several match, filter by cue (initial = first letter of surname; surname text = prefix of surname). Exactly one remains → resolved (`source = initial`).
5. **Global fallback** (FR-O3): if the note has no attendee list (`attendees_present = false`) or no attendee matched, repeat steps 3–4 against the global set. A single global person (e.g. only one "Anita" anywhere) → resolved (`source = global`).
6. **Otherwise unresolved** (c): `state = unresolved`, `candidates` = the matching full names (may be empty if the name is unknown anywhere). Ingest never prompts (D1).

A raw owner that already contains a full name (`Priya Nair`) is matched by exact full-name equality against attendees/global set before first-name logic.

### Edge rules

- Matching is case- and accent-insensitive; comparison form never replaces the stored display name.
- A first name matching nobody (not in attendees, not in global set) → unresolved with empty candidates; reported so the user can `assign`.
- Hyphenated or multi-part first names are compared as a whole token.
- Two items for different people with the same first name must stay distinct (FR-O6, FR-U4): resolved full name is the identity, never first name alone.

## 4. `assign` (FR-O5, D7)

`assign(id, full_name)`:

- Item must exist; unknown id → error, no change.
- Allowed on unresolved and unassigned items. On an already-resolved item: allowed only as an explicit correction and echoed in output (design decision; default: allowed, prints old → new).
- `full_name` is normalised (trim, collapse whitespace). It is stored verbatim as the display name. If it matches a known person case/accent-insensitively, use the known spelling; if unknown, accept it but warn that no email can be derived reliably.
- Sets `state = resolved`, `source = assign`, keeps `raw_text`.
- The override is persisted by `store/` against the D13 identity and wins over any later ingest-time resolution, so a re-ingest never reverts it or creates a duplicate.

## 5. Query helpers (for `list/` and `followup/`)

- `matches_owner_filter(owner, query)`: full-name query matches resolved owners exactly (case/accent-insensitive); first-name query matches all resolved owners with that first name **and** unresolved items with that first name; `unassigned` matches unassigned items. Returns which kind of match so `list/` can state it (FR-L5).
- `candidates_for_first_name(first)`: all known full names with that first name (used by `followup` fail-closed message, D5).

## 6. Known-names registry

Built from attendee lists during ingest: set of full names. Sample contains Priya Nair, Priya Shah, Rahul Mehta, Rahul Verma. Stored in `store/` so later commands (`followup`, `assign`) can use it without re-reading notes.

## 7. Acceptance checks

- Standup with only Priya Shah attending: "Priya" → Priya Shah. 09-30 offsite (both Priyas): "Priya" → unresolved with candidates both; "Priya N." → Priya Nair (acceptance 3, 7).
- `Everyone` / `TBD` / `Someone` / `Team` → unassigned, raw text kept.
- Note without attendees (`2026-09-23-standup.md`) → global fallback; still ambiguous names stay unresolved.
- `assign <id> "Priya Nair"` persists across re-ingest (acceptance 8).
- Unknown id → error, no change.

## 8. Out of scope

Fuzzy/phonetic matching, nickname tables, directory lookups, email derivation (belongs to `followup/`).
