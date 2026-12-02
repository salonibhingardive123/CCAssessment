# Plan: store

Sources: store/spec.md, store/test-cases.md.

## 1. Goal

Single source of truth: persist occurrences, items, ids, done/owner overrides and known names. Guarantee atomic, deterministic writes, stable never-recycled ids, sticky done, and byte-identical file on failure or no-op re-ingest.

## 2. Dependencies and order

- Depends on: `dedupe/` (`normalise`, `group`, status precedence), `owners/` (Owner type, override semantics).
- Consumed by: `ingest/`, `list/`, `followup/`, `cli/`.
- Build after `dedupe.normalise` and `owners` types; before `ingest`.

## 3. Design decisions to fix

| Topic | Proposed decision | Cases |
|---|---|---|
| File format | Pretty-printed JSON, stable key order, LF, UTF-8 no BOM | ST-F13, F14 |
| Default location | `./actiontrack-data.json` in cwd; `--data` overrides | ST-F12 |
| Identity key encoding | Length-prefixed or JSON-array encoding of (file, raw_owner, task_norm) to avoid collisions; **file = base name** (document: path-independent) | ST-U09, IN-R10 |
| Id format | `A-` + zero-pad 4, grows past 9999 | ST-I03 |
| Alias map | `aliases: {old_id: surviving_id}` in the store | ST-G07, O05 |
| Zero-byte file | Treated as corrupt (error exit 1, not overwritten) | ST-F03 |
| Schema version | integer; newer refuses; older = migrate when needed (v1 only now, refuse unknown) | ST-F04, F05 |
| Concurrency | Optional lock file; documented last-writer-wins via atomic rename | ST-F15 |
| Temp file | Same directory, unique name, cleaned up on failure; stale ones ignored | ST-F06, F16 |
| Missing parent dir for `--data` | Create it; error clearly if impossible | ST-F10 |

## 4. Approach

1. **Data model** per spec: Occurrence, Item, owner_override, known_names, id counter, aliases, done overrides, schema_version.
2. **Load/save layer**: `load(path)` (missing -> empty; corrupt/zero/newer -> typed error with path), `save(state, path)` (serialise deterministically -> temp file -> fsync -> rename). Run-level transaction: operate on an in-memory copy; commit once; skip write when state unchanged (bytes identical).
3. **Identity**: `identity_key(file, raw_owner, normalise(task))` using dedupe's `normalise`.
4. **upsert_occurrences**: insert/update by identity; return counts new/unchanged/updated/reappeared; ids assigned in deterministic order via counter; batch de-dup.
5. **Grouping**: `rebuild_groups()` calls `dedupe.group`; keeps existing ids for groups; lower id survives and alias recorded when two groups merge.
6. **Status rules**: delegate precedence to dedupe; enforce no done -> open transition at the type/API level (no reopen function exists). `mark_done` returns typed result (done / already_done(via) / not_found).
7. **set_owner**: record override keyed by occurrence identity set (so it survives re-ingest and wins over ingest-time resolution); trigger rebuild.
8. **Registry**: `register_names` dedupes folded names, retains first display spelling, sorted.
9. **Lookup**: case-insensitive id parse, strict format, alias resolution; malformed -> not found.

## 5. Test strategy

- Every test uses a fresh temp file (TS-H01). Byte-comparison helper for all "unchanged" assertions.
- Fault injection: failure before rename (ST-F06), exception mid-ingest (ST-F07), disk full simulation (ST-F17).
- Property tests: serialisation independent of insertion order (ST-F08); no op transitions done->open (ST-D08).
- Integration with `ingest` for re-ingest idempotence (ST-F09, IN-R01).

## 6. Risks

- Identity key semantics drive many behaviours (assign, reword). Mitigate by testing ST-U03-U09 early.
- Alias handling complexity on merges. Mitigate with dedicated tests ST-O05, ST-G07, TS-X01.
- Windows rename-over-existing and file locking behaviour: use platform-safe atomic replace and test on Windows.

## 7. Definition of done

All P1 cases pass on Windows and POSIX; failing commands leave the file byte-identical; sample acceptance (re-ingest identical, done survives, assign survives) verified.
