# Module spec: ingest

Source: requirements.md FR-I1, I8–I11, FR-D6, FR-U3, D13, D14, 6.4, 7.1, 7.4, NFR-1, NFR-4.

## 1. Purpose

Orchestrates one `ingest <folder>` run: discover files, call the parser per file, resolve meeting date, owners and due dates, hand occurrences to the store, and collect every notable event for the report. It owns the "never crash, always report" guarantee.

## 2. Inputs / outputs

- Input: folder path, run context (today, store).
- Output: an `IngestResult` for `report/` (counts and event lists, see section 6) and updated store contents.

## 3. Pipeline (per file)

1. **Discover**: list directory entries (non-recursive unless design decides otherwise; sample is flat). Sort by filename for deterministic order (NFR-4).
2. **Filter** (FR-I1): `.md` (case-insensitive extension) files proceed. Any other file is recorded as `ignored (not .md)` and not read. Subdirectories are ignored silently or reported (design choice; document it).
3. **Read**: read as text. On unreadable/binary content (null bytes, undecodable, e.g. `scratch.md`) → `skipped: not readable text`. Empty or whitespace-only file (`2026-09-09-notes-final-v2.md`) → `skipped: empty`.
4. **Parse** (`parser/`): returns raw metadata (date text, attendees) and raw items. A parse failure inside one file is caught, recorded as `skipped: <reason>`, and the run continues (FR-I11, 7.1).
5. **Meeting date** (`dates/`): header date, else filename date (low-confidence), else unknown (FR-D6, D9). Header/filename mismatch is recorded as a flag.
6. **Owners** (`owners/`): resolve each raw owner using the note's attendees; fall back to the global known-names set (FR-O3).
7. **Due dates** (`dates/`): resolve each due phrase against the meeting date (FR-D1). Collect low-confidence flags.
8. **Upsert** (`store/`): submit occurrences keyed by D13 identity (source file + raw owner text + normalised task text).
9. **Dedupe flags** (`dedupe/`): after all files are upserted, compute exact merges and possible-duplicate flags across the whole store.

## 3a. Two-pass requirement

The global known-names set (FR-O3) needs attendees from all notes. Pass 1: parse every file and collect attendee names. Pass 2: resolve and upsert. A file with no attendee list (`2026-09-23-standup.md`) therefore benefits from names found in later-sorted files.

## 4. Re-run safety (FR-I9, 7.4)

- Re-ingesting an unchanged folder must produce zero new items and zero status changes. The report states "no changes".
- Items done via `done` or `[x]` are never reopened. If a later open copy of a done item is seen, keep it done and emit `reappeared open after done` (D14).
- Owner set by `assign` is retained: the occurrence is matched via D13 identity (raw owner text), so no new unresolved item is created.
- If a note's content changes between runs (task reworded) the changed line is a new occurrence (new identity); the old one is not deleted. Document this behaviour.

## 5. Status rules on ingest

- `[x]` / `[X]` → `done` (FR-I6); otherwise `open`.
- Status conflict between exact duplicates: a `done` command wins; else latest by meeting date; never reopen done (FR-U3, D14). Unknown meeting dates sort earliest.

## 6. Events recorded for the report

Each event carries `file`, `kind`, `detail`:

`processed`, `item_found`, `item_skipped` (with reason), `file_skipped` (empty / garbage / other), `file_ignored`, `ambiguous_owner`, `unassigned_owner`, `low_confidence_date` (due or meeting), `weekday_date_conflict`, `header_filename_mismatch`, `salvaged_unknown_meeting_date`, `possible_duplicate`, `reappeared_open_after_done`, `new_item`, `unchanged_item`.

## 7. Failure handling

- Folder missing / not a directory / unreadable → run-level error, exit 1, no store change.
- Per-file failures never abort the run. The store write is atomic at run level: either all upserts land or none (a crash mid-run must not leave a half-ingested store).

## 8. Performance and determinism

~40 notes complete in seconds (NFR-1): single pass per file, no network. Same folder + same today → identical store and report (NFR-4).

## 9. Acceptance checks

- Sample folder: no crash; report lists empty file, `scratch.md`, `.txt` ignored, `untitled.md` salvaged (acceptance 1).
- Second run: no new items, done items still done (acceptance 4).
- `assign` then re-ingest: no duplicate item (acceptance 8).
- A thrown exception in the parser for one file is reported and other files still ingest.

## 10. Out of scope

Editing notes, watching folders, recursive crawling (unless added as a documented decision), any network access.
