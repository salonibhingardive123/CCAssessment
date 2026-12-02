# Test cases: store

Source: store/spec.md. Each test uses a fresh temp data file.

## 1. `upsert_occurrences`

| ID | Case | Expected | Pri |
|---|---|---|---|
| ST-U01 | Insert new occurrences | counts `new=N`; ids `A-0001…` sequential | P1 |
| ST-U02 | Re-upsert same list | `unchanged=N`, new=0; file bytes identical | P1 |
| ST-U03 | Same occurrence with changed due/meeting date/line | `updated`, same id | P1 |
| ST-U04 | Task reworded in note | new identity → new item/occurrence; old retained (not deleted) | P1 |
| ST-U05 | Same file + same text, different raw owner text | different identity | P1 |
| ST-U06 | Same text, different file | different occurrence; merges via group if same owner | P1 |
| ST-U07 | Identity independent of resolved owner (assign then re-upsert) | no new item | P1 |
| ST-U08 | Identity key normalisation: case/whitespace/trailing punctuation in task | same identity | P1 |
| ST-U09 | Identity key ambiguity: file `a`+owner `b c` vs file `a b`+owner `c` | keys do not collide (separator/escaping) | P1 |
| ST-U10 | Duplicate occurrences within a single upsert batch | one occurrence | P1 |
| ST-U11 | Empty batch | no change, no write | P2 |
| ST-U12 | Open occurrence for done item | counts `reappeared_open_after_done`; item stays done | P1 |
| ST-U13 | `[x]` occurrence for new item | created as done, done_via=checked | P1 |
| ST-U14 | `[x]` for item already done by command | no change; done_via stays command | P1 |
| ST-U15 | Occurrence with null meeting date | stored; confidence none | P2 |
| ST-U16 | Very long task text / unicode / emoji | round-trips | P2 |

## 2. Reads

| ID | Case | Expected | Pri |
|---|---|---|---|
| ST-G01 | `get(id)` existing | item | P1 |
| ST-G02 | `get` unknown | "not found" result (no exception) | P1 |
| ST-G03 | id case-insensitive `a-0007` | resolves | P1 |
| ST-G04 | malformed ids (`7`, `A-`, `A-0007x`, empty) | not found | P1 |
| ST-G05 | `all()` ordering deterministic by id | yes | P1 |
| ST-G06 | `find(filter)` by status/owner | correct subset | P2 |
| ST-G07 | Alias id resolves to surviving item | yes | P1 |

## 3. `mark_done`

| ID | Case | Expected | Pri |
|---|---|---|---|
| ST-D01 | open → done | status done, done_via=command; returns old/new | P1 |
| ST-D02 | already done (by command) | "already done", no change, bytes identical | P1 |
| ST-D03 | already done via `[x]` | "already done (checked)", no change | P1 |
| ST-D04 | unknown id | not found; file bytes identical | P1 |
| ST-D05 | done then re-ingest with `[ ]` | stays done; reappear flag recorded | P1 |
| ST-D06 | done on merged item | whole item done | P1 |
| ST-D07 | done on alias id | resolves to survivor | P2 |
| ST-D08 | No code path transitions done → open | static/property test across operations | P1 |
| ST-D09 | done then later occurrence added (new meeting) with open | stays done | P1 |

## 4. `set_owner`

| ID | Case | Expected | Pri |
|---|---|---|---|
| ST-O01 | assign persists to owner_override | item resolved, source=assign | P1 |
| ST-O02 | re-ingest after assign | no new item, owner retained | P1 |
| ST-O03 | unknown id | error; bytes identical | P1 |
| ST-O04 | override wins over ingest-time resolution | yes | P1 |
| ST-O05 | assign makes two items mergeable | lower id survives; other aliased; neither id reused or dropped | P1 |
| ST-O06 | merging with done on one side | merged result done | P1 |

## 5. Groups / merging

| ID | Case | Expected | Pri |
|---|---|---|---|
| ST-M01 | Same resolved owner + same normalised task → one item, N occurrences | yes | P1 |
| ST-M02 | Two Priyas same text → 2 items | yes | P1 |
| ST-M03 | `rebuild_groups()` idempotent | bytes identical on second run | P1 |
| ST-M04 | Ids retained when occurrences added to group | yes | P1 |
| ST-M05 | Item vanishes from notes then returns | same identity/id; not recycled | P2 |

## 6. Status precedence

| ID | Case | Expected | Pri |
|---|---|---|---|
| ST-P01 | command beats everything | done | P1 |
| ST-P02 | exact duplicates conflicting, no command: latest meeting date | per date | P1 |
| ST-P03 | unknown meeting date = earliest | yes | P1 |
| ST-P04 | tie → done | yes | P1 |
| ST-P05 | ingest alone can never produce open from done | yes | P1 |

## 7. Persistence

| ID | Case | Expected | Pri |
|---|---|---|---|
| ST-F01 | Missing store file | treated as empty; first write creates it | P1 |
| ST-F02 | Corrupt JSON/truncated file | exit 1 with path; file not overwritten (bytes unchanged) | P1 |
| ST-F03 | Zero-byte file | corrupt-or-empty handled per documented rule; not silently overwritten | P1 |
| ST-F04 | Schema version newer than supported | refuse with clear message; unchanged | P1 |
| ST-F05 | Schema version missing / older | migrate or refuse; documented | P2 |
| ST-F06 | Atomic write: simulate failure before rename | original file intact; no temp file left (or cleaned) | P1 |
| ST-F07 | Simulate crash mid-run in ingest (exception at file k) | store byte-identical to before | P1 |
| ST-F08 | Deterministic serialisation: same state built via different insert orders | identical bytes | P1 |
| ST-F09 | Re-ingest unchanged folder | bytes identical | P1 |
| ST-F10 | `--data` custom path, nested non-existent directory | created or clear error | P1 |
| ST-F11 | Data path is a directory / unwritable / read-only | exit 1 clear message | P1 |
| ST-F12 | Default location: fixed in working directory; two cwds → two stores | yes | P2 |
| ST-F13 | Human-inspectable format (text, stable key order) | check | P2 |
| ST-F14 | Unicode names round-trip; BOM/CRLF in store file | handled | P2 |
| ST-F15 | Concurrent run (two processes) | no corruption (lock or last-writer atomic); documented | P2 |
| ST-F16 | Stale temp file from a previous crash | ignored/cleaned | P2 |
| ST-F17 | Disk full simulation | error, original intact | P2 |

## 8. Ids

| ID | Case | Expected | Pri |
|---|---|---|---|
| ST-I01 | Sequential zero-padded, assigned in deterministic order (filename sort, line order) | yes | P1 |
| ST-I02 | Ids never recycled even if item disappears | yes | P1 |
| ST-I03 | Counter beyond 9999 | `A-10000`, no overflow/collision | P2 |
| ST-I04 | Same folder ingested in two environments → same ids | yes | P1 |
| ST-I05 | Id counter persisted; survives restart | yes | P1 |

## 9. Registry, privacy

| ID | Case | Expected | Pri |
|---|---|---|---|
| ST-K01 | `register_names` / `known_names` persisted, de-duplicated | yes | P1 |
| ST-K02 | No network access (static/sandbox check) | none | P2 |
| ST-K03 | Two Priyas' identical tasks stay separate | yes (FR-U4) | P1 |
