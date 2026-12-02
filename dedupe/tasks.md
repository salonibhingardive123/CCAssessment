# Tasks: dedupe

Plan: dedupe/plan.md. Spec: dedupe/spec.md. Tests: dedupe/test-cases.md.

## A. Design decisions

- [ ] **DD-T01** Record decisions in plan section 3: casefold semantics, similarity function and threshold, tiny-token guard, unresolved/resolved flagging rule, ordering tie-breaks. (DD-N08, N12, N13, P07-P09, P12, E14)

## B. `normalise` (build first; shared with store)

- [ ] **DD-T02** Implement `normalise(task)`: casefold, collapse whitespace (incl. unicode), strip trailing punctuation set. (DD-N01-N05, N08, N12)
- [ ] **DD-T03** Guarantees: idempotent, empty/punctuation-only safe, no stemming/stop-words/due stripping. (DD-N06, N07, N09, N10, N13)
- [ ] **DD-T04** Export for `store/` identity key and add test proving same function is used. (DD-N11)

## C. Exact grouping

- [ ] **DD-T05** Group key from resolved full name (folded) + `task_norm`; unresolved/unassigned never merged. (DD-E01-E10)
- [ ] **DD-T06** Handle same-file duplicates and different raw owners resolving to same person. (DD-E12, E13, E15)
- [ ] **DD-T07** Deterministic occurrence ordering (meeting date, then file name, then line). (DD-E14, F05)
- [ ] **DD-T08** Merged item fields: wording and due from latest occurrence, unknown date lowest, earlier phrases retained. (DD-F01-F04)
- [ ] **DD-T09** Status resolution function: command > sticky done > latest date > tie prefers done; emit `reappeared_open_after_done`. (DD-S01-S09)
- [ ] **DD-T10** Merge after `assign`: lower id survives, alias recorded via store. (DD-E11, I02, I03) Needs `store/`.

## D. Possible duplicates

- [ ] **DD-T11** Implement tokenizer and similarity function (symmetric, deterministic) removing owner/due tokens; document threshold. (DD-P03, P04, P07, P12)
- [ ] **DD-T12** Candidate bucketing by owner; pair generation without self-pairs or duplicates; flag both items with cross reference. (DD-P01, P02, P05, P06, P08-P11, P13)
- [ ] **DD-T13** Ensure near-matches are never merged or closed; surface flags to list/report. (DD-P14, P15)
- [ ] **DD-T14** Performance check with 1000 items. (DD-P16)

## E. Interface and idempotence

- [ ] **DD-T15** Public API: `group`, `find_possible_duplicates`, `normalise`; empty/single input handling. (DD-I04, I05)
- [ ] **DD-T16** Idempotence and input-order independence tests; stable ids. (DD-I01, I03, I06)

## F. Tests

- [ ] **DD-T17** Unit tables for sections 1-6 (P1 first).
- [ ] **DD-T18** Property tests: normalise idempotence, symmetry, shuffle invariance.
- [ ] **DD-T19** Sample-fixture acceptance: Sam cloud-budget x3 merged; Priya Nair/Shah separate; Priya quote variants flagged and unmerged; Karan freeze flagged. (spec section 9)
- [ ] **DD-T20** Integration: assign -> re-run -> merge (TS-X01); reword after done raises flag (TS-X02).

## G. Done when

- [ ] All P1 cases green; threshold documented; no noisy flags on sample beyond expected pairs.
