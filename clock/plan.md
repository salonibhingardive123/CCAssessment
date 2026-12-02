# Plan: clock

Sources: clock/spec.md, clock/test-cases.md.

## 1. Goal

Single source of "today" for a run: resolved once, cached, passed via run context. No other module reads the system date.

## 2. Build order and dependencies

- Depends on: nothing (leaf module). Consumed by `cli/` (validation, override note), `list/`, `followup/`.
- Build **first** alongside `dates/`; unblocks `list` and `cli`.

## 3. Design decisions to fix

| Decision | Choice | Notes |
|---|---|---|
| Env var name | `ACTIONTRACK_TODAY` | Already used in CL-I05 |
| Empty env string (CK-R05) | Treat as unset | Document |
| Invalid env when flag valid (CK-R08) | Flag wins; env not validated | Document |
| Repeated `--today` (CK-V09) | Usage error | Simpler than last-wins; document |
| Whitespace in value (CK-V05) | Reject (no trimming) | Strict ISO |
| Timezone | System local date | Document (CK-B07) |
| Override note channel (CK-B08) | stderr for ingest/followup; list header goes in the stdout header per list spec | Keep piping safe; confirm with list/cli |

## 4. Approach

1. `parse_iso_date(text)`: strict regex `^\d{4}-\d{2}-\d{2}$` using ASCII digits only, then real-calendar validation (leap years). Return Date or error. Reuse helper in `list/` for `--due-before` if shared utilities are allowed; otherwise duplicate minimal logic in cli.
2. `resolve_today(flag, env, system_clock)`: precedence flag > env > system. Invalid flag -> error (never falls through). Invalid env (flag absent) -> error naming the variable.
3. Cache the resulting Date in the run context at start-up. `today()` returns the cached value with no time component.
4. Provide `is_override` boolean so `cli/` can emit "using today = <date> (override)".
5. Inject the system-clock source as a parameter for testability (mock midnight rollover, TZ cases).

## 5. Test strategy

- Table-driven unit tests for CK-R, CK-V, CK-B, CK-C (consumers cross-checked in `list` suite).
- Static check CK-B06: grep for date/now APIs outside `clock/`, `dates/` and tests (shared with TS-NF03-style lint).
- Mutation sanity: `<` to `<=` in overdue must break CK-C02.

## 6. Risks

- Other modules accidentally calling the system clock. Mitigation: lint check in CI from day one.
- TZ behaviour differs across Windows/Linux. Mitigation: use local date API consistently; test with TZ env variations where supported.

## 7. Definition of done

All P1 cases in clock/test-cases.md pass; static no-system-clock check passes; override note behaviour documented.
