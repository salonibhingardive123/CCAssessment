# Module spec: parser

Source: requirements.md FR-I2–I7, FR-O4 (raw owner capture), 6.4–6.7, FR-D6 (raw date text).

## 1. Purpose

Turns the text of one markdown note into raw, unresolved data: metadata strings and a list of raw action items. It does no owner matching, no date arithmetic and no persistence. It is pure: same text in, same output out.

## 2. Output contract

```
ParsedNote {
  title:        string | null
  date_text:    string | null        # raw header/front-matter text, untouched
  attendees:    string[]             # as written, trimmed; [] if none found
  attendees_present: bool            # false when the note has no attendee list at all
  items:        RawItem[]
  warnings:     string[]             # e.g. "table row missing Due column"
}
RawItem {
  owner_text:   string | null        # as written ("Priya N.", "@anita", "Everyone")
  task_text:    string               # as written, markup stripped minimally
  due_text:     string | null        # as written
  checked:      bool                 # [x]/[X]
  line:         int                  # 1-based, for traceability
  form:         checkbox | action | table
}
```

## 3. Metadata extraction (FR-I2, I3)

Recognised, in order of precedence:

1. YAML front matter (block at file start between `---` lines): keys `date`, `attendees` (flow list `[a, b]` or block list). Malformed YAML must not throw; fall back to header-line parsing and add a warning.
2. Heading `# Meeting: <title>` followed by `Date:` and `Attendees:` lines (case-insensitive labels, optional bold markup).

`date_text` is returned raw. Variants it must carry through unchanged: `2026-09-01`, `9 September 2026`, `Monday, 14 September 2026`, `sometime last week`. Attendees are split on commas; surrounding whitespace, `@` prefixes and trailing punctuation are trimmed; empty entries dropped.

## 4. Action-item recognition (FR-I4)

An item is produced only from these forms:

| Form | Examples |
|---|---|
| Checkbox | `- [ ] ...`, `- [x] ...`, `- [X] ...`, `* [ ] ...`, `+ [ ] ...`, indented/nested at any depth |
| ACTION line | `ACTION: Priya to send quote by Friday` (label case-insensitive, optional leading bullet) |
| Table row | rows of a table whose header contains Owner, Action, Due (any column order, case-insensitive); separator row and header row are not items |

### Splitting owner / task / due

Checkbox and ACTION text commonly reads `<Owner> to <task> [by <due>]`, `<Owner>: <task>`, `<task> — <Owner>`, or `<Owner> to <task> — by Friday`. Rules:

- Owner: leading name token(s) before ` to `, `:` or similar; strip `@`; keep initial (`Priya N.`). If the line has no recognisable owner, `owner_text = null`.
- Due: trailing phrase introduced by `by`, `due`, `—`/`-` + date-like text, or a date token such as `from 9 Oct`; also any ISO date. Keep the original wording in `due_text`.
- If splitting is uncertain, keep the whole line as `task_text` with `owner_text = null`; never drop the line.
- Placeholder owners ("Everyone", "Team", "Someone", "TBD") are returned as written; classification is `owners/`'s job.

## 5. Must NOT produce items (FR-I5, I7, 6.5)

- Checkbox-looking lines inside blockquotes (`> - [ ] ...`).
- Lines inside fenced code blocks (``` or ~~~), including template examples.
- Lines inside HTML comments (`<!-- ... -->`, single- or multi-line).
- Prose, decisions, headings, plain bullets without a checkbox. A decision only in prose is not an item.
- Any content when the file is not a meeting note (non-`.md` is filtered earlier in `ingest/`).

Implementation note: scan line by line with a small state machine (in-fence, in-comment). Blockquote detection is per line. Excluded lines are counted so `ingest/` can report "N look-alike lines skipped".

## 6. Robustness

- Handle CRLF and LF, BOM, tabs, trailing spaces.
- Never throw for any input; on internal trouble return what was parsed plus a warning.
- Do not read files; accept text only (file I/O belongs to `ingest/`). Detection of empty/binary content also belongs to `ingest/`.
- An odd-but-valid note with items and no header (`untitled.md`) returns `date_text = null`, `attendees = []`, `attendees_present = false`, and its items.

## 7. Acceptance checks (fixtures from the sample)

- The 09-30 offsite yields items from nested checkbox, `*`, `+`, `ACTION:` and table forms (acceptance 3).
- Incident-review quoted checkbox, security-review fenced template and HTML-commented line yield zero items (acceptance 2).
- `[x]` lines return `checked = true`.
- Each of the three date header variants is captured verbatim.

## 8. Out of scope

Resolving dates or owners, de-duplication, persistence, HTML/rich-markdown rendering, links and images.
