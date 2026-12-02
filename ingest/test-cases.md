# Test cases: ingest

Source: ingest/spec.md. Integration level: temp folder + temp store + fixed `--today 2026-10-05`.

## 1. Discovery and filtering

| ID | Case | Expected | Pri |
|---|---|---|---|
| IN-D01 | Folder with `.md` files | all processed in filename-sorted order | P1 |
| IN-D02 | Extension case `.MD`, `.Md` | processed | P1 |
| IN-D03 | `.txt`, `.docx`, `.md.bak`, `notes` (no ext) | `file_ignored` (not .md); not read | P1 |
| IN-D04 | `.md` as directory name (`archive.md/`) | not read as file; ignored/reported (documented) | P2 |
| IN-D05 | Subdirectories | ignored (silently or reported, documented); not recursed | P1 |
| IN-D06 | Hidden files `.hidden.md` | defined behaviour, documented | P2 |
| IN-D07 | Empty folder | run succeeds; report "files found: 0"; exit 0 | P1 |
| IN-D08 | Folder missing | run-level error exit 1, stderr, store unchanged | P1 |
| IN-D09 | Path is a file not a directory | exit 1 | P1 |
| IN-D10 | Unreadable folder (permissions) | exit 1 | P2 |
| IN-D11 | Path with spaces, unicode, trailing slash, relative path, `..` | works | P1 |
| IN-D12 | Filenames sorting deterministic (case, digits `10` vs `9`) | stable, locale-independent | P1 |
| IN-D13 | Symlink loop / symlinked files | no hang; documented | P2 |
| IN-D14 | Very large folder (1000 files) | completes, no crash | P2 |
| IN-D15 | Windows: file locked by another process | `skipped: <reason>`, run continues | P2 |

## 2. Read / empty / binary

| ID | Case | Expected | Pri |
|---|---|---|---|
| IN-F01 | 0-byte file | `skipped: empty` | P1 |
| IN-F02 | Whitespace/newline-only file | `skipped: empty` | P1 |
| IN-F03 | Binary (NUL bytes), `scratch.md` | `skipped: not readable text` | P1 |
| IN-F04 | Invalid UTF-8 sequences | skipped as not readable (or lossy decode, documented) | P1 |
| IN-F05 | UTF-8 with BOM | processed normally | P1 |
| IN-F06 | UTF-16 file | skipped not readable (or decoded; documented) | P2 |
| IN-F07 | CRLF file | processed | P1 |
| IN-F08 | Huge file (50 MB) | no crash/oom; documented limit or skipped | P2 |
| IN-F09 | Note with no items but valid header | processed with 0 items (not skipped) | P1 |
| IN-F10 | Skipped files do not contribute attendees/items | yes | P1 |

## 3. Pipeline correctness

