# Module spec: clock

Source: requirements.md 7.2, NFR-4, FR-L3, acceptance 5 and 11.

## 1. Purpose

The only place in the system that knows what "today" is. Provides one date per run so overdue calculations are consistent, reproducible and testable. Keeping this isolated means no other module reads the system date.

## 2. Interface

```
today() -> Date          # calendar date, no time component
```

The value is resolved once at start-up and cached for the whole run; every module receives it through the run context, never by calling the system clock itself.

## 3. Resolution order

1. CLI option `--today <YYYY-MM-DD>` (highest priority).
2. Environment variable (name fixed at design time, e.g. `ACTIONTRACK_TODAY`) with the same format.
3. System local date at run time (default, FR-D context in section 2 of requirements: "Today" is the real current date).

## 4. Validation

- Format is strict ISO `YYYY-MM-DD` and must be a real calendar date. Invalid value → usage error (exit 2) from `cli/`, never silently falling back to the system date.
- An override far from the real date is allowed (needed for demos); optionally print a one-line note "using today = <date> (override)" so output is never mistaken for live results.

## 5. Behaviour guarantees

- Same override → same output (NFR-4).
- Date, not datetime: midnight boundary issues cannot arise within a run.
- Time zone: system local date; document this.
- The resolved date is included in the `list` and `followup` output header when overridden.

## 6. Used by

- `list/`: overdue = open and due < today.
- `followup/`: classifies overdue vs open in the draft.
- `cli/`: displays the override note.
- `dates/` does **not** use today; its anchor is the meeting date (FR-D1).

## 7. Acceptance checks

- With `--today 2026-10-05`, an item due 2026-10-02 is overdue; an item due 2026-10-05 is not (strictly before).
- Malformed `--today 5/10/2026` → exit 2.
- Without override, value equals the system local date.

## 8. Out of scope

Time zones per user, business calendars, mocking of time inside other modules.
