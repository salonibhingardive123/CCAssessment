# ActionTrack — Requirements

Status: DRAFT v2 for review. Open questions resolved as decisions D1–D11 (section 11); D12–D14 confirmed. No design, tech stack or code at this stage.
Source: assessment scenario + analysis of the provided `notes.zip` (36 files in `notes/`).

## 1. Purpose

Meeting notes pile up as markdown. Action items get lost and follow-ups are late. ActionTrack is a CLI that reads meeting notes, tracks action items, and drafts (never sends) follow-up emails for review.

## 2. Users and context

- Primary user: a team member/lead running the CLI locally against a folder of meeting notes.
- Notes are authored by humans: messy, inconsistent, sometimes malformed.
- "Today" for overdue calculations is the real current date at run time (see 7.2).

## 3. Glossary

| Term | Meaning |
|---|---|
| Note | One `.md` file describing one meeting |
| Action item | A task agreed in a meeting, with owner, task, due date, status, source |
| Owner | The person responsible; may be resolved, ambiguous, or unassigned |
| Resolved due date | A real calendar date computed from the note's text and the meeting date |
| Unresolved owner | Owner whose first name matches 2+ people and could not be disambiguated |
| Unassigned | No individual owner (e.g. "Everyone", "Team", "Someone", "TBD", none) |

## 4. Scope

