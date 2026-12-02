# Test cases: owners

Source: owners/spec.md. Known people in fixtures: Priya Nair, Priya Shah, Rahul Mehta, Rahul Verma, Anita Rao, Sam Lee.

## 1. Resolution algorithm

| ID | Raw owner | Attendees / global | Expected | Pri |
|---|---|---|---|---|
| OW-R01 | `Sam` | attendees: Sam Lee | resolved Sam Lee, source=attendee | P1 |
| OW-R02 | `Priya` | attendees: Priya Shah only | resolved Priya Shah | P1 |
| OW-R03 | `Priya` | attendees: Priya Nair, Priya Shah | unresolved, candidates both | P1 |
| OW-R04 | `Priya N.` | both Priyas | resolved Priya Nair, source=initial | P1 |
| OW-R05 | `Priya S` (no dot) | both | resolved Priya Shah | P1 |
| OW-R06 | `Priya Na` (surname prefix) | both | Priya Nair | P1 |
| OW-R07 | `Priya Nair` | both | exact full-name match, resolved | P1 |
| OW-R08 | `priya nair`, `PRIYA NAIR` | both | resolved with stored display name `Priya Nair` | P1 |
| OW-R09 | `Priya M.` | attendees Priya Nair, Priya Shah | cue matches nobody → unresolved (candidates both or empty; document) | P1 |
| OW-R10 | `Rahul` | Rahul Mehta, Rahul Verma | unresolved, candidates both | P1 |
| OW-R11 | `Rahul V.` | same | Rahul Verma | P1 |
| OW-R12 | `@anita` | attendee Anita Rao | resolved (@ stripped) | P1 |
| OW-R13 | `Anita,` / `Anita.` / `Anita (design)` | Anita Rao | resolved (punctuation/parens stripped) | P1 |
| OW-R14 | `Anita` | no attendee list; global has one Anita | resolved, source=global | P1 |
| OW-R15 | `Priya` | no attendee list; global has both | unresolved | P1 |
| OW-R16 | `Karan` | attendees present but Karan absent; global has one Karan | global fallback → resolved source=global | P1 |
| OW-R17 | `Zed` | nowhere | unresolved, candidates `[]`; reported | P1 |
| OW-R18 | Attendee list contains 2 Priyas; owner `Priya`; global has also Priya Rao | attendee step ambiguous → unresolved (global not used to override ambiguity); document | P2 |
| OW-R19 | Cue narrows to one in attendee step even if global has more | resolved source=initial | P2 |
| OW-R20 | `Zoë` vs attendee `Zoe Müller` / `Zoë Müller` | accent-insensitive match; display keeps stored spelling | P1 |
| OW-R21 | `anne-marie` vs `Anne-Marie Lee`; `Anne` vs `Anne-Marie Lee` | hyphenated name whole-token: first matches, `Anne` does not | P1 |
| OW-R22 | Multi-word first name (`Mary Ann Lee` attendee, owner `Mary`) | whole-token rule; documented outcome | P2 |
| OW-R23 | Two attendees identical full name duplicated in list | treated as one person | P2 |
| OW-R24 | Raw owner full name not in attendees but in global set | exact full-name match resolves | P1 |
| OW-R25 | Raw owner full name unknown anywhere (`Bob Stone`) | defined: unresolved with empty candidates, or resolved as new name; document | P2 |
| OW-R26 | Owner with leading/trailing whitespace, tabs, NBSP | normalised | P2 |
| OW-R27 | Raw text always preserved (`raw_text`) in every state | equals input | P1 |
| OW-R28 | Owner longer than e.g. 10 KB / control chars | no crash | P2 |
| OW-R29 | Case: `PRIYA N.` | resolves | P2 |
| OW-R30 | Initial cue with several attendees sharing initial (Priya Nair, Priya Nagar; `Priya N.`) | still ambiguous → unresolved | P1 |
| OW-R31 | Resolved full name is identity; two Priyas' identical tasks have different owner identity | never conflated (FR-O6) | P1 |

## 2. Unassigned

| ID | Raw | Expected | Pri |
|---|---|---|---|
| OW-U01 | `Everyone`, `Team`, `All`, `Someone`, `TBD`, `Anyone`, `N/A` | unassigned, raw kept | P1 |
| OW-U02 | Case variants `EVERYONE`, `tbd`, `N/a` | unassigned | P1 |
| OW-U03 | null / empty / whitespace | unassigned, raw null or empty | P1 |
| OW-U04 | With punctuation `Everyone:`, `@team`, `TBD.` | unassigned | P2 |
| OW-U05 | Placeholder list is a configurable constant | changing it changes behaviour | P2 |
| OW-U06 | A person whose real first name equals a placeholder (`All`, `Anyone`) listed as attendee | unassigned wins (documented) | P2 |
| OW-U07 | `Everyone except Sam` / `Team A` | not exact placeholder; falls to name logic → unresolved; no crash | P2 |
| OW-U08 | Unassigned never gets email-derivable state | `followup` interplay (see followup tests) | P1 |

