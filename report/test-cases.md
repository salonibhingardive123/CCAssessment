# Test cases: report

Source: report/spec.md. `render_ingest_report(result)` is pure: tests feed hand-built `IngestResult` objects.

## 1. Structure

| ID | Case | Expected | Pri |
|---|---|---|---|
| RP-S01 | All 14 sections present in fixed order | order: Header, Summary, Files processed, Skipped, Ignored, Salvaged, Look-alikes, Ambiguous, Unassigned, Low-confidence, Conflicts, Possible duplicates, Reappeared, Next steps | P1 |
| RP-S02 | Empty section | shown with heading and "none" | P1 |
| RP-S03 | Empty `IngestResult` (0 files) | all sections "none"; no crash | P1 |
| RP-S04 | Header: folder, today; "(override)" note only when overridden | yes | P1 |
| RP-S05 | Header has no timestamp | yes | P1 |
| RP-S06 | Summary: files found/processed/skipped/ignored; items found/new/unchanged/done on ingest; look-alikes skipped | numbers consistent with event lists | P1 |
| RP-S07 | Summary arithmetic: found = processed + skipped + ignored | holds | P1 |

## 2. Section content

| ID | Case | Expected | Pri |
|---|---|---|---|
| RP-C01 | Files processed: one line per file with item count (0 shown) | yes | P1 |
| RP-C02 | Skipped reasons use fixed vocabulary: `empty file`, `not readable text (binary/garbage)`, `parse error: <message>` | exact strings | P1 |
| RP-C03 | Parse error message containing newlines / very long text | single line, truncated safely | P2 |
| RP-C04 | Ignored: `ignored (not .md)` with filename | yes | P1 |
| RP-C05 | Salvaged: `untitled.md` with what was missing (date, attendees); relative dues unresolved | yes | P1 |
| RP-C06 | Look-alikes: count + file + line for quoted, fenced, commented | yes | P1 |
| RP-C07 | Ambiguous owners: id, file, raw text, candidates, `assign` hint | yes | P1 |
| RP-C08 | Ambiguous with no candidates (`Zed`) | shows "no known candidates" | P2 |
| RP-C09 | Unassigned: id, raw owner, task | yes | P1 |
| RP-C10 | Low-confidence: filename meeting dates, vague due phrases, year-less; show original text and chosen date | yes | P1 |
| RP-C11 | Conflicts: weekday/date; header/filename mismatch with both values | yes | P1 |
| RP-C12 | Possible duplicates: id pairs with task text | yes | P1 |
| RP-C13 | Reappeared open after done | listed | P1 |
| RP-C14 | Next steps: `N unresolved owners: run actiontrack assign <id> "<Full Name>"` only when N>0 | yes | P1 |
| RP-C15 | Offsite note: Priya/Rahul ambiguous with candidates, Everyone unassigned | yes | P1 |

## 3. Formatting

| ID | Case | Expected | Pri |
|---|---|---|---|
| RP-F01 | Lines wrap at ≤100 chars | check every line | P1 |
| RP-F02 | Very long filename / task / candidate list | wrapped, nothing lost, no truncation | P1 |
| RP-F03 | No ANSI colour | none | P1 |
| RP-F04 | Every item line shows id and source file | yes | P1 |
| RP-F05 | Entries sorted by file name then line | shuffled input → same output | P1 |
| RP-F06 | Unicode names/filenames render intact | yes | P2 |
| RP-F07 | Filenames with spaces/special characters | shown verbatim, unambiguous | P2 |
| RP-F08 | Large result (1000 events) | complete, not truncated | P2 |
| RP-F09 | Plain text; LF line endings; trailing newline policy fixed | consistent | P2 |

## 4. Re-run / determinism

| ID | Case | Expected | Pri |
|---|---|---|---|
| RP-D01 | Same input → byte-identical output | yes | P1 |
| RP-D02 | Re-run with no changes | summary "No changes since last ingest." | P1 |
| RP-D03 | Re-run: persistent issues (ambiguities, low confidence) still listed; optionally `(already known)` | listed; marker per documented decision | P1 |
| RP-D04 | Report pure: no I/O, no clock | verify by running with I/O mocked to throw | P1 |
| RP-D05 | Report with new + unchanged items mixed | counts right | P2 |

## 5. Exit status relation

| ID | Case | Expected | Pri |
|---|---|---|---|
| RP-X01 | Report with skipped files and flags | CLI exit code 0 | P1 |
| RP-X02 | Run-level failure (missing folder) | no report body; error on stderr by cli; exit 1 | P1 |

## 6. Acceptance

- Sample run lists empty `2026-09-09-notes-final-v2.md`, garbage `scratch.md`, ignored `2026-09-19-offsite-draft.txt`, salvaged `untitled.md`.
- Quoted/fenced/commented lines under look-alikes.
- Golden report text diff-comparable.
