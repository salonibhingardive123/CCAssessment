# Plan: ingest

Sources: ingest/spec.md, ingest/test-cases.md.

## 1. Goal

Orchestrate one `ingest <folder>` run: discover, filter, read, parse, resolve date/owners/dues, upsert, dedupe, and collect events for the report. Guarantee "never crash, always report" and all-or-nothing store commit.

## 2. Dependencies and order

- Depends on: `parser`, `dates`, `owners`, `store`, `dedupe`, `clock` (run context). Produces `IngestResult` for `report/`.
- Consumed by: `cli/`.
- Build after those modules exist (integration module); `report/` can be built in parallel against a hand-built `IngestResult`.

## 3. Design decisions to fix

| Topic | Proposed decision | Cases |
|---|---|---|
| Recursion | Not recursive; subdirectories ignored and reported once as `file_ignored` (directory) | IN-D04, D05 |
| Hidden files (`.x.md`) | Processed like others (extension is the only filter) | IN-D06 |
| Sorting | Ordinal (code point) sort of file names, locale-independent; `10` sorts before `9` | IN-D12 |
| Decoding | Strict UTF-8 (BOM ok); invalid bytes or NUL -> `not readable text`; UTF-16 treated as not readable | IN-F04, F06 |
| Size limit | Files over e.g. 10 MB skipped with `not readable text (too large)`; document | IN-F08 |
| Source file identity | Base name (path independent), same as store | IN-R10 |
| Registry from previous runs | Included in global known-names (store registry union new attendees) | IN-T06 |
| Overlapping names across two folders | Same base name = same identity; document | IN-R12 |
| Symlinks | Followed only for regular files; loops cannot occur (non-recursive) | IN-D13 |
| Locked/unreadable file | `skipped: <reason>` and continue | IN-D15 |

## 4. Approach

1. **Run-level checks**: folder exists, is a directory, readable; else run error (exit 1, no store change).
2. **Discover and filter**: list entries, sort, classify: `.md` (case-insensitive) -> candidate; other -> `file_ignored`; directories -> ignored.
3. **Pass 1**: read + decode each candidate; empty -> skipped(empty); undecodable -> skipped(not readable); parse inside try/catch -> skipped(parse error). Collect attendees from successfully parsed notes only (IN-T02, F10). Cache parse results.
4. **Known names**: union(store registry, pass-1 attendees) -> `register_names`.
5. **Pass 2** per file in order (each wrapped in containment so a failing dates/owners step skips only that file, IN-X02): meeting date -> owners -> due dates -> build occurrences -> events.
6. **Upsert** all occurrences into an in-memory store copy; **rebuild groups + possible duplicates** after all upserts (order independent, IN-U03).
7. **Commit once** at the end; any failure before commit leaves the file untouched.
8. **Events**: emit all kinds from spec section 6 with `{file, kind, detail}`; sort by file then line before returning; include look-alike skips from parser.
9. **Result**: counts (found/processed/skipped/ignored, items found/new/unchanged/done on ingest, look-alikes) + events + context; "no changes" flag when zero new items and zero status changes.

## 5. Test strategy

- Integration tests with a temp folder, temp store and fixed `--today 2026-10-05` (IN-D, F, P, T, R, U, X, N).
- Fault injection hooks (parser throw, dates throw, store commit throw) to verify containment and atomicity.
- Sample-folder acceptance (spec section 9) and timing check (< 5 s).
- Determinism: ingest twice into fresh stores, compare bytes of store and rendered report.

## 6. Risks

- Event completeness drift vs `report/`: define the event type list once and share.
- Two-pass subtleties (names from failed files, previous registry): cover with IN-T tests.
- Windows file locking and path handling: test on Windows explicitly.

## 7. Definition of done

All P1 cases pass; sample run reproduces acceptance 1-4 and 8; fault injection shows contained failures; decisions documented.
