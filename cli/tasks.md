# Tasks: cli

Plan: cli/plan.md. Spec: cli/spec.md. Tests: cli/test-cases.md.

Depends on: clock, ingest, report, list, followup, owners, store (wire as each lands; stub first).

## A. Design decisions

- [ ] **CL-T01** Record decisions in plan section 3: option position, unquoted assign args, `-h`, per-command help, usage output stream, override note channel, unassigned followup exit, default data path, Ctrl-C. (CL-A07, A16, A18, E15, H01, H02, I10, T01)

## B. Skeleton

- [ ] **CL-T02** Command table and argument parser with strict validation (unknown command/flag, missing/extra/repeated args) -> exit 2 before any work. (CL-A01-A08, A11, A12, A15)
- [ ] **CL-T03** Value validators: `--status`, `--due-before`, `--today`, `--data`. (CL-A09, A10, A13, A14, A17)
- [ ] **CL-T04** Run context builder using `clock` and store path; env variable support. (CL-I05, I06)
- [ ] **CL-T05** Outcome-to-exit-code mapping table (0/1/2) and top-level exception guard with one-line message, no stack trace. (CL-E01-E15, O10)
- [ ] **CL-T06** Help and version: command list, `assign` marked as extension, global options and env var documented. (CL-H01-H05)

## C. Command wiring

- [ ] **CL-T07** `ingest <folder>`: ingest + report render, exit rules (skips are exit 0, run errors exit 1). (CL-I01, E01, E10)
- [ ] **CL-T08** `list` with filters passed through (AND semantics) and stdout/stderr separation. (CL-I02, O01, O02, E03, E14)
- [ ] **CL-T09** `done <id>` output and exit codes (unknown id exit 1, already done exit 0). (CL-O04, O05, E02, E05)
- [ ] **CL-T10** `assign <id> "<Full Name>"` output (old -> new), unknown-name warning, errors. (CL-O06, O07, E06)
- [ ] **CL-T11** `followup <owner>` wiring with real adapter and injectable fake; exit codes for ambiguous, collision, connector failure, no items. (CL-E04, E07-E09)
- [ ] **CL-T12** Override note printing for ingest/list/followup. (CL-T01-T02 override tests)
- [ ] **CL-T13** Output conventions: deterministic, no ANSI, `OVERDUE` tag, actionable messages, unicode and spaced paths, Windows/POSIX separators. (CL-O03, O08, O09, O11, O12)

## D. Tests

- [ ] **CL-T14** Process-level test harness capturing stdout, stderr, exit code, store bytes.
- [ ] **CL-T15** Argument validation matrix (section 1) and help/version tests (section 2).
- [ ] **CL-T16** Exit-code tests and parametrised "non-zero exit leaves store identical" test. (CL-E12)
- [ ] **CL-T17** Fault injection for unexpected exception (CL-E13); stdin closed / non-TTY (CL-I11); SIGINT during ingest (CL-I10).
- [ ] **CL-T18** Dispatch/integration: full workflow ingest -> list -> assign -> followup(fake) -> done -> list; `--data` honoured everywhere; `--today` reproducibility. (CL-I04, I06, I07)
- [ ] **CL-T19** Static checks: no send-mail references, no module calls back into cli. (CL-I08, I09)
- [ ] **CL-T20** Review checklist: cli has no business logic. (CL-I12)

## E. Done when

- [ ] All P1 green; help text complete; end-to-end workflow works on the sample folder.
