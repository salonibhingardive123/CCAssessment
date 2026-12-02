# Plan: cli

Sources: cli/spec.md, cli/test-cases.md.

## 1. Goal

Single `actiontrack` entry point: parse and validate arguments, build run context, dispatch to modules, render plain text, map outcomes to exit codes 0/1/2. Contains no business logic.

## 2. Dependencies and order

- Depends on: `clock`, `ingest`, `report`, `list`, `followup`, `owners`, `store`.
- Nothing depends on it. Build the skeleton (arg parsing, exit-code mapping, top-level catch) **early** with stub commands, then wire each module as it lands.

## 3. Design decisions to fix

| Topic | Proposed decision | Cases |
|---|---|---|
| Global option position | Accepted before or after the command | CL-A16 |
| `assign` with unquoted extra args | Usage error (exit 2) with hint to quote | CL-A07 |
| `-h` | Supported alongside `--help` | CL-H01 |
| Per-command help | `actiontrack <cmd> --help` supported | CL-H02 |
| Usage error output | stderr, exit 2 | CL-A18 |
| Override note | Printed by `cli` for ingest/followup on stderr; `list` header on stdout as list spec says | CL-T01 |
| `followup` for unassigned target | Exit 1 (per followup plan) | CL-E15 |
| Default data path | `./actiontrack-data.json` (same as store plan) | CL-I06 |
| Version string | Single constant | CL-H04 |
| Ctrl-C | Handler leaves store untouched (commit is a single atomic rename) | CL-I10 |

## 4. Approach

1. **Parser layer**: declarative command table (name, positional args, allowed options with validators). Unknown command/flag, missing/extra args, repeated flags, bad `--status`, invalid dates -> usage error (exit 2) **before any work**.
2. **Run context**: `clock.resolve_today(flag, env)` (errors -> exit 2), store handle at `--data` path, flags for override.
3. **Dispatch**: each command calls exactly one module entry and receives a structured result with an outcome kind; cli maps outcome kind -> exit code (success/no-op -> 0, operational -> 1, usage -> 2) via a single table.
4. **Rendering**: `ingest` -> `report.render`; `list` -> list renderer; `done` -> list messages; `assign` -> id, task, old owner, new owner, unknown-name warning; `followup` -> report text.
5. **Streams**: normal output stdout, errors/usage stderr; no ANSI; one-line error messages naming id/owner/folder and suggesting next command.
6. **Top-level guard**: catch everything, print one-line message, exit 1, no stack trace (debug env var optional).
7. **Rule enforcement**: non-zero exit implies no store change; verified by parametrised test over all failure scenarios.
8. `--help` text lists commands, marks `assign` as an extension, documents `--today`, env var, `--data`.

## 5. Test strategy

- End-to-end process invocation capturing stdout, stderr, exit code and store bytes (helper shared with `tests/`).
- Parametrised matrix for CL-A (exit 2) and CL-E (exit codes) including byte-identical store (CL-E12).
- Fault-injection hook for unexpected exception (CL-E13).
- Full workflow test CL-I07 with fake Gmail client; static checks CL-I08, CL-I09.

## 6. Risks

- Business logic creeping into cli; guard by review checklist (CL-I12) and dependency-direction check.
- Argument parser library defaults (e.g. exit codes, abbreviations) differing from spec; configure explicitly or hand-roll.

## 7. Definition of done

All P1 cases pass; every non-zero exit leaves store identical; help text complete; sample end-to-end workflow works.
