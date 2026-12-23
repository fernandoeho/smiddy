# Workflow: Bug Fix

**Use when:** something that used to work, or was specified to work, does not.
**Do not use when:** the fix changes a public interface, a data model or a standing decision. Use the `new-feature` workflow, so the change gets a design.
**Path:** 01 Requirements → 03 Build → 04 Review → 05 Docs. Phase 02 is skipped.

This file only describes what differs. Everything else in the phase prompts still applies.

---

## Phase 01 — Describe the bug

**Agent:** Product Owner → `.smiddy/prompts/agents/product-owner.md`
**Requires:** `.smiddy/context/product.md`

1. Ask for whatever is missing: the steps, what was expected, what happened, and where. Do not guess.
2. Create `.smiddy/specs/<yyyy-mm-dd>-<bug-name>/<yyyy-mm-dd>-<bug-name>.md` from `.smiddy/specs/_template-bug-fix.md`. Fill in every section up to "Constraints". Leave "Root Cause" and "Regression Test" for Phase 03. Set the status to **Draft**.
3. Write acceptance criteria as observable behavior. AC-1 is always that the reported steps give the expected result.
4. Create `.pipeline-state.yml` as described in `.smiddy/prompts/phases/01-requirements.md`, with two differences: `workflow: bug-fix`, and `phases.design.status: skipped`.

**State update:** set `phases.requirements.status` to `done`, `completed_at` to today's date, `pipeline.current_phase` to `3` and `current_phase_name` to `build`.

---

## Phase 03 — Fix the bug

**Gate:** `.smiddy/governance/gates/requirements-to-build.md`, instead of design-to-build.
- **Pass:** set `phases.requirements.gate_passed` to `true`, `phases.build.status` to `in_progress` and `phases.build.started_at` to today's date.
- **Fail:** set `phases.requirements.status` to `blocked` and `phases.requirements.gate_passed` to `false`, then stop and report.

Work in this order:

1. **Reproduce.** Follow the steps in the spec. If the bug does not appear, stop and say so. Do not fix something you have not seen fail.
2. **Write the regression test.** Run it and confirm it fails for the reported reason, not because of a mistake in the test.
3. **Find the cause.** Trace it to the code that is wrong and fill in "Root Cause" and "Affected Components".
4. **Fix the cause** with the smallest change that does it. Do not hide the symptom with a catch, a retry or a special case.
5. **Run the full suite.** The regression test and all existing tests must pass.
6. **Look for the same mistake elsewhere.** List what you find under "Out-of-Scope Changes Discovered".
7. Fill in "Regression Test" and set the spec status to **In Review**.

If the cause turns out to need a design change, stop and tell the user. Do not redesign inside a bug fix.

If a test cannot reproduce the bug, explain why in "Regression Test" and give the manual check instead. The Reviewer decides whether that is acceptable.

---

## Phase 04 — Review the fix

Follow `.smiddy/prompts/phases/04-review.md`, and also check:

- The fix addresses the stated root cause, not only the symptom.
- The regression test would fail if the fix were reverted.
- Nothing unrelated changed.

---

## Phase 05 — Document

Follow `.smiddy/prompts/phases/05-docs.md`. A bug fix usually needs only a changelog entry.
