# Module spec: dedupe

Source: requirements.md 5.4 (FR-U1–U4), D6, D14, FR-O6, 6.1.

## 1. Purpose

Decides which items are the same work. Merges **exact** duplicates only, and flags **possible** duplicates (reworded or differently dated) without merging or closing them. Removing silently-hidden open work is worse than a visible near-duplicate.

## 2. Normalisation (the one rule, used everywhere)

`normalise(task)`:

1. Casefold.
2. Collapse all whitespace runs to one space; trim.
3. Strip trailing punctuation (`. , ; : ! -`).

Nothing else: no stemming, no stop-word removal, no due-date stripping. The same helper is used by `store/` for occurrence identity (D13). Defined once, shared.

## 3. Exact duplicate (FR-U1)

Two occurrences are exact duplicates when **all** hold:

- both owners are **resolved** and have the same full name (case/accent-insensitive), and
- `normalise(task)` is identical.

Result: one merged item listing every occurrence (meeting) it appeared in. Unresolved and unassigned items are never merged, because identity of the person is unknown: unresolved "Priya" + unresolved "Priya" in different notes stay separate until assigned. (Within a single source file identical lines with identical raw owner are already the same occurrence by D13.)

Examples: "Sam to confirm cloud budget" in 09-01, 09-15, 09-22 → one item, three meetings; the latest ticked `[x]` closes it (status rules below).

## 4. Not duplicates (FR-U4, FR-O6)

- Same task under different people sharing a first name (Priya Nair vs Priya Shah): never merged.
- Same task, different resolved owners: never merged.
- Different normalised text: never merged, even if only a due phrase differs.

## 5. Possible duplicates (FR-U2)

Flag `possible_duplicate` on both items, with a reference to the other id, when:

- same resolved owner (or both with the same first name where unresolved) **and**
- task similarity is high but not exact (e.g. token-set overlap above a threshold, or one normalised text contains the other after removing owner/due words).

Known sample cases: "Priya to send revised quote" vs "Priya N. … by Friday"; "Karan to freeze invoice edits from 9 Oct" repeated with variations.

- The similarity function and threshold are a design decision, but must be deterministic, symmetric and documented (NFR-4).
- Prefer false negatives over false positives: noisy flags erode trust. Items are never auto-merged or auto-closed on a near match (D6).
- Flags appear in `list` output and in the ingest report (`possible_duplicate`).

## 6. Status resolution for merged items (FR-U3, D14)

Order of precedence:

1. A `done` command (sticky, always wins).
2. An item already done is never reopened by a later open copy; emit `reappeared_open_after_done` instead.
3. Otherwise the occurrence with the latest meeting date decides. Unknown meeting dates rank earliest. Ties on date: prefer `done`.

## 7. Due date and wording of merged items

Task text and due date shown come from the latest occurrence by meeting date (unknown-date occurrences lowest). All earlier phrases remain available in the occurrence list for traceability (7.5).

## 8. Interface

```
group(occurrences, owners) -> { groups: Item[] , flags: Flag[] }
find_possible_duplicates(items) -> Pair[]
normalise(task) -> string
```

Runs over the whole store after each ingest and after `assign` (since resolving an owner can create a new exact match).

## 9. Acceptance checks

- Sam's cloud-budget item appears once with three source meetings.
- Same text for Priya Nair and Priya Shah → two items (acceptance 7).
- Reworded Priya quote items stay separate and both show `possible_duplicate`.
- Later `[x]` closes only an exact match; a near-match stays open.
- Re-running dedupe is idempotent.

## 10. Out of scope

Semantic/LLM matching, auto-closing near matches, manual merge command.