In scope: the five commands (`ingest`, `list`, `done`, `followup`, and `assign`, an extension to the brief's four, see D7), persistence of items, ingest reporting, Gmail draft creation via the Gmail MCP connector.
Out of scope: sending email, editing notes, calendar integration, multi-user sync, UI other than CLI.

## 5. Functional requirements

### 5.1 `actiontrack ingest <folder>`

- FR-I1 Parse every `.md` file in the folder; other file types (e.g. `.txt`) are ignored and listed in the report as "ignored (not .md)".
- FR-I2 Extract from each note: meeting date, attendees, and action items.
- FR-I3 Support the metadata variants seen in the sample: `Date:`/`Attendees:` lines under a `# Meeting:` heading, and YAML front matter (`date`, `attendees: [...]`). Date text variants include ISO (`2026-09-01`), `9 September 2026`, `Monday, 14 September 2026`.
- FR-I4 Recognise action items in these forms: `- [ ]`, `- [x]`/`- [X]` (done), `* [ ]`, `+ [ ]`, indented/nested checkboxes, `ACTION: ...` lines, and rows of an `Owner | Action | Due` table.
- FR-I5 Do NOT treat as action items: checkbox lines inside blockquotes, fenced code blocks, or HTML comments; and ignore `[ ]` lines in non-meeting files.
- FR-I6 Items already ticked `[x]` are ingested as `done`.
- FR-I7 Ignore free-text discussion; only checkbox/ACTION/table forms are items (a decision stated only in prose is not an item).
- FR-I8 For each item store: id, owner (or flag), task text, due date (resolved) plus original due text, status, source file, meeting date.
- FR-I9 Ingest is re-runnable: re-ingesting the same folder must not create duplicate items, and must not reopen items already done (via `done` or ticked `[x]`). (D13) Item identity for re-ingest is source file + raw owner text + normalised task text, independent of the resolved owner, so an owner set by `assign` is retained and not re-created as a new unresolved item.
- FR-I10 Ingest prints a report: files processed, items found, items skipped, malformed files with reason, ambiguous owners, low-confidence dates, ignored files.
- FR-I11 Ingest never crashes on a bad file; it skips and reports (see 6.4).

### 5.2 Owner resolution

- FR-O1 Notes use first names (sometimes with initial: "Priya N.", "@anita"). The sample has two Priyas (Nair, Shah) and two Rahuls (Mehta, Verma).
- FR-O2 Resolution order: (a) match the first name against the meeting's attendee list; if exactly one person matches, resolved. (b) If several match, use an initial/surname cue ("Priya N."). (c) Otherwise the owner is stored as **unresolved** (e.g. "Priya (unresolved)") — ingest never prompts.
- FR-O3 If a note has no attendee list, resolution falls back to the global set of known full names from other notes; if still ambiguous, unresolved.
- FR-O4 Group or placeholder owners ("Everyone", "Team", "Someone", "TBD", or no owner) become **unassigned**; the original text is kept.
- FR-O5 `actiontrack assign <id> "<Full Name>"` sets the owner of an unresolved/unassigned item (D7). Unknown id → clear error, non-zero exit, no data change. The assignment persists across later `ingest` runs.
- FR-O6 Two items for different people with the same first name must never be merged or reported under one owner.

### 5.3 Due-date resolution

- FR-D1 Anchor for all relative dates is the meeting date, never the ingest date.
- FR-D2 Resolve explicit dates (`2026-10-02`, `Oct 3rd`, `10 Sep`, `by Wed 16 Sep`) and relative ones (`by Friday`, `by tomorrow`, `by Monday`, `by EOD`, `next Tuesday`).
- FR-D3 Store the original due phrase alongside the resolved date.
- FR-D4 Low-confidence or vague phrases (`end of next week`, `mid-October`, `end of month`) are resolved using the fixed conventions in D1 and flagged low-confidence in the ingest report. Phrases with no usable anchor (`sometime last week`) stay undated and are flagged.
- FR-D5 No due date → item stored as undated; it can never be overdue.
- FR-D6 Meeting date precedence: header date, else filename date (flagged low-confidence), per D9. Only if both are missing or unusable (e.g. "sometime last week" with no dated filename) is the meeting date unknown: items keep the original text, relative due dates stay unresolved and are flagged; the note's other data is still ingested (see 6.4).
- FR-D7 Relative/weekday/EOD/"next <weekday>" conventions follow D2 and D3. Where a weekday and date conflict, the date wins and the conflict is flagged.
- FR-D8 (D12) A date with no year (`Oct 3rd`, `10 Sep`) uses the meeting date's year; if that lands more than 31 days before the meeting date, the following year is used. Either way it is flagged low-confidence.

### 5.4 Duplicates

- FR-U1 Merge only exact duplicates (same resolved owner + identical normalised task text, ignoring case/whitespace/trailing punctuation). A merged item records every meeting it appeared in.
- FR-U2 Reworded or differently-dated repeats are NOT merged; they remain separate items and are flagged as "possible duplicate" in `list` output and the ingest report.
- FR-U3 Exact duplicates (D6) with different statuses: a `done` command always wins; otherwise the latest occurrence by meeting date decides. (D14) Exception: an item already done is never reopened by a later open copy (FR-I9); the report flags "reappeared open after done" instead. Near-matches are never auto-closed.
- FR-U4 The same person's identical task under two different people sharing a first name is not a duplicate.

### 5.5 `actiontrack list`

- FR-L1 Show items with id, owner, task, due date, status, source file.
- FR-L2 Filters: `--owner <name>`, `--status open|done|overdue`, `--due-before <date>`; filters combine (AND).
- FR-L3 `overdue` = status open AND due date < today. Done items are never overdue; undated items are never overdue.
- FR-L4 Overdue items are visibly marked in the default output.
- FR-L5 `--owner` handles full names and ambiguous first names predictably (e.g. `--owner Priya` matches both Priyas and unresolved "Priya" items and says so).
- FR-L6 Unassigned and unresolved items are listable (e.g. via a filter value or a clear section).

### 5.6 `actiontrack done <id>`

- FR-X1 Marks the item done; confirms what changed.
- FR-X2 Unknown id → clear error, non-zero exit, no data change.
- FR-X3 Already-done item → informative message, no error corruption.
- FR-X4 Marking done persists across later `ingest` runs (FR-I9).

### 5.7 `actiontrack followup <owner>`

- FR-F1 Produces one email draft per owner containing all of that owner's open and overdue items, with overdue items clearly separated. Subject `Action items — N open (M overdue)`; neutral body with a one-line intro, an "Overdue" section, then an "Open" section; no signature (D8).
- FR-F2 Creates the draft through the Gmail MCP connector, in whichever account it is authorised as (D8). It NEVER sends mail; sending tools are not used. No CC (D11).
- FR-F3 Recipient derived as `firstname.lastname@coditas.com` from the resolved full name: lowercased, accents stripped, spaces removed, hyphens kept (D10).
- FR-F4 Unresolved owners fail closed (D5): no draft, non-zero exit, candidates and unresolved items listed, user pointed to `assign`. Unassigned items are never emailed (D4): `followup` reports them and `list --owner unassigned` shows them. If two people derive the same address, no draft for either and the collision is reported (D10).
- FR-F5 Each listed item shows task, due date (or "no due date"), and source meeting so the reader has context.
- FR-F6 If the owner has no open/overdue items, no draft is created and the user is told.
- FR-F7 The tool reports exactly what draft was created (owner, recipient, item count) and how to find it; the user reviews and sends manually.
- FR-F8 If the connector is unavailable/unauthorised, fail with a clear message and no partial state.

## 6. Edge cases (sample-driven)

6.1 **Duplicates**: "Sam to confirm cloud budget" recurs across 09-01 / 09-15 / 09-22 (later ticked); "Priya to send revised quote" recurs with different wording ("Priya N.", "— by Friday"); "Karan to freeze invoice edits from 9 Oct" repeats across notes.

6.2 **No owner / no date**: "Someone to update the CRM notes", "TBD to write the design-system changelog", "Everyone to review the prototype", "Team to decide on the launch date", many items with no due date.

6.3 **Same first name**: Priya Nair/Priya Shah, Rahul Mehta/Rahul Verma; both appear together in the 09-30 offsite and in standups with only one present.

6.4 **Malformed / odd inputs** (skip-or-salvage, always reported):
- Empty file (`2026-09-09-notes-final-v2.md`) → skip, report.
- Binary/garbage `.md` (`scratch.md`) → skip, report.
- `.txt` file with a checkbox (`2026-09-19-offsite-draft.txt`) → ignored, not a meeting note.
- No header/date/attendees (`untitled.md`) → salvage items with unknown meeting date; relative due dates unresolved; flagged.
- Non-resolvable date text (`sometime last week`) → filename-date fallback if available, otherwise salvage with unknown meeting date per FR-D6.
- Missing attendees (`2026-09-23-standup.md`) → ingest, owner resolution per FR-O3.

6.5 **Look-alike items that are NOT real items**: quoted checkbox in the incident review; code-fenced template and HTML-commented line in the security review.

6.6 **Mixed formats in one long note** (the 09-30 offsite): nested checkbox, `*`/`+` bullets, `ACTION:` line, markdown table, plus "Everyone" and ambiguous names.

6.7 **Header variants**: `Date: 9 September 2026`, `Monday, 14 September 2026`, YAML front matter; file name date vs header date mismatch is handled per D9 (header wins; mismatch flagged; filename date used as low-confidence fallback when no header date).

## 7. Cross-cutting requirements

7.1 **Never crash** on bad input; every skip carries a reason.
7.2 **"Today"** is the system date at run time; it must be overridable for testing and reproducible demos.
7.3 **Never send email.** Draft creation only; this is a hard constraint.
7.4 **Idempotency**: repeated `ingest` and `done` are safe.
7.5 **Traceability**: every item points to its source file (and meeting date).
7.6 **Privacy**: personal data (names, emails) only goes to Gmail for draft creation; nothing else leaves the machine.
7.7 **Clear exit codes and messages** suitable for scripting.
7.8 **Persistence**: items survive between commands.

## 8. Non-functional requirements

- NFR-1 Ingest of ~40 notes completes in seconds.
- NFR-2 Output readable in a plain terminal.
- NFR-3 Behaviour documented with examples drawn from the sample notes.
- NFR-4 Deterministic: same input + same "today" → same output.

## 9. Acceptance criteria (high level)

1. Ingesting the sample folder processes all `.md` files with no crash and prints a report listing the empty file, the garbage file, the ignored `.txt`, and the salvaged `untitled.md`.
2. None of the quoted / code-fenced / HTML-commented lines become items.
3. The 09-30 offsite yields its items from all five syntaxes, with `Everyone` as unassigned and `Priya`/`Rahul` flagged unresolved.
4. Re-running ingest changes nothing; `done` survives re-ingest.
5. `list --status overdue` with today's date fixed returns only open, dated, past-due items.
6. `followup` for a resolved person creates exactly one Gmail draft, never sends, with overdue and open sections.
7. Same-first-name people are never conflated in `list` or `followup`.
8. `assign <id> "Priya Nair"` sets the owner; the assignment survives a re-ingest with no new duplicate item; an unknown id errors with non-zero exit and no change.
9. `followup Priya` (unresolved) creates no draft, exits non-zero, and lists Priya Nair, Priya Shah and the unresolved items.
10. Two people deriving the same email address → no draft for either; collision reported.
11. With a fixed "today": `by Friday` in a Friday meeting = next Friday; `next Tuesday` = Tuesday of the following Mon–Sun week (low-confidence); `end of month` = last day (low-confidence); `Wed 17 Sep` with a weekday mismatch uses the date and flags it.
12. A note with no header date but a dated filename is ingested using the filename date, flagged low-confidence; header/filename mismatch is flagged and the header wins.
13. `followup` output lists unassigned items without emailing them.

## 10. Decisions captured from stakeholder

| # | Topic | Decision |
|---|---|---|
| 1 | Same first name | Resolve by attendees, then initials; otherwise store unresolved and fix later via a command. Never prompt. |
| 2 | Duplicates | Merge exact matches only; flag reworded ones as possible duplicates. |
| 3 | Email address | Derive `firstname.lastname@coditas.com`. |
| 4 | Due dates | Meeting-date anchor; keep original text; flag low-confidence resolutions. |
| 5 | Malformed notes | Strict: skip non-actions and report; but salvage notes missing only date/attendees. |
| 6 | Group owners / overdue | Group/placeholder owners = unassigned; overdue = open and due < today. |
| 7+ | Former open questions | Resolved as D1–D11 in section 11. |

## 11. Decisions (previously open questions)

| # | Topic | Decision | Rationale |
|---|---|---|---|
| D1 | Vague due phrases | Resolve with fixed conventions and flag as low-confidence: "end of month" = last calendar day; "mid-<month>" = 15th; "end of week" = Friday of that week; "end of next week" = Friday of the following week. Phrases with no usable anchor stay undated and are flagged. | Undated items can never be overdue, so leaving vague dates unresolved would hide exactly the late items this tool exists to catch. A flagged guess is visible and correctable. |
| D2 | "by Friday" said on a Friday | Resolves to the next Friday (strictly after the meeting date). | Same-day work is phrased "today"/"EOD", not "by Friday". |
| D3 | Weekdays, EOD, weekends | Bare weekday ("by Wed") = next occurrence strictly after the meeting date. "next <weekday>" = that weekday in the following calendar week (Mon–Sun), flagged low-confidence. "EOD"/"today" = meeting date. "tomorrow" = next calendar day. No business-day shifting. If weekday and date conflict ("Wed 17 Sep"), the date wins and the conflict is flagged. | Calendar arithmetic is deterministic (NFR-4) and testable; holiday/business-day rules are out of scope. |
| D4 | Unassigned items in followup | Not emailed. `followup` reports them in its output; `list --owner unassigned` shows them. | There is no recipient; these need triage, not a follow-up. |
| D5 | Unresolved owners in followup | Fail closed: no draft, no empty-"To" draft. `followup Priya` exits non-zero, lists candidate people (Priya Nair, Priya Shah) and unresolved items, and points to `assign`. | Empty-"To" drafts get forgotten or sent to the wrong person, breaking FR-O6. |
| D6 | Later [x] closing earlier items | Exact matches only (same rule as FR-U1). Near-matches are flagged "possible duplicate" and closed manually with `done`. Status rule: a `done` command always wins; otherwise the latest occurrence by meeting date decides. | One normalisation rule everywhere; fuzzy auto-closing silently hides open work. |
| D7 | Owner correction | New command `actiontrack assign <id> "<Full Name>"`. Documented as an extension to the brief's four commands, required because FR-O2 deliberately stores unresolved owners. | Keeps ingest non-interactive while still letting users fix ownership. |
| D8 | Mailbox and tone | Drafts go to whichever account the Gmail connector is authorised as. Subject: `Action items — N open (M overdue)`. Neutral, professional body: one-line intro, "Overdue" section, then "Open" section; each item shows task, due date (or "no due date") and source meeting. No signature added. | Reviewer edits before sending; drafts created through the API don't get your Gmail signature. |
| D9 | Header date vs filename date | Header wins; mismatch is flagged. If no header date, fall back to the filename date (flagged low-confidence). Only if both are missing is the meeting date unknown (FR-D6). | Predictable precedence; the fallback salvages more notes. |
| D10 | Email-address collisions | Address = firstname.lastname@coditas.com, lowercased, accents stripped, spaces removed, hyphens kept. If two people produce the same address, no draft is created for either; the collision is reported. | Guessing a recipient would send personal data to the wrong person (7.6). |
| D11 | CC on drafts | No CC. | Less noise and less data shared; the reviewer can add CCs manually before sending. |
| D12 | Year-less dates | Use the meeting date's year; if that lands more than 31 days before the meeting date, use the following year. Flag low-confidence. | Avoids resolving "Oct 3rd" said in December to the past. |
| D13 | Item identity | Re-ingest identity = source file + raw owner text + normalised task text, independent of resolved owner; `assign` overrides persist. | Otherwise re-ingest after `assign` recreates an unresolved duplicate, breaking FR-I9. |
| D14 | Done is sticky | An item already done (by `done` or `[x]`) is not reopened by a later open copy; ingest flags "reappeared open after done". Refines D6's "latest occurrence decides". | Consistent with FR-I9 and 7.4; avoids silently resurrecting closed work. |
