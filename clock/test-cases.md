# Test cases: clock

Source: clock/spec.md.

## 1. Resolution order

| ID | Setup | Expected | Pri |
|---|---|---|---|
| CK-R01 | `--today 2026-10-05`, no env | 2026-10-05 | P1 |
| CK-R02 | env `ACTIONTRACK_TODAY=2026-11-01`, no flag | 2026-11-01 | P1 |
| CK-R03 | flag `2026-10-05` AND env `2026-11-01` | flag wins | P1 |
| CK-R04 | neither | system local date (compare against a captured `date` ± midnight tolerance) | P1 |
| CK-R05 | env set to empty string | treated as unset (document) or invalid; must not crash | P2 |
| CK-R06 | flag invalid + env valid | exit 2 (no silent fallback to env) | P1 |
| CK-R07 | env invalid, flag absent | exit 2 with message naming the env variable | P1 |
| CK-R08 | env invalid but flag valid | flag used; env not validated (or ignored) — document | P2 |

## 2. Validation

| ID | Input | Expected | Pri |
|---|---|---|---|
| CK-V01 | `5/10/2026` | exit 2, usage message | P1 |
| CK-V02 | `2026-10-5`, `2026-1-05` (no zero-pad) | rejected (strict ISO) | P1 |
| CK-V03 | `2026-02-30`, `2026-04-31`, `2026-13-01`, `2026-00-01`, `2026-01-00` | rejected | P1 |
| CK-V04 | `2026-02-29` rejected; `2028-02-29` accepted | leap-year correctness | P1 |
| CK-V05 | `2026-10-05T10:00:00`, `2026-10-05 `, ` 2026-10-05`, `20261005` | rejected (whitespace trimming: document) | P1 |
| CK-V06 | `abc`, empty `""`, `--today` with no value | exit 2 | P1 |
| CK-V07 | Far-past `1900-01-01` / far-future `2999-12-31` / `0001-01-01` | accepted (demos allowed), no crash | P2 |
| CK-V08 | Unicode digits (`２０２６-10-05`), `+2026-10-05` | rejected | P2 |
| CK-V09 | `--today` repeated twice | defined behaviour (last wins or usage error), documented | P2 |
| CK-V10 | Invalid value never falls back to system date | assert exit code and no store change | P1 |

## 3. Behaviour guarantees

| ID | Case | Expected | Pri |
|---|---|---|---|
| CK-B01 | Same override run twice | identical output bytes | P1 |
| CK-B02 | `today()` called many times across a simulated midnight rollover (mock system clock) | same value for whole run (cached) | P1 |
| CK-B03 | Value is a date without time component | no time fields exposed | P1 |
| CK-B04 | Override note "using today = <date> (override)" shown when override used; absent when real date | header shows | P2 |
| CK-B05 | `list` and `followup` headers include resolved date when overridden | present | P1 |
| CK-B06 | Static check: no module other than `clock/` reads the system date/time (grep for date/now APIs outside clock, dates, and tests) | none found | P1 |
| CK-B07 | System timezone changes (TZ=UTC vs TZ=Pacific/Kiritimati) near midnight | uses local date; documented | P2 |
| CK-B08 | Override note goes to stdout/stderr consistently and does not break piped `list` parsing | defined | P2 |

## 4. Consumers (overdue boundary)

| ID | Case | Expected | Pri |
|---|---|---|---|
| CK-C01 | `--today 2026-10-05`, item due 2026-10-02 | overdue | P1 |
| CK-C02 | item due 2026-10-05 | not overdue (strict) | P1 |
| CK-C03 | item due 2026-10-06 | not overdue | P1 |
| CK-C04 | `dates/` resolution unaffected by `--today` | same results with different `--today` | P1 |
