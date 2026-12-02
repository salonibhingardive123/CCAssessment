# Plan: parser

Sources: parser/spec.md, parser/test-cases.md.

## 1. Goal

Pure text-in, `ParsedNote`-out. Extract raw metadata and raw (unresolved) action items from one markdown note. No file I/O, no clock, no owner/date logic, never throws.

## 2. Dependencies and order

- Depends on: nothing (leaf, pure).
- Consumed by: `ingest/` (per file, pass 1 and 2).
- Build in the first wave with `clock/` and `dates/`.

## 3. Design decisions to fix

| Topic | Proposed decision | Cases |
|---|---|---|
| `attendees_present` when `Attendees:` is empty | `true` (label present) but list empty; owners falls back to global when list empty | PA-M12 |
| Duplicate `Date:` lines | First wins | PA-M14 |
| `- []`, `- [ ]task`, `-[ ] task` | Only `- [ ] ` / `- [x] ` with a space after the bracket and a bullet char followed by space are items; others are not | PA-I15 |
| `[y]`, `[-]` | Not items | PA-I16 |
| Numbered list `1. [ ]` | Not an item (not a listed form) | PA-I18 |
| Empty checkbox text | Skip with warning | PA-I17 |
| Multi-owner (`Priya and Rahul to`) | Whole text as owner_text; owners decides (will be unresolved) | PA-S15 |
| Two dates in a line | Trailing phrase wins | PA-S12 |
| Fence closing rules | CommonMark-style: same char, length >= opener | PA-N07 |
| Item after closed comment on same line | Treated as in-comment-free remainder: documented; default = parse remainder | PA-N10 |
| Unclosed fence/comment | Rest of file excluded, warning | PA-N06, N11 |
| Lone `\r` line endings | Normalise to `\n` | PA-R10 |

## 3a. Output contract

As in spec section 2. Add an internal `skipped_lookalikes: [{line, kind: quote|fence|comment}]` list so `ingest/` can emit `item_skipped` events with file and line (PA-N13, IN-P11).

## 4. Approach

1. **Pre-processing**: strip BOM, normalise CRLF and lone CR to LF, keep 1-based line numbers for original lines.
2. **Front matter**: if first line is `---`, find closing `---`; parse `date` and `attendees` (flow and block lists) with a tiny tolerant parser (avoid a full YAML dependency that may throw); on failure warn and fall back. Front matter not at file start is ignored (PA-M13).
3. **Header lines**: `# Meeting: <title>`, `Date:`, `Attendees:` (case-insensitive labels, optional `**` bold). YAML wins on conflict (PA-M09).
4. **Attendee cleaning**: split on commas, trim whitespace, `@`, trailing punctuation; drop empties; preserve accents/hyphens.
5. **Line state machine**: states `normal`, `in_fence(char,len)`, `in_comment`. Blockquote detection per line (`>` prefix after optional spaces, any depth). Record skipped look-alikes.
6. **Recognisers** in priority order per line: table (header detection requires Owner, Action, Due columns), checkbox, ACTION line. Nested checkboxes at any depth (spaces/tabs).
7. **Table parsing**: detect header row by cell names (case-insensitive, any order), skip separator row, handle escaped pipes, missing Due cell -> `due_text=null` + warning, empty owner cell -> null owner.
8. **Splitter** for owner/task/due: rule-based, ordered: `Owner: task`, `Owner to task`, `task — Owner`; trailing due extraction (`by`, `due`, dash + date-like, ISO anywhere, `from <date>`); uncertain -> whole line task, owner null. Keep original wording. Avoid backtracking regexes.
9. **Safety**: wrap whole parse in try/catch returning partial result plus warning; linear-time scanning; iterative not recursive for nesting.

## 5. Test strategy

- Inline-text unit tests for every ID in parser/test-cases.md, P1 first.
- Fixture tests PA-F01-F04 against sample notes.
- Fuzz/perf: random bytes, 1 MB line, 100k lines, 1000-deep nesting (PA-R05-R07, TS-NF05).
- Determinism PA-R08; purity PA-R09 via no-I/O static check.

## 6. Risks

- Owner/task/due splitting is heuristic; mitigated by "when unsure keep whole line, never drop" rule and heavy table tests.
- Regex backtracking on pathological input; mitigate with bounded scanning and perf tests.
- YAML edge cases; mitigate with tolerant mini-parser plus fallback.

## 7. Definition of done

All P1 cases pass; fixtures from the sample yield expected items/skips; fuzz tests never throw; decisions in section 3 documented.