## 3. `assign`

| ID | Case | Expected | Pri |
|---|---|---|---|
| OW-A01 | assign unresolved item `"Priya Nair"` | state resolved, source=assign, raw_text kept | P1 |
| OW-A02 | assign unassigned item | allowed | P1 |
| OW-A03 | assign already-resolved item | allowed; prints old → new | P1 |
| OW-A04 | unknown id | error, store byte-identical | P1 |
| OW-A05 | name `priya  nair` (case, double spaces, padding) matching known | known spelling `Priya Nair` used | P1 |
| OW-A06 | name with accents differing from known (`Priya Náir`) | known spelling used | P2 |
| OW-A07 | unknown full name `Jane Doe` | accepted; warning "no email can be derived reliably" | P1 |
| OW-A08 | single-token name `Priya` as full name | rejected/warned (not a full name); document | P1 |
| OW-A09 | empty / whitespace name | usage error | P1 |
| OW-A10 | assignment survives re-ingest, no duplicate item | owner retained; item count same | P1 |
| OW-A11 | assign makes two items exact duplicates | merged; lower id survives; other id aliased (see dedupe/store) | P1 |
| OW-A12 | id case-insensitive `a-0007` | accepted | P2 |
| OW-A13 | assign then assign different name | latest wins | P2 |
| OW-A14 | assign to a name also in known-names registry with different first name than raw (raw `Priya`, assign `Rahul Mehta`) | accepted as explicit correction; output echoes | P2 |
| OW-A15 | Override wins over later ingest-time resolution even if a new attendee list would resolve differently | override retained | P1 |

## 4. Query helpers

| ID | Case | Expected | Pri |
|---|---|---|---|
| OW-Q01 | `matches_owner_filter(resolved Priya Nair, "Priya Nair")` | full-name match | P1 |
| OW-Q02 | same with `priya nair` / accent variants | match | P1 |
| OW-Q03 | `"Priya"` vs Priya Nair, Priya Shah, unresolved Priya | all three match; kind reported (first-name) | P1 |
| OW-Q04 | `"Priya"` vs Rahul | no match | P1 |
| OW-Q05 | `"Pri"` partial | no match (no prefix matching) | P1 |
| OW-Q06 | `"unassigned"` vs Everyone/TBD items | match | P1 |
| OW-Q07 | `"unassigned"` vs resolved item | no | P1 |
| OW-Q08 | `"unresolved"` vs unresolved items | match | P1 |
| OW-Q09 | `"Priya Nair"` vs unresolved `Priya` | no match (full-name query does not claim ambiguous items) | P1 |
| OW-Q10 | query with padding/uppercase `"  UNASSIGNED "` | normalised | P2 |
| OW-Q11 | a person literally named "Unassigned" | documented collision | P2 |
| OW-Q12 | `candidates_for_first_name("Priya")` | [Priya Nair, Priya Shah], sorted deterministically | P1 |
| OW-Q13 | `candidates_for_first_name("zed")` | `[]` | P1 |
| OW-Q14 | case/accent-insensitive candidates | works | P2 |

## 5. Known-names registry

| ID | Case | Expected | Pri |
|---|---|---|---|
| OW-K01 | Registry built from all attendee lists across notes | contains all four sample names | P1 |
| OW-K02 | Duplicates across notes (case/accents) | one entry | P1 |
| OW-K03 | Persisted in store; `assign` / `followup` work without re-reading notes | yes | P1 |
| OW-K04 | Deleting a note and re-ingesting does not remove names (no delete op) | retained | P2 |
| OW-K05 | Deterministic ordering | sorted | P2 |

## 6. Acceptance (spec)

- Standup with only Priya Shah → `Priya` = Priya Shah.
- 09-30 offsite: `Priya` unresolved (both candidates); `Priya N.` → Priya Nair.
- `Everyone` / `TBD` / `Someone` / `Team` → unassigned, raw preserved.
- `2026-09-23-standup.md` (no attendees) → global fallback; ambiguous names stay unresolved.
- `assign <id> "Priya Nair"` persists across re-ingest. Unknown id → error, no change.
