# Tasks: followup

Plan: followup/plan.md. Spec: followup/spec.md. Tests: followup/test-cases.md.

Depends on: owners, store, clock, list (overdue helper).

## A. Design decisions

- [ ] **FU-T01** Record decisions in plan section 3: transliteration table, fail-closed cases, unknown assigned name, collision scope, unassigned exit code, duplicate-draft behaviour, ambiguous-failure message, client interface. (FU-A04-A11, X02, X03, T06, H03, E05)

## B. Safety rails (do first)

- [ ] **FU-T02** Define Gmail client interface exposing only `create_draft`; implement fake client recording calls and failing the test if send/forward/reply are touched. (FU-H01, H05)
- [ ] **FU-T03** Static scan test: no source file references send/forward/reply tool names. (FU-H02, TS-NF03)

## C. Target and items

- [ ] **FU-T04** Target resolution via owners: full name, unique first name, ambiguous/unresolved fail-closed with candidates and ids, unassigned, unknown, empty target. (FU-T01-T11)
- [ ] **FU-T05** Item collection: open + overdue, done excluded, merged once, assign-resolved included, other same-first-name person excluded, due today = Open, undated included. (FU-C01-C10)
- [ ] **FU-T06** No-items path: no draft, message, exit 0. (FU-C04, C05, T11)

## D. Recipient

- [ ] **FU-T07** Address derivation with normalisation and transliteration, token rules, allowed-character guarantee, fail-closed for single-token/non-Latin. (FU-A01-A12)
- [ ] **FU-T08** Collision detection across all known people; block target only if it collides; middle-name collisions. (FU-X01-X06)

## E. Composition

- [ ] **FU-T09** Subject format with em dash and counts. (FU-D01-D03)
- [ ] **FU-T10** Body: intro, Overdue and Open sections with sorting and tie-break, item line format, low-confidence phrase, possible-duplicate note, weekday-conflict note, newline collapsing, no signature/CC/BCC, plain text. (FU-D04-D20)
- [ ] **FU-T11** `build_followup` pure function returning `FollowupPlan | FollowupError`; verify no client calls or store writes. (FU-H06, D18)

## F. Draft creation and reporting

- [ ] **FU-T12** `create_draft(plan, client)`: single create-draft call, uniform failure message, ambiguous-timeout wording, no store writes. (FU-E01-E05, E08)
- [ ] **FU-T13** Success report content: owner, recipient, open/overdue counts, draft id or Drafts hint, "nothing was sent" reminder, unassigned items at end. (FU-E06, E07)
- [ ] **FU-T14** Real Gmail MCP adapter (create-draft only) kept apart from core logic; never sets From. (FU-H07)
- [ ] **FU-T15** Privacy check: no logging of names/emails outside the draft call. (FU-H04)

## G. Tests

- [ ] **FU-T16** Target and item tests (sections 1-2).
- [ ] **FU-T17** Address and collision tables (sections 3-4).
- [ ] **FU-T18** Draft content tests incl. golden body (section 5).
- [ ] **FU-T19** Hard-constraint and failure tests (sections 6-7).
- [ ] **FU-T20** Acceptance: criteria 6, 9, 10, 13 end to end with fake client (feeds TS-AC06, AC09, AC10, AC13).
- [ ] **FU-T21** Manual smoke test with real connector per tests/test-cases.md section 5.

## H. Done when

- [ ] All P1 green; fake client proves only `create_draft` is called; smoke test confirms one draft and nothing in Sent.
