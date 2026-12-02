# Test cases: dedupe

Source: dedupe/spec.md.

## 1. `normalise(task)`

| ID | Input | Expected | Pri |
|---|---|---|---|
| DD-N01 | `Confirm Cloud Budget` | `confirm cloud budget` | P1 |
| DD-N02 | `  confirm   cloud\tbudget \n` | single spaces, trimmed | P1 |
| DD-N03 | trailing `.` `,` `;` `:` `!` `-` (`budget.`, `budget!!`, `budget -`, `budget.;`) | all stripped | P1 |
| DD-N04 | internal punctuation kept (`ship v2.0, today`) | only trailing stripped | P1 |
| DD-N05 | leading punctuation kept | unchanged | P2 |
| DD-N06 | no stemming, no stop-word removal (`sends` vs `send`, `the`) | not equal | P1 |
| DD-N07 | due phrase not stripped (`send quote by Friday` ≠ `send quote`) | distinct | P1 |
| DD-N08 | casefold edge: `Straße` / `STRASSE`; Turkish dotted İ | casefold semantics documented | P2 |
| DD-N09 | empty / whitespace-only / punctuation-only | returns `""`, no crash | P1 |
| DD-N10 | idempotent: `normalise(normalise(x)) == normalise(x)` | true (property test) | P1 |
| DD-N11 | store identity (D13) uses this exact function | same output as store | P1 |
| DD-N12 | non-breaking space / unicode whitespace collapsed | collapsed | P2 |
| DD-N13 | accents are not stripped from task text (`café` ≠ `cafe`) | distinct (document) | P2 |

## 2. Exact duplicates

| ID | Case | Expected | Pri |
|---|---|---|---|
| DD-E01 | "Sam to confirm cloud budget" in 09-01, 09-15, 09-22, same resolved owner | 1 item, 3 occurrences/meetings | P1 |
| DD-E02 | Same but casing/whitespace/trailing punctuation differs | merged | P1 |
| DD-E03 | Same owner via different raw text (`Sam` vs `Sam Lee`) both resolved to Sam Lee | merged | P1 |
| DD-E04 | Owner match accent/case-insensitive (`Zoë Müller` vs `Zoe Muller`) | merged | P1 |
| DD-E05 | Same task, Priya Nair vs Priya Shah | 2 items, never merged | P1 |
| DD-E06 | Same task, different resolved owners | not merged | P1 |
| DD-E07 | Different normalised text (only due phrase differs) | not merged | P1 |
| DD-E08 | Both owners unresolved `Priya` in different notes | not merged until assigned | P1 |
| DD-E09 | Both unassigned `Everyone` same text in different notes | not merged | P1 |
| DD-E10 | Resolved + unresolved same first name & text | not merged | P1 |
| DD-E11 | After `assign` makes two unresolved items the same person | merge on re-run; lower id survives; alias retained | P1 |
| DD-E12 | Identical lines within one file, same raw owner | one occurrence (D13), not two | P1 |
| DD-E13 | Identical lines in one file, different raw owner text that resolves to same person | merged group, 2 occurrences | P2 |
| DD-E14 | Three-way merge ordering: occurrences listed by meeting date, ties by file name | deterministic | P2 |
| DD-E15 | Two occurrences in same file with identical text but different line | handled per D13 identity | P2 |

## 3. Possible duplicates

| ID | Case | Expected | Pri |
|---|---|---|---|
| DD-P01 | "Priya to send revised quote" vs "Priya N. send revised quote by Friday", same resolved owner | both flagged `possible_duplicate`, referencing each other; not merged | P1 |
| DD-P02 | "Karan to freeze invoice edits from 9 Oct" repeated with variations | flagged, not merged | P1 |
| DD-P03 | Symmetry: `find_possible_duplicates(a,b)` equals with (b,a) | same pair set | P1 |
| DD-P04 | Determinism: shuffled input order | same flags and pairs | P1 |
| DD-P05 | Different owners, similar text | not flagged | P1 |
| DD-P06 | Same owner, unrelated text | not flagged (prefer false negatives) | P1 |
| DD-P07 | Similarity exactly at threshold / just below (boundary) | flagged at ≥ threshold only (per documented rule) | P1 |
| DD-P08 | Both unresolved with same first name and similar text | flagged | P2 |
| DD-P09 | Unresolved Priya vs resolved Priya Nair, similar text | per spec ("same first name where unresolved"): documented outcome | P2 |
| DD-P10 | Item already exact-merged is not flagged against itself | no self-pair | P1 |
| DD-P11 | Three mutually similar items | all pairs flagged, no duplicates in pair list | P2 |
| DD-P12 | Very short tasks (`ok`, `x`) | no spurious flag (guard on tiny token sets) | P2 |
| DD-P13 | Empty task text items | no crash, no flag | P2 |
| DD-P14 | Near-match never auto-closed: later `[x]` on one variant leaves the other open | other stays open | P1 |
| DD-P15 | Flags surface in list output and ingest report | present | P1 |
| DD-P16 | Large store (1000 items) performance of pairwise check | completes in acceptable time | P2 |

## 4. Status resolution (merged items)

| ID | Case | Expected | Pri |
|---|---|---|---|
| DD-S01 | `done` command then later open copy | stays done; `reappeared_open_after_done` | P1 |
| DD-S02 | Latest occurrence `[x]`, earlier open | done | P1 |
| DD-S03 | Latest occurrence open, earlier `[x]` | item already done is never reopened; emit `reappeared_open_after_done` | P1 |
| DD-S04 | Open, open, `[x]` over three meetings | done | P1 |
| DD-S05 | Same meeting date, one done one open | done (tie → done) | P1 |
| DD-S06 | Unknown meeting date occurrence `[x]` vs dated open | unknown ranks earliest → dated open decides, but done never reopened rule; verify outcome follows spec precedence | P1 |
| DD-S07 | All unknown dates, conflicting | tie → done | P2 |
| DD-S08 | Near-match `[x]` | closes nothing else | P1 |
| DD-S09 | `done` command beats later-dated open occurrence | done | P1 |

## 5. Merged item fields

| ID | Case | Expected | Pri |
|---|---|---|---|
| DD-F01 | Task wording and due come from latest-by-meeting-date occurrence | yes | P1 |
| DD-F02 | Unknown-date occurrence has lowest priority for wording | yes | P1 |
| DD-F03 | Earlier due phrases remain in occurrence list | yes | P1 |
| DD-F04 | Latest occurrence has no due, earlier had one | shows no due date (latest decides); earlier still traceable | P2 |
| DD-F05 | Two occurrences same meeting date: tie-break deterministic (file name, line) | deterministic | P2 |

## 6. Interface / idempotence

| ID | Case | Expected | Pri |
|---|---|---|---|
| DD-I01 | `group()` run twice | identical result (idempotent) | P1 |
| DD-I02 | Run after each ingest and after `assign` | new exact match appears after assign | P1 |
| DD-I03 | Ids stable when occurrences added to group | existing id kept | P1 |
| DD-I04 | Empty input | `{groups: [], flags: []}` | P1 |
| DD-I05 | Single occurrence | one item, no flags | P1 |
| DD-I06 | Input order shuffled | same groups/ids/flags | P1 |
