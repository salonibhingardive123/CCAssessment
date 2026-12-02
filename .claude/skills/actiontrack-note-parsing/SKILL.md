---
name: actiontrack-note-parsing
description: Rules for parsing meeting-note markdown files into ActionTrack action items. Use when writing or testing the ingest parser, handling malformed notes, or deciding whether a line is a real action item.
---

# ActionTrack note parsing

Source of truth: `requirements.md` (sections 5.1, 5.4, 6). Sample notes: `notes_extracted/notes/`.

## Files
- Only `.md` files are parsed. Anything else (e.g. `.txt`) is ignored and reported as "ignored (not .md)".
- Empty file or binary/garbage `.md` (`2026-09-09-notes-final-v2.md`, `scratch.md`): skip and report with a reason. Never crash.
- A note missing only date/attendees (`untitled.md`, `2026-09-23-standup.md`) is salvaged, not skipped.

## Metadata
- Header: `# Meeting:` heading with `Date:` / `Attendees:` lines, or YAML front matter (`date`, `attendees: [...]`).
- Date text: ISO `2026-09-01`, `9 September 2026`, `Monday, 14 September 2026`.
- Meeting date precedence (D9): header date, else filename date (low-confidence), else unknown. Header/filename mismatch: header wins and the mismatch is flagged.

## What is an action item
Recognise: `- [ ]`, `- [x]`/`- [X]` (ingested as done), `* [ ]`, `+ [ ]`, indented/nested checkboxes, `ACTION:` lines, and rows of an `Owner | Action | Due` table.

Do NOT treat as items:
- checkbox lines inside blockquotes (`>`), fenced code blocks, or HTML comments
- `[ ]` lines in non-meeting files
- decisions or tasks stated only in prose

Check these look-alikes against `2026-09-21-incident-review.md` and `2026-10-09-security-review.md`; the mixed-format case is `2026-09-30-q4-offsite.md`.

## Stored per item
id, owner (or unresolved/unassigned flag), task text, resolved due date plus original due text, status, source file, meeting date.

## Duplicates and re-ingest
- Merge only exact duplicates: same resolved owner and identical normalised task (ignore case, whitespace, trailing punctuation). Record every meeting it appeared in.
- Reworded or differently-dated repeats stay separate and are flagged "possible duplicate".
- Re-ingest identity (D13) is source file + raw owner text + normalised task text, independent of resolved owner, so `assign` overrides persist.
- Done is sticky (D14): an item done via `done` or `[x]` is never reopened by ingest; flag "reappeared open after done".

## Report
Ingest prints: files processed, items found, items skipped, malformed files with reason, ambiguous owners, low-confidence dates, ignored files, possible duplicates.
