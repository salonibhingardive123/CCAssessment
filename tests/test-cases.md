# Test cases: tests (acceptance, non-functional and test-suite hygiene)

Source: tests/spec.md. Module-level cases live in each module's own `test-cases.md`; this file covers the end-to-end acceptance criteria (requirements section 9), non-functional checks and the harness rules. Default `today = 2026-10-05`.

## 1. Acceptance (requirements section 9)

| ID | Criterion | Steps | Expected |
|---|---|---|---|
| TS-AC01 | 1. Ingest sample folder | `ingest notes_extracted` | No crash, exit 0; report lists empty file, `scratch.md`, ignored `.txt`, salvaged `untitled.md` |
| TS-AC02 | 2. Look-alikes | ingest incident-review (quoted), security-review (fenced), commented line | zero items from them; listed under skipped look-alikes |
| TS-AC03 | 3. Offsite note | ingest 09-30 offsite | items from checkbox, nested, `*`, `+`, ACTION, table; `Everyone` unassigned; `Priya`/`Rahul` unresolved with candidates |
| TS-AC04 | 4. Re-ingest | ingest twice; `done` one item; ingest again | no new items, store bytes identical, done retained |
| TS-AC05 | 5. Overdue | `list --status overdue --today 2026-10-05` | only open, dated, past-due items |
| TS-AC06 | 6. Followup | `followup <resolved person>` (fake client) | exactly one draft, no send; Overdue then Open sections |
| TS-AC07 | 7. Same first name | `list --owner Priya`, `followup` | Priyas never conflated; same text for two Priyas → two items |
| TS-AC08 | 8. Assign | `assign <id> "Priya Nair"`, re-ingest; `assign bad-id` | owner persists, no duplicate; unknown id exit 1, no change |
| TS-AC09 | 9. Ambiguous followup | `followup Priya` | no draft, non-zero exit, lists both Priyas and unresolved items |
| TS-AC10 | 10. Collision | two people deriving same address | no draft for either |
| TS-AC11 | 11. Date conventions | Friday/Friday, next Tuesday, end of month, weekday mismatch | per `dates` rules |
| TS-AC12 | 12. Filename fallback | no header + dated filename; mismatch | low-confidence; header wins and flagged |
| TS-AC13 | 13. Unassigned | `followup` output | unassigned items listed, not emailed |

## 2. Non-functional

| ID | Case | Expected | Pri |
|---|---|---|---|
| TS-NF01 | NFR-1: ingest of 36-file sample | completes < 5 s | P1 |
| TS-NF02 | NFR-4: sample ingested twice into fresh stores | identical store and report bytes | P1 |
| TS-NF03 | 7.3/D8: static scan for send/forward/reply tool names in all source | none | P1 |
| TS-NF04 | 7.3 runtime: fake client | only `create_draft` called across all followup scenarios | P1 |
| TS-NF05 | 7.1 fuzz: random bytes, 1 MB lines, 1000-level nested lists into `parser` | never throws; no hang | P1 |
| TS-NF06 | 7.1 fuzz: random header/due strings into `dates`, random owners into `owners` | never throw | P2 |
| TS-NF07 | No test depends on real date (run suite with system date faked to 2030 and 2000) | same results | P1 |
| TS-NF08 | No network: run suite with network disabled | passes | P1 |
| TS-NF09 | Windows and Linux path/line-ending parity (CRLF checkout of fixtures) | passes | P2 |
| TS-NF10 | Privacy 7.6: no names/emails in logs outside the Gmail draft call | none | P2 |

## 3. Harness rules

| ID | Rule | Check | Pri |
|---|---|---|---|
| TS-H01 | Fresh temp store per test; no shared state | run tests in random order and in parallel: still pass | P1 |
| TS-H02 | Sample notes read-only; tests copy before mutating | sample checksum unchanged after full run | P1 |
| TS-H03 | Every test sets explicit today | grep/lint | P1 |
| TS-H04 | Test names carry requirement id (`FR-D2 by-friday-on-friday-resolves-next-week`) | lint | P2 |
| TS-H05 | Traceability table (requirement id → tests) leaves no requirement without a test | script fails on gaps | P1 |
| TS-H06 | Failing output shows input, expected, actual in plain text | forced-failure inspection | P2 |
| TS-H07 | Golden files exist beside fixtures; update workflow documented | yes | P2 |
| TS-H08 | Fixtures cover: header variants, YAML, each checkbox style, tables, quoted/fenced/commented, CRLF, BOM, empty, binary, no-header, two Priyas + two Rahuls | present | P1 |
| TS-H09 | Mutation sanity: deliberately break a rule (e.g., `<` → `<=` in overdue, +7 → +0 for Friday) | at least one test fails | P2 |
| TS-H10 | Suite is not flaky: 20 consecutive runs | all green | P2 |

## 4. Cross-module edge scenarios

| ID | Scenario | Expected |
|---|---|---|
| TS-X01 | Ingest → `assign` makes two items exact duplicates → re-run dedupe | merged; lower id survives; old id alias works with `done` |
| TS-X02 | `done` an item, then change its note to reword the task, re-ingest | old item stays done; new reworded item open; possible-duplicate flag raised |
| TS-X03 | Note with meeting date unknown and relative due phrase | item undated, flagged in report, never overdue in `list`, appears under "no due date" in `followup` |
| TS-X04 | Person with accented name present in two spellings across notes | one person (case/accent-insensitive); address collision logic not triggered by same person |
| TS-X05 | `--today` earlier than all meetings | no overdue items; no crash |
| TS-X06 | `--today` far future | all dated open items overdue |
| TS-X07 | Crash injected during ingest after file k, then clean re-run | final store equals a clean single run |
| TS-X08 | Store written by ingest, read by `list` under different working directory with `--data` | same output |
| TS-X09 | Item with owner unresolved, due overdue: appears in `list --status overdue` flagged unresolved; excluded from any `followup` until assigned | yes |
| TS-X10 | Notes with identical text and owner across two folders ingested sequentially | defined by identity rule (file name + raw owner + text); documented |

## 5. Manual smoke checklist (outside automation)

1. Authorise the real Gmail connector; run `followup` for one resolved person with `--today` fixed.
2. Confirm exactly one draft appears in Drafts, correct recipient, no CC/BCC, no signature.
3. Confirm nothing in Sent.
4. Revoke connector; run again; confirm clear error and no draft.
