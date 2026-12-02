# Plan: report

Sources: report/spec.md, report/test-cases.md.

## 1. Goal

Pure function `render_ingest_report(result) -> string` that prints the 14 fixed sections deterministically in plain text. Formats only; makes no decisions.

## 2. Dependencies and order

- Depends on: the `IngestResult` and event vocabulary from `ingest/` (contract only; no code dependency on ingest logic).
- Consumed by: `cli/`.
- Can be built **in parallel** with ingest once the event contract is agreed (hand-built results in tests).

## 3. Design decisions to fix

| Topic | Proposed decision | Cases |
|---|---|---|
| Section headings | Fixed text, numbered 1-14 in the specified order | RP-S01 |
| Empty section | Heading + `none` | RP-S02 |
| Wrap width | 100 chars, hanging indent, long tokens (paths) force-split only if > width | RP-F01, F02 |
| "(already known)" marker | Not implemented in v1; persistent issues are simply listed. Document | RP-D03 |
| Trailing newline | Exactly one `\n` at end, LF only | RP-F09 |
| Parse error message | Collapse newlines, truncate to 200 chars with `...` | RP-C03 |
| Summary arithmetic | found = processed + skipped + ignored (assert in renderer tests) | RP-S07 |
| Ambiguous with no candidates | "no known candidates" | RP-C08 |
| Next steps | Only shown when N>0; otherwise `none` | RP-C14 |

## 4. Approach

1. Define small helpers: `section(title, lines)`, `wrap(text, width, indent)`, `sanitize_line(text)` (strip control chars/newlines).
2. Group events by kind; sort entries by (file, line) with ordinal comparison.
3. Render each section from its event kind(s): processed, skipped (fixed vocabulary), ignored, salvaged, look-alikes, ambiguous, unassigned, low-confidence, conflicts, possible duplicates, reappeared, next steps.
4. Summary uses counts from the result; "No changes since last ingest." when flagged.
5. Header: folder, today, `(override)` note only when overridden; no timestamp.
6. Ensure every item line includes id and source file.
7. No I/O, no clock, no colour codes.

## 5. Test strategy

- Hand-built `IngestResult` fixtures; golden-text comparisons (RP-D01, acceptance).
- Property tests: shuffled event order -> identical output; every line <= 100 chars unless unbreakable token.
- Purity test with I/O and clock mocked to throw (RP-D04).
- CLI-level tests for exit status relation (RP-X01, X02) belong in `cli/`.

## 6. Risks

- Event vocabulary drift with ingest: single shared definition and a test that every event kind is rendered somewhere.
- Wrapping and unicode width: document that width is measured in code points.

## 7. Definition of done

All P1 cases pass; golden report for the sample folder reviewed and approved; sections and wording match the spec.
