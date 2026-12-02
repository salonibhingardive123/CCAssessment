# Test cases: cli

Source: cli/spec.md. End-to-end via process invocation; capture stdout, stderr, exit code, and store bytes.

## 1. Argument validation (exit 2)

| ID | Command | Expected | Pri |
|---|---|---|---|
| CL-A01 | `actiontrack` (no command) | usage, exit 2 | P1 |
| CL-A02 | unknown command `actiontrack frobnicate` | usage, exit 2 | P1 |
| CL-A03 | `ingest` (missing folder) | exit 2 | P1 |
| CL-A04 | `ingest a b` (extra arg) | exit 2 | P1 |
| CL-A05 | `done` / `done A-0001 A-0002` | exit 2 | P1 |
| CL-A06 | `assign A-0001` (missing name) / `assign` | exit 2 | P1 |
| CL-A07 | `assign A-0001 Priya Nair` (unquoted, extra args) | exit 2 or joined; documented | P2 |
| CL-A08 | `followup` (missing owner) | exit 2 | P1 |
| CL-A09 | `list --status foo` | exit 2 with usage | P1 |
| CL-A10 | `list --due-before 10/05/2026` / `2026-02-30` | exit 2 | P1 |
| CL-A11 | `list --owner` (no value), `--status` (no value) | exit 2 | P1 |
| CL-A12 | unknown flag `list --bogus` | exit 2 | P1 |
| CL-A13 | `--today 5/10/2026` (invalid) | exit 2; no store change | P1 |
| CL-A14 | `--today` missing value | exit 2 | P1 |
| CL-A15 | Validation happens before any work: store and folder untouched | bytes identical | P1 |
| CL-A16 | Global options before/after command (`--today X list`, `list --today X`) | both work (or documented) | P2 |
| CL-A17 | `--data` pointing to a directory / unwritable path | exit 1 | P1 |
| CL-A18 | Usage messages go to stderr (usage error) | yes | P2 |

## 2. Help / version

| ID | Case | Expected | Pri |
|---|---|---|---|
| CL-H01 | `--help`, `-h` (if provided) | usage on stdout, exit 0 | P1 |
| CL-H02 | `<command> --help` | command-specific help | P2 |
| CL-H03 | `--help` labels `assign` as an extension | text present | P1 |
| CL-H04 | `--version` | prints version, exit 0 | P1 |
| CL-H05 | help documents `--today`, env variable name, `--data` | yes | P2 |

## 3. Exit codes

| ID | Case | Expected | Pri |
|---|---|---|---|
| CL-E01 | `ingest` sample folder with skipped files | 0 | P1 |
| CL-E02 | `done` on already-done item | 0, informative message | P1 |
| CL-E03 | `list` with no matches | 0, "No items match." | P1 |
| CL-E04 | `followup` for owner with no open items | 0, "no draft created" | P1 |
| CL-E05 | `done` unknown id | 1, stderr message, store bytes identical | P1 |
| CL-E06 | `assign` unknown id | 1, store identical | P1 |
| CL-E07 | `followup Priya` ambiguous | 1, no draft | P1 |
| CL-E08 | `followup` email collision | 1, no draft | P1 |
| CL-E09 | `followup` connector unavailable | 1, no draft, store unchanged | P1 |
| CL-E10 | `ingest` missing/unreadable folder | 1 | P1 |
| CL-E11 | Corrupt store on any command | 1 with path; file untouched | P1 |
| CL-E12 | Rule: every non-zero exit leaves store byte-identical (parametrised over all failing scenarios) | yes | P1 |
| CL-E13 | Unexpected exception (inject fault) | one-line message, exit 1, no stack trace | P1 |
| CL-E14 | `list --owner unknown` | 0 | P1 |
| CL-E15 | `followup` for unassigned target | exit per documented rule (default 1) | P2 |

## 4. Output conventions

| ID | Case | Expected | Pri |
|---|---|---|---|
| CL-O01 | Errors on stderr, normal output on stdout | verified by capturing separately | P1 |
| CL-O02 | `list | cat` output parsable, stderr not mixed | yes | P1 |
| CL-O03 | Error messages name the id/owner/folder and suggest the next command (`assign ...`) | yes | P1 |
| CL-O04 | `done` output: id, task, old status → new status | yes | P1 |
| CL-O05 | `done` on already done: informative message | yes | P1 |
| CL-O06 | `assign` output: id, task, old owner, new owner | yes | P1 |
| CL-O07 | `assign` unknown full name warns no email can be derived | yes | P2 |
| CL-O08 | Output deterministic; no system-clock timestamps | two runs identical | P1 |
| CL-O09 | No colour / ANSI codes; overdue shown as `OVERDUE` | yes | P1 |
| CL-O10 | No stack trace by default | none in stderr/stdout | P1 |
| CL-O11 | Paths with spaces and unicode in arguments | works | P2 |
| CL-O12 | Windows and POSIX path separators | works | P2 |

## 5. Dispatch / integration

| ID | Case | Expected | Pri |
|---|---|---|---|
| CL-I01 | `ingest` prints report from `report/` | yes | P1 |
| CL-I02 | `list` flags pass through (AND semantics) | yes | P1 |
| CL-I03 | `done` / `assign` id case-insensitive | yes | P2 |
| CL-I04 | `--today 2026-10-05` makes `list --status overdue` reproducible | identical across runs | P1 |
| CL-I05 | Env `ACTIONTRACK_TODAY` honoured; flag overrides it | yes | P1 |
| CL-I06 | `--data` custom store honoured by every command | yes | P1 |
| CL-I07 | Full workflow: ingest → list → assign → followup(fake) → done → list | consistent | P1 |
| CL-I08 | No code path invokes send-mail capability (static grep) | none | P1 |
| CL-I09 | No module calls back into `cli/` (dependency direction check) | none | P2 |
| CL-I10 | Ctrl-C/SIGINT mid-ingest | store not corrupted | P2 |
| CL-I11 | stdin closed / not a TTY | no prompts, completes | P1 |
| CL-I12 | Cli contains no business logic (module boundary review) | n/a (review) | P2 |

## 6. Override note

| ID | Case | Expected | Pri |
|---|---|---|---|
| CL-T01 | Override used → header shows `using today = <date> (override)` in `list`, `followup`, `ingest` | yes | P1 |
| CL-T02 | Real date → no override note | yes | P1 |
