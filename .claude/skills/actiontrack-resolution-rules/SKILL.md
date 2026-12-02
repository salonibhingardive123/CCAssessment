---
name: actiontrack-resolution-rules
description: Owner and due-date resolution conventions for ActionTrack (decisions D1-D14). Use when implementing or testing owner matching, relative/vague due dates, overdue logic, or the assign command.
---

# ActionTrack resolution rules

Source of truth: `requirements.md` sections 5.2, 5.3, 11.

## Owners
1. Match the first name against the meeting's attendee list; exactly one match = resolved.
2. Several matches: use an initial/surname cue ("Priya N.").
3. No attendee list: fall back to the global set of known full names; still ambiguous = unresolved.
4. Otherwise store as unresolved, e.g. "Priya (unresolved)". Ingest never prompts.
5. "Everyone", "Team", "Someone", "TBD" or no owner = unassigned; keep the original text.
6. Different people with the same first name (Priya Nair/Shah, Rahul Mehta/Verma) are never merged or reported together.
7. `actiontrack assign <id> "<Full Name>"` fixes an unresolved/unassigned item. Unknown id: error, non-zero exit, no change. The assignment persists across re-ingest.

## Due dates (anchor = meeting date, never ingest date)
- Explicit: `2026-10-02`, `Oct 3rd`, `10 Sep`, `by Wed 16 Sep`.
- Year-less dates (D12): meeting year; if that is more than 31 days before the meeting, next year. Low-confidence.
- Bare weekday ("by Friday", "by Wed") = next occurrence strictly after the meeting date, even on the same weekday (D2, D3).
- "next <weekday>" = that weekday in the following Mon-Sun week; low-confidence.
- "EOD" / "today" = meeting date. "tomorrow" = next calendar day. No business-day shifting.
- Weekday and date conflict ("Wed 17 Sep"): the date wins; flag the conflict.
- Vague phrases (D1), low-confidence: end of month = last calendar day; mid-<month> = 15th; end of week = that Friday; end of next week = following Friday.
- No usable anchor ("sometime last week"): stay undated and flagged.
- Always store the original due text next to the resolved date.
- Unknown meeting date: relative dates stay unresolved and flagged.

## Status
- Overdue = status open AND due date < today. Done and undated items are never overdue.
- "Today" is the system date, overridable for tests and demos. Same input plus same today gives the same output.
- Exact duplicates with differing statuses (D6, D14): a `done` command always wins; otherwise the latest occurrence decides, except an already-done item is never reopened.
- Near-matches are never auto-closed.
