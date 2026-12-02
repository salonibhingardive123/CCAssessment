# Module spec: store

Source: requirements.md FR-I8, FR-I9, FR-X1–X4, FR-O5, 7.4, 7.5, 7.8, D13, D14, NFR-4.

## 1. Purpose

Persists action items and registry data between commands, provides stable ids, enforces identity and sticky-done rules, and makes writes safe. It is the single source of truth; no other module writes files.

## 2. Data model

### Occurrence (one line in one note)

```
Occurrence {
  identity_key:  source_file + raw_owner_text + normalised_task_text     # D13
  source_file, meeting_date (or null), meeting_date_confidence, line
  raw_owner_text, task_text, due_raw, due_date, due_confidence, flags[]
  checked: bool
}
```

### Item (what users see)

```
Item {
  id:            string, short, stable, never reused (e.g. "A-0007")
  owner:         Owner                 # from owners/ (state, full_name, raw_text, candidates)
  task:          string                # latest occurrence's wording
  task_norm:     string
  due:           { raw, date, confidence }      # from the latest occurrence by meeting date
  status:        open | done
  done_via:      command | checked | null
  occurrences:   Occurrence[]          # every meeting it appeared in (FR-U1)
  flags:         string[]              # possible_duplicate, ambiguous_owner, low_confidence_date, ...
  owner_override: { full_name } | null # set by assign, persists (D13)
}
```

Store also keeps: **known names** registry (full names from attendees), **id counter**, **done overrides**, and a **schema version**.

## 3. Operations

| Operation | Behaviour |
|---|---|
| `upsert_occurrences(list)` | Insert new occurrences by identity key; update existing ones in place. Returns counts: new, unchanged, updated, reappeared-open-after-done. |
| `get(id)` / `all()` / `find(filter)` | Read access. Unknown id returns "not found" (caller decides the error). |
| `mark_done(id)` | Sets `status = done`, `done_via = command`. Already done → returns "already done", no change (FR-X3). Unknown id → not found. |
| `set_owner(id, full_name)` | Records `owner_override`; item becomes resolved (source = assign). Persists across ingest (FR-O5). |
| `register_names(names)` / `known_names()` | Known-names registry for `owners/`. |
| `rebuild_groups()` | Recompute merged items from occurrences (see section 4). |

## 4. Identity and merging

- **Occurrence identity (D13):** source file + raw owner text + normalised task text. Independent of the resolved owner, so `assign` never causes a re-ingest to create a new item.
- **Item grouping (FR-U1, with `dedupe/`):** occurrences with the same resolved owner and the same normalised task text merge into one item that lists all sources. Items keep their id when occurrences are added to the group. If a later `assign` makes two items mergeable, the lower id survives and the other id is kept as an alias that resolves to it (never reuse or silently drop an id).
- Normalised task text: casefold, collapse whitespace, strip trailing punctuation (shared helper used by `dedupe/`).

## 5. Status rules (FR-I9, FR-U3, D14)

1. `mark_done` always wins and is permanent (sticky).
2. `[x]` at ingest sets `done` unless the item already exists as done (no change).
3. A later open occurrence of a done item never reopens it; the store reports `reappeared_open_after_done`.
4. Among exact duplicates with conflicting status where no `done` command was used: latest meeting date decides; unknown meeting date counts as earliest.
5. Nothing in the store ever transitions done → open. (Reopen command is out of scope.)

## 6. Persistence

- Single local data file (format fixed at design time; human-inspectable preferred). Default location configurable via `--data`.
- **Atomic writes:** write to a temp file then rename, so a crash never corrupts the store.
- **Run-level atomicity:** `ingest` applies all changes in memory and commits once at the end; a failed command (non-zero exit) must leave the file byte-identical (FR-X2, FR-O5).
- **Deterministic serialisation:** stable key order and item order, so identical state yields identical bytes (NFR-4).
- Missing store file → treated as empty. Unreadable/corrupt store → error exit 1 with the path; never overwritten silently.
- Schema version stored; unknown newer version → refuse with clear message.

## 7. Ids

- Sequential, zero-padded, assigned at first sight; never recycled, even if an item vanishes from notes. Order of assignment follows deterministic ingest order (filename sort, line order).
- Ids must be easy to type; case-insensitive on input.

## 8. Privacy (7.6)

Stores names and the raw note text of tasks only on the local machine. No network access in this module.

## 9. Acceptance checks

- Re-ingest unchanged folder: store bytes identical (acceptance 4).
- `done` then re-ingest where note still has `[ ]`: item stays done and the reappear flag is recorded.
- `assign` then re-ingest: no new item, owner retained (acceptance 8).
- Failed `done <bad-id>`: file unchanged.
- Two Priyas' identical tasks stay separate items (FR-U4).

## 10. Out of scope

Multi-user sync, concurrent writers (a simple lock file is optional), history/audit log, reopen, delete.
