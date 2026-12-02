# Plan: owners

Sources: owners/spec.md, owners/test-cases.md.

## 1. Goal

Classify each raw owner string as resolved / unresolved / unassigned, never conflating people who share a first name; implement `assign` logic and query helpers; maintain the known-names registry contract.

## 2. Dependencies and order

- Depends on: `dedupe/` shared `normalise` is NOT needed here; needs a shared **name-normalisation helper** (casefold + accent-insensitive compare). Persistence of the registry/override is `store/`.
- Consumed by: `ingest/` (resolve), `store/` (set_owner semantics), `dedupe/` (identity = resolved full name), `list/` (`matches_owner_filter`), `followup/` (`candidates_for_first_name`, target resolution).
- Build after `parser` shape is fixed; before `store`, `dedupe`, `ingest`.

## 3. Design decisions to fix

| Topic | Proposed decision | Cases |
|---|---|---|
| Cue matches nobody (`Priya M.`) | unresolved, candidates = same-first-name people | OW-R09 |
| Attendee step ambiguous but global has more | Unresolved; global never overrides ambiguity | OW-R18 |
| Unknown full name (`Bob Stone`) | unresolved, empty candidates | OW-R25 |
| Multi-word first names (`Mary Ann Lee`, owner `Mary`) | Whole-token compare: first token of full name is the first name (`Mary`); document | OW-R22 |
| Hyphenated names | Whole token: `Anne` does not match `Anne-Marie` | OW-R21 |
| Placeholder vs real name (`All`) | Unassigned wins | OW-U06 |
| `assign` with single-token name | Rejected with usage error (not a full name) | OW-A08 |
| `assign` on resolved item | Allowed, echo old -> new | OW-A03 |
| `assign` unknown full name | Accepted with warning (no email derivable reliably) | OW-A07 |
| Person named "Unassigned" | Documented collision; filter keyword wins | OW-Q11 |
| Placeholder list | Configurable constant: everyone, team, all, someone, tbd, anyone, n/a | OW-U05 |

## 4. Approach

1. **Name normalisation helper** `fold(s)`: NFKD, strip combining marks, casefold, collapse whitespace (incl. NBSP). Display name always preserved separately.
2. **Raw cleanup**: strip `@`, trailing punctuation, parenthetical suffix, extract `first` and `cue` (initial `N.`/`N` or surname prefix).
3. **Resolver** `resolve(raw, attendees, global_names, overrides?) -> Owner`: in order: unassigned check -> exact full-name match (attendees, then global) -> attendee first-name match (1 = resolved/attendee; many -> cue filter -> 1 = initial) -> global fallback only when attendee list absent/empty or no attendee matched -> unresolved with candidates.
4. **Identity rule**: full name (folded) is identity; helper `same_person(a, b)`.
5. **Assign**: `normalise_full_name(input, known_names) -> {display, known: bool}`; validation (non-empty, at least two tokens); returns Owner with source `assign`. Persistence/override handled by store.
6. **Query helpers**: `matches_owner_filter(owner, query) -> {match: bool, kind: full|first|unassigned|unresolved}` with keyword normalisation; `candidates_for_first_name(first)` sorted deterministically.
7. **Registry contract**: `register_names` dedupes case/accent-insensitively, keeps first-seen display spelling, sorted output.

## 5. Test strategy

- Table tests for every OW ID; fixtures for people: Priya Nair, Priya Shah, Rahul Mehta, Rahul Verma, Anita Rao, Sam Lee, plus accent/hyphen cases.
- Property test: raw text always preserved; resolver never throws on arbitrary strings (OW-R28).
- Cross-module tests with store/ingest: OW-A04, A10, A11, A15, K03.

## 6. Risks

- Subtle ambiguity rules (global vs attendee). Mitigate by encoding decisions as tests first.
- Accent folding of characters without decomposition (Ł, Ø): shared with followup address derivation; align helper behaviour.

## 7. Definition of done

All P1 cases pass; acceptance scenarios from spec section 7 verified through ingest; decisions documented.
