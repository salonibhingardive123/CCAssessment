# Plan: followup

Sources: followup/spec.md, followup/test-cases.md.

## 1. Goal

For one owner, build a single plain-text follow-up draft of open and overdue items and create it in Gmail via the connector. Draft only, never send. Fail closed when the person or address is uncertain.

## 2. Dependencies and order

- Depends on: `owners` (target resolution, candidates), `store` (items, registry), `clock` (today), `list` overdue logic (reuse shared helper), a Gmail client interface.
- Consumed by: `cli/`.
- Build late; start with the pure `build_followup` and a fake Gmail client.

## 3. Design decisions to fix

| Topic | Proposed decision | Cases |
|---|---|---|
| Address derivation | NFKD fold, strip marks, transliterate Ł->l, Ø->o, ß->ss, Æ->ae; lowercase; first token + last token; middle dropped; keep hyphens; remove apostrophes and other chars; allowed set `[a-z0-9.-]` | FU-A01-A12 |
| Non-Latin / single-token names | Cannot derive: fail closed, exit 1 | FU-A07, A09 |
| Unknown assigned name (`Jane Doe`) | Address derived but report states it is unverified; still creates draft (document) | FU-A11 |
| Collision scope | Check across all known people; block target only when it collides | FU-X02, X03 |
| Unassigned target exit code | 1 with message (nothing can be emailed) | FU-T06 |
| Empty target | Usage error exit 2 (cli) | FU-T08 |
| Duplicate-draft warning | Not implemented in v1; documented that second run creates second draft | FU-H03 |
| Ambiguous connector failure | Message says a draft may already exist, check Drafts | FU-E05 |
| Gmail client interface | `create_draft(to, subject, body)` only; fake client also exposes send/forward/reply that fail the test if called | FU-H01, H05 |
| Source meeting text | `<meeting title or date> (<file>)` | FU-D10 |
| Newlines in task | Collapsed to single spaces | FU-D15 |

## 4. Approach

1. **Resolve target** via owners: full name -> person; first name with multiple people or unresolved items -> fail closed listing candidates and unresolved ids with `assign` hint; unassigned keywords -> report unassigned items; unknown -> error.
2. **Collect items**: person's open items (merged items once), overdue computed from today, split Overdue/Open; sorting per spec.
3. **Nothing to send** -> no draft, exit 0 message.
4. **Address derivation** and **collision check** across the registry of known people.
5. **Compose**: subject `Action items — N open (M overdue)` (em dash exact); intro `Hi <First>, here are your outstanding action items from recent meetings.`; Overdue section (omitted when 0), Open section; lines with task, due or `no due date`, source; low-confidence phrase note; possible-duplicate note; weekday-conflict note; no signature/CC/BCC.
6. **Plan object**: `FollowupPlan` with owner, recipient, subject, body, counts, `unassigned_report`; `build_followup` is pure (no store writes, no client calls).
7. **create_draft(plan, client)**: single call to client's create-draft; map errors to a uniform "Gmail connector not available/authorised; no draft created" failure; no store writes.
8. **Report** (cli prints): owner, recipient, counts, draft id or "check Drafts", "nothing was sent", unassigned items at end.
9. **Real client adapter**: thin wrapper around the Gmail MCP create-draft tool, kept separate so tests never touch it.

## 5. Test strategy

- All tests use the fake client recording calls; fixed today 2026-10-05.
- Table tests for address derivation, collisions, subject/body format; byte-determinism of body.
- Hard-constraint tests: only `create_draft` invoked in every scenario; static scan for send/forward/reply names; no logging outside the call.
- Failure tests: connector errors leave store bytes unchanged and exit non-zero (cli).
- Manual smoke checklist from tests/test-cases.md section 5.

## 6. Risks

- Sending email by mistake: eliminate by exposing only a draft-creation interface and adding static + runtime tests.
- Wrong recipient: fail-closed rules and collision checks; cover with many address tests.
- Transliteration gaps: document and fail closed when result invalid.

## 7. Definition of done

All P1 cases pass; fake-client assertion proves draft-only; acceptance 6, 9, 10, 13 verified; smoke checklist run once manually.
