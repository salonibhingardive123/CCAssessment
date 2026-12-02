# Module spec: followup

Source: requirements.md 5.7 (FR-F1–F8), D4, D5, D8, D10, D11, 7.3, 7.6, acceptance 6, 9, 10, 13.

## 1. Purpose

For one owner, builds a single follow-up email **draft** of their open and overdue items and creates it in Gmail through the Gmail MCP connector. It never sends mail. It fails closed when the recipient cannot be determined with certainty.

## 2. Hard constraints

- **Draft creation only (7.3).** The only Gmail operation used is "create draft". Send, forward and reply operations must never be called, and no code path may reach them. Add a test that asserts this.
- **Privacy (7.6):** names and email addresses leave the machine only in the Gmail draft call. No logging of recipient data to any other service.
- **No CC, no BCC (D11).** No signature added (D8).

## 3. Flow

1. **Resolve target.** Interpret `<owner>` via `owners/` (full name or first name).
   - Full name resolves to one person → continue.
   - First name matching several people and/or unresolved items → **fail closed (D5)**: no draft, exit 1, list candidate people (e.g. Priya Nair, Priya Shah) and the unresolved items with ids, and point to `actiontrack assign <id> "<Full Name>"`.
   - Unassigned target (`Everyone`, `unassigned`, etc.) → no draft; report the unassigned items (D4), exit 0 or 1 per `cli/` rule (document; default exit 1 since nothing can be emailed, with message).
   - Unknown name → error, exit 1.
2. **Collect items** for that person: status open (including overdue). Done items excluded. Exact-duplicate merged items appear once.
3. **Nothing to send:** no open/overdue items → no draft, tell the user, exit 0 (FR-F6).
4. **Derive recipient (D10, FR-F3):** `firstname.lastname@coditas.com` from the resolved full name: lowercase, strip accents/diacritics, remove spaces, keep hyphens. Multi-word first/last names are joined by removing spaces (`Mary Ann Lee` → document rule: first token = firstname, last token = lastname; middle tokens dropped, unless design decides otherwise).
5. **Collision check (D10):** compute the address for every known person; if two or more people yield the same address, create no draft for either, report the collision, exit 1.
6. **Compose** (section 4).
7. **Create draft** via the Gmail MCP create-draft tool, in whichever account the connector is authorised as (D8).
8. **Report (FR-F7):** owner, recipient, item count (open/overdue), draft identifier or how to find it in Drafts, and a reminder that nothing was sent and the user reviews and sends manually.
9. Report unassigned items found in the store (D4) at the end of the output, informational only.

## 4. Draft content (FR-F1, FR-F5, D8)

- **To:** derived address. No CC.
- **Subject:** `Action items — N open (M overdue)` where N = total open items including overdue, M = overdue count. (The em dash is part of the format.)
- **Body** (plain text, neutral and professional):
  1. One-line intro, e.g. "Hi <FirstName>, here are your outstanding action items from recent meetings."
  2. `Overdue` section (omitted if M = 0): each item oldest due date first.
  3. `Open` section: remaining open items, due date ascending, undated last.
  4. Each item line: task, due date or "no due date", and source meeting (meeting title or date plus file). Low-confidence due dates carry the original phrase, e.g. "due 2026-09-18 (from 'end of next week')".
  5. No signature, no CC lines, no marketing text.
- Possible duplicates: append a short note "possibly the same as: <task>" so the reader is not confused; never hide either item.
- Overdue uses `today` from `clock/`.

## 5. Failure handling (FR-F8)

- Connector unavailable, unauthorised or tool error: clear message ("Gmail connector not available/authorised; no draft created"), exit 1, **no partial state**. Do not write anything to the store; do not create a second draft on retry without telling the user about a possible existing one.
- Idempotency note: running `followup` twice creates two drafts. Warn on the second attempt if the store recorded the first draft for the same owner and same item set (optional enhancement; if not implemented, document).

## 6. Interface

```
build_followup(owner_query, store, today) -> FollowupPlan | FollowupError
FollowupPlan { owner, recipient, subject, body, counts, unassigned_report }
create_draft(plan, gmail_client) -> DraftReceipt
```

`build_followup` is pure and testable offline; `create_draft` is the only side-effecting call and takes a client so tests can inject a fake (also used to verify "never sends").

## 7. Acceptance checks

- Resolved person with open and overdue items → exactly one draft, subject `Action items — 3 open (1 overdue)` style, Overdue then Open sections, nothing sent (acceptance 6).
- `followup Priya` → no draft, non-zero exit, lists Priya Nair, Priya Shah and unresolved items (acceptance 9).
- Two people deriving the same address → no draft for either, collision reported (acceptance 10).
- Output lists unassigned items without emailing them (acceptance 13).
- Person with only done items → no draft, message.
- Accented name `Zoë Müller` → `zoe.muller@coditas.com`; hyphenated `Anne-Marie Lee` → `anne-marie.lee@coditas.com`.
- Fake Gmail client records calls: only `create_draft` is ever invoked.

## 8. Out of scope

Sending email, attachments, HTML templates, scheduling, CC/BCC, signature handling, editing or deleting existing drafts, per-owner tone customisation.
