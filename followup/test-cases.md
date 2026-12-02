# Test cases: followup

Source: followup/spec.md. All tests use a **fake Gmail client** recording calls; fixed `today = 2026-10-05`. No real mailbox.

## 1. Target resolution

| ID | Case | Expected | Pri |
|---|---|---|---|
| FU-T01 | Full name `Priya Nair` resolves to one person | proceeds | P1 |
| FU-T02 | Full name case/accent-insensitive (`priya nair`) | proceeds | P1 |
| FU-T03 | First name unique (`Sam`) with no unresolved `Sam` items | proceeds | P1 |
| FU-T04 | `Priya` (two Priyas) | no draft, exit 1; lists Priya Nair, Priya Shah and unresolved items with ids; hint `actiontrack assign <id> "<Full Name>"` | P1 |
| FU-T05 | First name unique among people BUT unresolved items with that first name exist | fail closed (D5) | P1 |
| FU-T06 | `Everyone`, `unassigned`, `TBD`, `Team` | no draft; report unassigned items; exit 1 with message (documented) | P1 |
| FU-T07 | Unknown name | error exit 1, no draft | P1 |
| FU-T08 | Empty / whitespace target | usage error exit 2 | P1 |
| FU-T09 | Partial name `Pri` | unknown, no draft | P2 |
| FU-T10 | Name with regex/odd characters | handled; no crash | P2 |
| FU-T11 | Person known only via registry (attendee) but zero items | no draft; "nothing to send"; exit 0 | P1 |

## 2. Item collection

| ID | Case | Expected | Pri |
|---|---|---|---|
| FU-C01 | Open + overdue items included | yes | P1 |
| FU-C02 | Done items excluded | yes | P1 |
| FU-C03 | Exact-duplicate merged item appears once | yes | P1 |
| FU-C04 | Person with only done items | no draft; message; exit 0 | P1 |
| FU-C05 | Person with no items | same as above | P1 |
| FU-C06 | Items resolved via `assign` included | yes | P1 |
| FU-C07 | Same-first-name other person's items excluded | yes | P1 |
| FU-C08 | Undated and unparseable-due items included in Open | yes | P1 |
| FU-C09 | Item due today is Open, not Overdue | yes | P1 |
| FU-C10 | Item due yesterday is Overdue | yes | P1 |

## 3. Recipient address

| ID | Name | Expected | Pri |
|---|---|---|---|
| FU-A01 | `Priya Nair` | `priya.nair@coditas.com` | P1 |
| FU-A02 | `Zoë Müller` | `zoe.muller@coditas.com` | P1 |
| FU-A03 | `Anne-Marie Lee` | `anne-marie.lee@coditas.com` | P1 |
| FU-A04 | `Mary Ann Lee` | first token / last token rule (`mary.lee@`), middle dropped (documented) | P1 |
| FU-A05 | `José García`, `Łukasz Nowak`, `Søren Ødegård`, `Renée Ñandú` | diacritics stripped; non-decomposable chars (Ł, Ø) handled per documented transliteration | P1 |
| FU-A06 | Uppercase / extra spaces `  PRIYA   NAIR ` | normalised | P1 |
| FU-A07 | Single-token name (`Madonna`) | cannot derive → error, no draft | P1 |
| FU-A08 | Name with apostrophe `O'Brien` | defined rule (strip or keep); address valid | P1 |
| FU-A09 | Name with non-Latin script (`李 雷`) | cannot derive → fail closed, no draft | P1 |
| FU-A10 | Name with `.`/initials (`Priya N. Nair`) | defined; no invalid chars in address | P2 |
| FU-A11 | Assigned unknown name (`Jane Doe`, warned in assign) | address derived but flagged (or fail closed; documented) | P2 |
| FU-A12 | Address contains only `[a-z0-9.-]` + domain | property test | P1 |

## 4. Collision

| ID | Case | Expected | Pri |
|---|---|---|---|
| FU-X01 | Two known people derive same address (`Zoë Müller` & `Zoe Muller`) | no draft for either; collision reported; exit 1 | P1 |
| FU-X02 | Collision among people unrelated to the target | still checked across **all** known people; target blocked only if it collides | P1 |
| FU-X03 | Target does not collide but others do | draft proceeds (documented) | P2 |
| FU-X04 | Accent/case/space differences only | detected as collision | P1 |
| FU-X05 | Hyphen vs space (`Anne-Marie` vs `Anne Marie`) | differ (hyphen kept) — no false collision, document if `Anne Marie Lee` → `anne.lee` collides with `Anne Lee` | P2 |
| FU-X06 | Middle-name dropping creates collision (`Mary Ann Lee` vs `Mary Lee`) | collision reported | P1 |

