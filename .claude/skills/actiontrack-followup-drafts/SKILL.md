---
name: actiontrack-followup-drafts
description: Rules for the ActionTrack followup command, which creates Gmail drafts through the Gmail MCP connector. Use when implementing, testing or running followup, or building recipient addresses and draft content. Never send email.
---

# ActionTrack follow-up drafts

Source of truth: `requirements.md` section 5.7 and decisions D4, D5, D8, D10, D11.

## Hard constraints
- Create drafts ONLY (`create_draft`). Never call any send, reply or forward tool. Sending is out of scope and forbidden.
- Only the connected Gmail account is used; no account switching.
- Personal data (names, emails) goes nowhere except the Gmail draft.

## Behaviour
- One draft per owner, containing all of that owner's open and overdue items, overdue clearly separated.
- Subject: `Action items — N open (M overdue)`. Neutral, professional tone: one-line intro, an "Overdue" section, then an "Open" section. No signature. No CC.
- Each item shows task, due date (or "no due date"), and source meeting.
- Recipient: `firstname.lastname@coditas.com` from the resolved full name; lowercase, accents stripped, spaces removed, hyphens kept.
- Address collision between two people: no draft for either; report the collision.
- Unresolved owner (e.g. `followup Priya`): fail closed. No draft, no empty-To draft, non-zero exit. List the candidates (Priya Nair, Priya Shah) and the unresolved items; point to `assign`.
- Unassigned items: never emailed. Report them in the output; `list --owner unassigned` shows them.
- Owner with no open/overdue items: no draft; tell the user.
- Connector unavailable or unauthorised: clear error, no partial state.
- After creating a draft, report owner, recipient, item count and how to find the draft. The user reviews and sends manually.
