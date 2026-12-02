# Module spec: report

Source: requirements.md FR-I10, FR-I11, 6.4, 6.5, 7.1, 7.5, NFR-2, NFR-4, acceptance 1.

## 1. Purpose

Turns the events collected during an ingest run into the readable report printed at the end of `ingest`. It formats only; it makes no decisions about parsing, dates or owners. Every skip and every uncertainty must be visible here, so the user can trust (and fix) what was ingested.

## 2. Input

An `IngestResult` from `ingest/`: counts plus a list of events `{ file, kind, detail }` (see `ingest/` section 6) and the run context (folder, today, whether an override is in use).

## 3. Report sections (FR-I10)

Fixed order; a section with no entries is shown as "none" so the user knows it was checked.

1. **Header:** folder, today (note if overridden), timestamp not included (NFR-4).
2. **Summary:** files found, processed, skipped, ignored; items found, new, unchanged, marked done on ingest; items skipped (look-alikes excluded).
3. **Files processed:** one line per file with item count.
4. **Skipped / malformed files:** file + reason. Reasons come from a fixed vocabulary: `empty file`, `not readable text (binary/garbage)`, `parse error: <message>`.
5. **Ignored files:** `ignored (not .md)` with file name (e.g. the `.txt` offsite draft).
6. **Salvaged notes:** files ingested without a header date/attendees (`untitled.md`) and what was missing; relative due dates left unresolved.
7. **Skipped items / look-alikes:** count and location of quoted, code-fenced and HTML-commented checkbox lines excluded (6.5), with file and line.
8. **Ambiguous owners:** each unresolved item: id, file, raw owner text, candidates, hint to run `assign`.
9. **Unassigned items:** id, raw owner (Everyone/TBD/…), task.
10. **Low-confidence dates:** meeting dates from filename, vague due phrases (`end of next week`), year-less dates, with the original text and the date chosen.
11. **Date conflicts:** weekday/date conflicts, header/filename mismatches.
12. **Possible duplicates:** pairs of ids with their tasks.
13. **Reappeared open after done (D14):** items kept done although a note listed them open again.
14. **Next steps:** short hints (e.g. "N unresolved owners: run `actiontrack assign <id> "<Full Name>"`").

## 4. Formatting rules

- Plain text, readable in a standard terminal (NFR-2): stable column widths, wrapping at 100 chars, no colour reliance.
- Every line that refers to an item shows its id and source file so the user can act (7.5).
- Deterministic ordering (NFR-4): sections in the fixed order above; entries sorted by file name then line.
- A re-run with no changes prints "No changes since last ingest." in the summary; informational sections (ambiguities, low confidence) still list persistent open issues so they are not forgotten, but are marked "(already known)" when unchanged (optional; if omitted, document).
- Long lists are not truncated by default; add `--quiet` later if needed.

## 5. Output contract

```
render_ingest_report(result) -> string
```

Pure function, no I/O. `cli/` prints it to stdout. Run-level fatal errors (folder missing) are not report content; they are errors printed to stderr by `cli/`.

## 6. Exit-status relation

A report that contains skipped files or flags still yields exit code 0: skipping is a normal, reported outcome (FR-I11). Only run-level failures are non-zero.

## 7. Acceptance checks

- Sample run lists: empty `2026-09-09-notes-final-v2.md`, garbage `scratch.md`, ignored `2026-09-19-offsite-draft.txt`, salvaged `untitled.md` (acceptance 1).
- Offsite note shows `Priya`/`Rahul` as ambiguous with candidates and `Everyone` as unassigned (acceptance 3).
- Quoted / fenced / commented lines appear under skipped look-alikes (acceptance 2).
- Same input and today → byte-identical report.

## 8. Out of scope

HTML/JSON report formats (possible later), emailing the report, persistent report history.