## 5. Draft content

| ID | Case | Expected | Pri |
|---|---|---|---|
| FU-D01 | Subject `Action items — 3 open (1 overdue)` (em dash exact) | exact string | P1 |
| FU-D02 | 0 overdue | `Action items — 2 open (0 overdue)`; Overdue section omitted | P1 |
| FU-D03 | N counts include overdue items | yes | P1 |
| FU-D04 | To = derived address; no CC; no BCC | fake client sees empty cc/bcc | P1 |
| FU-D05 | No signature, no marketing text | body ends after last item/duplicate note | P1 |
| FU-D06 | Intro line `Hi Priya, here are your outstanding action items from recent meetings.` | first line | P1 |
| FU-D07 | Overdue section sorted oldest due first | yes | P1 |
| FU-D08 | Open section sorted by due asc, undated last | yes | P1 |
| FU-D09 | Tie ordering deterministic (id) | yes | P2 |
| FU-D10 | Each line: task, due or `no due date`, source meeting (title/date + file) | yes | P1 |
| FU-D11 | Low-confidence due includes phrase: `due 2026-09-18 (from 'end of next week')` | yes | P1 |
| FU-D12 | Unparseable due phrase item | `no due date` with original phrase shown | P2 |
| FU-D13 | Possible duplicate note `possibly the same as: <task>`; neither item hidden | yes | P1 |
| FU-D14 | Plain text only, no HTML | yes | P1 |
| FU-D15 | Tasks with special characters, quotes, newlines, very long text | body well-formed; newline collapsed | P2 |
| FU-D16 | Merged item shows latest wording and due | yes | P1 |
| FU-D17 | 200 items | body complete, no truncation | P2 |
| FU-D18 | Output deterministic (same input → same body bytes) | yes | P1 |
| FU-D19 | Weekday/date conflict item | visible note | P2 |
| FU-D20 | Unicode in names/tasks preserved in body | yes | P2 |

## 6. Hard constraints (7.3 / privacy)

| ID | Case | Expected | Pri |
|---|---|---|---|
| FU-H01 | Fake client records calls across all scenarios | only `create_draft` ever invoked | P1 |
| FU-H02 | Static scan of source for send/forward/reply tool names | none | P1 |
| FU-H03 | `followup` twice | two `create_draft` calls (or warning if implemented); never send | P1 |
| FU-H04 | No network / logging of names or emails outside the Gmail call | spy on logger/network | P1 |
| FU-H05 | Fake client exposes send; test fails if called | not called | P1 |
| FU-H06 | `build_followup` is pure: no client calls, no store writes | yes | P1 |
| FU-H07 | Draft account is whatever connector is authorised; code never sets From | yes | P2 |

## 7. Failure handling

| ID | Case | Expected | Pri |
|---|---|---|---|
| FU-E01 | Connector unavailable | message "Gmail connector not available/authorised; no draft created", exit 1 | P1 |
| FU-E02 | Unauthorised | same | P1 |
| FU-E03 | Tool error / timeout | same; store byte-identical | P1 |
| FU-E04 | Partial/garbled receipt | treated as failure or reported with warning | P2 |
| FU-E05 | Retry after failure | no hidden state; user told a draft might exist if the error was ambiguous (timeout) | P2 |
| FU-E06 | Success report: owner, recipient, counts (open/overdue), draft id or "check Drafts", "nothing was sent; review and send manually" | all present | P1 |
| FU-E07 | Unassigned items listed at end of output (informational) | yes | P1 |
| FU-E08 | Non-zero exit ⇒ no draft created (assert fake client) | yes | P1 |

## 8. Acceptance

- Resolved person with open and overdue → exactly one draft, subject `Action items — 3 open (1 overdue)` style, Overdue then Open sections, nothing sent.
- `followup Priya` → no draft, non-zero exit, lists both Priyas and unresolved items.
- Address collision → no draft for either.
- Unassigned items listed, not emailed.
- Only-done person → no draft, message.