| ID | Case | Expected | Pri |
|---|---|---|---|
| IN-P01 | Header date used | meeting exact | P1 |
| IN-P02 | No header date, filename date | low-confidence, flagged | P1 |
| IN-P03 | Header/filename mismatch | header wins; `header_filename_mismatch` event | P1 |
| IN-P04 | No header, no filename date (`untitled.md`) | `salvaged_unknown_meeting_date`; relative dues unresolved; items present | P1 |
| IN-P05 | Weekday conflict in due | event `weekday_date_conflict` | P1 |
| IN-P06 | Low-confidence due (end of next week) | `low_confidence_date` event with raw + chosen | P1 |
| IN-P07 | Ambiguous owner `Priya` | `ambiguous_owner` event with candidates | P1 |
| IN-P08 | `Everyone` | `unassigned_owner` event | P1 |
| IN-P09 | Item `[x]` on first sight | status done | P1 |
| IN-P10 | Per-file event `processed` with item count; `item_found` per item | yes | P1 |
| IN-P11 | Look-alike lines (quoted/fenced/commented) | `item_skipped` events with file and line | P1 |
| IN-P12 | Events sorted by file then line | deterministic | P1 |
| IN-P13 | Unknown due phrase `soon` | item undated and flagged `unparseable`; never overdue | P1 |
| IN-P14 | Note date in future relative to today | ingested fine | P2 |
| IN-P15 | Duplicate filenames differing only by case (Windows can't; Linux can) | both processed or documented | P2 |

## 4. Two-pass requirement

| ID | Case | Expected | Pri |
|---|---|---|---|
| IN-T01 | `2026-09-23-standup.md` (no attendees) sorted before a later note listing Anita Rao; owner `Anita` | resolved via global set | P1 |
| IN-T02 | Names only appear in a skipped/malformed file | not in global set | P1 |
| IN-T03 | Global names persisted for later commands | store registry updated | P1 |
| IN-T04 | Folder where the only attendee list comes from a later-sorted file | still resolves | P1 |
| IN-T05 | Ambiguous global name (2 Priyas) with no attendee list | stays unresolved | P1 |
| IN-T06 | Names from previous runs (registry) combined with new folder | known names from store also used (document) | P2 |

## 5. Re-run safety

| ID | Case | Expected | Pri |
|---|---|---|---|
| IN-R01 | Re-ingest unchanged folder | 0 new, 0 status changes, "No changes since last ingest.", store bytes identical | P1 |
| IN-R02 | `done` then re-ingest, note still `[ ]` | stays done; `reappeared_open_after_done` | P1 |
| IN-R03 | `assign` then re-ingest | no new unresolved item; owner kept | P1 |
| IN-R04 | Reword a task in a note then re-ingest | new item created; old kept; documented | P1 |
| IN-R05 | Add one new note | only its items new | P1 |
| IN-R06 | Remove a note | items remain (no delete) | P1 |
| IN-R07 | Tick `[x]` in a note, re-ingest | item becomes done | P1 |
| IN-R08 | Untick `[x]`→`[ ]` | stays done; reappeared event | P1 |
| IN-R09 | Change header date in note | occurrence updated, same id; dedupe recomputed | P2 |
| IN-R10 | Re-ingest from a different folder path with same filenames | same identity by file name (document: path vs basename) | P2 |
| IN-R11 | Ingest same folder twice with different `--today` | items same; report differs only where today matters | P2 |
| IN-R12 | Two folders ingested sequentially with overlapping file names | defined behaviour documented | P2 |

## 6. Dedupe integration

| ID | Case | Expected | Pri |
|---|---|---|---|
| IN-U01 | Sam's cloud budget across 3 notes | one item, three sources | P1 |
| IN-U02 | Possible duplicates flagged post-pass and reported | `possible_duplicate` events | P1 |
| IN-U03 | Dedupe runs only after all upserts (order independence) | yes | P1 |

## 7. Failure handling and atomicity

| ID | Case | Expected | Pri |
|---|---|---|---|
| IN-X01 | Parser throws for one file (fault injection) | `skipped: parse error: <msg>`; others ingest; exit 0 | P1 |
| IN-X02 | Dates/owners module throws for one file | same containment | P1 |
| IN-X03 | Crash/exception in store commit | store byte-identical (all or nothing) | P1 |
| IN-X04 | Run-level error (missing folder) | no store change | P1 |
| IN-X05 | Failure for every file | exit 0 with all skipped and reasons; store unchanged or empty | P2 |
| IN-X06 | Corrupt existing store | exit 1; not overwritten | P1 |
| IN-X07 | Ingest never prompts (stdin closed) | completes | P1 |
| IN-X08 | Stack trace never printed | one-line message | P1 |

## 8. Performance / determinism

| ID | Case | Expected | Pri |
|---|---|---|---|
| IN-N01 | 36-file sample < 5 s | pass | P1 |
| IN-N02 | Same folder + today twice (fresh stores) | identical store and report bytes | P1 |
| IN-N03 | No network access during ingest | none | P2 |
| IN-N04 | Copy folder to different location, ingest | identical ids and items | P2 |

## 9. Acceptance (sample folder)

- No crash; report lists empty `2026-09-09-notes-final-v2.md`, garbage `scratch.md`, ignored `2026-09-19-offsite-draft.txt`, salvaged `untitled.md`.
- Second run: no new items; done items still done.
- `assign` then re-ingest: no duplicate item.
- Injected parser exception for one file is reported; others ingest.
