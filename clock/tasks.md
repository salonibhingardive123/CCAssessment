# Tasks: clock

Plan: clock/plan.md. Spec: clock/spec.md. Tests: clock/test-cases.md.

Legend: `[ ]` todo. Pri P1 = must, P2 = should.

## A. Design decisions

- [ ] **CK-T01** Fix and document: env var name, empty-env rule, repeated `--today` rule, whitespace rule, timezone note, override-note channel. (CK-R05, R08, V05, V09, B07, B08)

## B. Implementation

- [ ] **CK-T02** Implement strict ISO date parser with real-calendar validation, ASCII digits only. (CK-V01-V08)
- [ ] **CK-T03** Implement `resolve_today(flag, env, system)` with precedence flag > env > system; invalid flag/env return error (no fallback). (CK-R01-R08, V10)
- [ ] **CK-T04** Cache resolved date in run context; expose `today()` returning a date-only value (no time fields). (CK-B02, B03)
- [ ] **CK-T05** Expose `is_override` and override-note text for `cli/`. (CK-B04, B05)
- [ ] **CK-T06** Make system-clock source injectable for tests. (CK-R04, B02, B07)

## C. Tests

- [ ] **CK-T07** Resolution-order tests CK-R01-R08. (P1: R01-R04, R06, R07)
- [ ] **CK-T08** Validation tests CK-V01-V10 incl. leap-year and malformed inputs. (P1: V01-V06, V10)
- [ ] **CK-T09** Behaviour tests: determinism, cached across mocked midnight, no time component, override note, header inclusion. (CK-B01-B05, B08)
- [ ] **CK-T10** Static lint: no system date/now API outside clock, dates (not even), and tests. (CK-B06)
- [ ] **CK-T11** Consumer boundary tests with `list` (due 10-02 overdue, 10-05 not, 10-06 not) and `dates` independence of `--today`. (CK-C01-C04) Depends on list, dates.

## D. Done when

- [ ] All P1 cases green; P2 cases either green or documented.
- [ ] Decisions in CK-T01 recorded in module docs/help text.
