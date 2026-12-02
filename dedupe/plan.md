# Plan: dedupe

Sources: dedupe/spec.md, dedupe/test-cases.md.

## 1. Goal

Merge **exact** duplicates (same resolved owner + same normalised task) into one item; flag **possible** duplicates without merging; resolve merged status and wording deterministically and idempotently.

## 2. Dependencies and order

- Depends on: `owners/` (resolved identity, same-person check); shared `normalise` is defined **here** and imported by `store/` (D13).
- Consumed by: `store/` (`rebuild_groups`), `ingest/` (post-pass), `list`/`followup` (flags).
- Build `normalise` first (store needs it), then grouping after owners and the store data model are fixed.

## 3. Design decisions to fix

| Topic | Proposed decision | Cases |
|---|---|---|
| Casefold semantics | Unicode casefold (`Straße` = `STRASSE`); no accent stripping in task text | DD-N08, N13 |
| Unicode whitespace | Collapsed (incl. NBSP) | DD-N12 |
| Similarity function | Token-set Jaccard on normalised tokens after removing owner name tokens and due words (by/from/on/dates); flag when similarity >= 0.6 AND both have >= 3 tokens (tune against sample, must stay symmetric) | DD-P01-P13 |
| Containment rule | If one token set contains the other after removals, also flag (still >= 3 tokens) | DD-P01 |
| Unresolved vs resolved same first name | Not flagged (prefer false negatives); both-unresolved same first name flagged | DD-P08, P09 |
| Tiny token sets | Never flagged | DD-P12 |
| Occurrence ordering | By meeting date, ties by file name then line | DD-E14, F05 |
| Merged id | Lowest id survives; alias retained (store owns alias map) | DD-E11, I03 |
| Status precedence | Command done > already-done sticky > latest meeting date (unknown earliest) > tie prefers done | DD-S01-S09 |

## 4. Approach

1. `normalise(task)`: casefold -> collapse whitespace -> strip trailing `. , ; : ! -` repeatedly. Idempotent; empty-safe.
2. `group(occurrences, owners)`: compute group key = (folded resolved full name, task_norm) for resolved owners only; unresolved/unassigned occurrences stay singletons (within a file D13 identity already collapses lines).
3. Per group: sort occurrences deterministically; pick wording/due from latest occurrence (unknown date lowest); compute status via precedence function; preserve all occurrences.
4. `find_possible_duplicates(items)`: candidate pairs by same owner key (resolved) or same first name (both unresolved); similarity function; output unique unordered pairs sorted by id; `possible_duplicate` flag with cross reference on both items.
5. Emit events: `possible_duplicate`, `reappeared_open_after_done`.
6. Idempotence: grouping depends only on current occurrence set and overrides; re-running yields identical output; ids assigned by store, never by dedupe.
7. Performance: bucket by owner before pairwise comparison so 1000 items complete quickly.

## 5. Test strategy

- Unit tables for DD-N, E, P, S, F, I.
- Property tests: `normalise` idempotent; `find_possible_duplicates` symmetric and order-independent; group results independent of input order.
- Integration with `store` and `ingest` for assign-driven merges (DD-E11, TS-X01) and sample cases (Sam cloud budget, Priya quote, Karan freeze).
- Threshold boundary test at exactly threshold and just below (DD-P07).

## 6. Risks

- Similarity tuning causing noisy flags: validate against sample notes; document the rule; prefer false negatives.
- Status precedence interplay between `store` and `dedupe`: keep single implementation here, called by store.

## 7. Definition of done

All P1 cases pass; threshold and function documented; sample acceptance (Sam x3 merged, Priyas separate, Priya quote flagged) verified.
