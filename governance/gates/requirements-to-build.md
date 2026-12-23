# Gate: Requirements → Build (bug fixes)

**When to check:** At the start of Phase 03 for a spec whose workflow is `bug-fix`, before changing any code.
**How to check:** Open the active spec and verify each item below.
**Automated part:** run `python .smiddy/tools/gates/check_gate.py <spec-folder>` first. It checks structure, status and placeholders. Judge the remaining items yourself; a passing script is not a passing gate. Without Python, check every item by hand.
**On failure:** Stop. List every failing item. Ask the user to address them before Phase 03 proceeds.

---

## 1. Artifact

- [ ] Spec file exists at `.smiddy/specs/<yyyy-mm-dd>-<bug-name>/<yyyy-mm-dd>-<bug-name>.md`
- [ ] Spec status is `Draft` and its workflow is `bug-fix`

---

## 2. Completeness

- [ ] **Problem Statement**, **Steps to Reproduce**, **Expected Behavior** and **Actual Behavior** are filled in
- [ ] **Acceptance Criteria** has at least one row

---

## 3. Quality

- [ ] The steps are specific enough for someone else to trigger the bug
- [ ] Expected and actual behavior describe the same action
- [ ] This is a bug, not a missing feature. If the system never promised the expected behavior, use the `new-feature` workflow

---

## 4. Blockers

- [ ] Open Questions table has no unresolved entries marked as blockers
- [ ] The fix is not expected to change a public interface, a data model or a standing decision. If it is, use the `new-feature` workflow so the change gets a design

---

## Gate Result

**Pass** — all items checked → proceed to Phase 03.

**Fail** — one or more items unchecked → do not change code. Report the failing items to the user, then stop.
