# Module spec: cli

Source: requirements.md sections 5.1, 5.5–5.7, 7.1, 7.7, NFR-2, NFR-3. Language-agnostic; no tech stack is implied.

## 1. Purpose

Single entry point `actiontrack`. Parses arguments, dispatches to the module that does the work, prints human-readable output, and maps outcomes to exit codes. Contains no business logic.

## 2. Commands

| Command | Delegates to | Requirements |
|---|---|---|
| `actiontrack ingest <folder>` | `ingest/` then `report/` | FR-I1–I11 |
| `actiontrack list [--owner <name>] [--status open\|done\|overdue] [--due-before <date>]` | `list/` | FR-L1–L6 |
| `actiontrack done <id>` | `store/` (status change) | FR-X1–X4 |
| `actiontrack assign <id> "<Full Name>"` | `owners/` + `store/` | FR-O5, D7 |
| `actiontrack followup <owner>` | `followup/` | FR-F1–F8 |

`assign` is an extension to the brief's four commands (D7) and must be labelled as such in `--help` and docs.

## 3. Global options

- `--today <YYYY-MM-DD>`: overrides "today" for the run (7.2). Also readable from an environment variable (name to be fixed at design time). Passed to `clock/`; no other module reads the system date.
- `--data <path>` (optional): location of the persisted store. Default is a fixed location in the working directory (design decision).
- `--help`, `--version`.

## 4. Responsibilities

1. Validate arguments (missing/extra args, bad `--status` value, unparseable `--due-before` date) before any work; print usage and exit with code 2.
2. Build the run context: today (from `clock/`), store handle.
3. Call the module, receive a structured result, and render it as plain text (NFR-2): no colour required, no wide tables that wrap badly; overdue marking must survive without colour (e.g. an `OVERDUE` tag).
4. Translate result status into an exit code (section 5).
5. Catch any unexpected exception at the top level, print a one-line message, and exit 1. Never print a stack trace by default (7.1).

## 5. Exit codes

| Code | Meaning |
|---|---|
| 0 | Success, including "nothing to do" outcomes that are not errors: ingest with skipped files, `done` on an already-done item (FR-X3), `list` with no matches, `followup` for an owner with no open items (FR-F6; message says no draft created) |
| 1 | Operational error: unknown id (FR-X2, FR-O5), unresolved owner in `followup` (D5), email collision (D10), Gmail connector unavailable/unauthorised (FR-F8), unreadable folder, store corruption |
| 2 | Usage error: bad arguments |

Rule: a non-zero exit always means no data was changed and, for `followup`, no draft was created.

## 6. Output conventions

- Errors go to stderr, normal output to stdout, so scripts can pipe `list` output (7.7).
- Messages are specific and actionable: name the id/owner/folder involved and, where useful, the next command to run (e.g. "run `actiontrack assign <id> "<Full Name>"`").
- `done` prints what changed (id, task, old status, new status) (FR-X1). Already done prints an informative message (FR-X3).
- `assign` prints id, task, old owner, new owner.
- Output is deterministic (NFR-4): stable ordering, no timestamps from the system clock other than the resolved "today" when shown.

## 7. Dependencies

Calls `clock/`, `ingest/`, `report/`, `list/`, `followup/`, `owners/`, `store/`. No module calls back into `cli/`.

## 8. Acceptance checks

- Unknown id for `done` and `assign` → exit 1, stderr message, store byte-identical before and after.
- Bad `--status foo` → exit 2 with usage.
- `--today 2026-10-05` makes `list --status overdue` reproducible (acceptance 5).
- No code path in this module invokes any send-mail capability (7.3).

## 9. Out of scope

Interactive prompts (ingest never prompts, D1), colour themes, shell completion, any UI other than CLI.
