# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

ActionTrack: a Python (>=3.11, stdlib-only) CLI that ingests meeting-note markdown, tracks action items, and creates Gmail **drafts** (never sends) of follow-ups. Commands: `ingest`, `list`, `done`, `assign`, `followup`.

## Commands

```
pip install -e ".[dev]"                          # installs pytest; src/ layout, console script `actiontrack`
python -m pytest                                 # all tests (pythonpath=src is set in pyproject)
python -m pytest tests/unit/dates -q             # one module
python -m pytest tests/unit/dates/test_dates.py -k DT_R06   # one test (names carry spec case IDs)
python -m actiontrack <command> --today 2026-10-05 --data <file>
```

No linter is configured. The default data file is `actiontrack-data.json` in the working directory (git-ignored).

## Spec-driven layout

The work is spec-first. `requirements.md` is the source of truth (FR-*, decisions D1-D14); each module has a top-level folder of design docs (`dates/`, `parser/`, `owners/`, `dedupe/`, `store/`, `ingest/`, `report/`, `list/`, `followup/`, `clock/`, `cli/`, `tests/`), each holding `spec.md`, `plan.md`, `tasks.md`, `test-cases.md`. The code lives under `src/actiontrack/` and tests under `tests/`; the module folders contain no code.

- Test names embed the case IDs from `test-cases.md` (e.g. `test_DT_R06_...`, `CK-R01`). Keep that convention and write tests from `test-cases.md` before the implementation.
- When the docs disagree, `requirements.md` wins. Known resolved conflicts for `dates`: year-less dates are always `low` confidence (FR-D8) even with a weekday prefix; `next <weekday>` follows D3 (so DT-R16 in the test-cases doc, which says 09-21, is wrong; the code gives 09-14).
- Three project skills in `.claude/skills/` (`actiontrack-note-parsing`, `actiontrack-resolution-rules`, `actiontrack-followup-drafts`) hold the parsing, owner/due-date, and Gmail-draft rules. Load the relevant one before implementing those areas.
- Build order agreed with the user: leaf modules test-first in the order dates -> parser -> owners -> dedupe -> store, then ingest/report/list/followup, then wire into cli. `clock`, `cli`, `dates` and `parser` exist so far.

## Architecture

- **Pure leaf modules, no I/O**: `dates` (meeting/due resolution), `parser` (markdown -> items), `owners` (name resolution), `dedupe`. Orchestrated by `ingest`, persisted by `store`.
- **`clock` is the only module that knows "today"** (`--today` flag > `ACTIONTRACK_TODAY` env > system date). `dates` must never read the clock; a test greps its source for clock/`date.today` usage. Relative dates anchor on the meeting date, overdue is computed from `clock`'s today.
- **`cli` holds no business logic**: handlers are injectable callables `(ParsedArgs, RunContext) -> Result`, so commands can be stubbed and wired in one at a time. Exit codes: 0 ok, 1 run error, 2 usage error.
- **Item identity (D13)** is source file + raw owner text + normalised task text, independent of resolved owner, so `assign` and `done` survive re-ingest. `done` is sticky (D14).
- **Results carry flags, not exceptions**: `dates` returns `MeetingDate`/`DueDate` with `confidence` (`exact|low|none`) and `Flag`s that ingest surfaces in its report. Ingest must never crash on a bad file; it skips with a reason.

## Hard constraints

- Never send email: `followup` only creates Gmail drafts through the connector; no sending tools. Unresolved owners fail closed; unassigned items are never emailed.
- Tests: fixed today (default `2026-10-05` via `tests/harness.py`), fresh temp store per test, no network or real mailbox (inject a fake Gmail client).
- `tests/harness.py` provides in-process and subprocess CLI runners; `notes_extracted/` is the read-only sample folder (36 notes) — copy before modifying.
