# Resume Pipeline

Use this prompt to re-enter a pipeline that was interrupted — by a token reset, session close, or any other break in continuity.

---

## Instructions

### Step 1 — Locate the active spec

If the user provides a spec path, use it directly.

Otherwise, scan `.smiddy/specs/` for folders with a `.pipeline-state.yml` in which `phases.docs.status` is not `done`. List any matches and ask the user which one to resume.

### Step 2 — Read the state file

Open `.pipeline-state.yml` in the spec folder. Note:
- `workflow`: if it is `bug-fix`, also read `.smiddy/prompts/workflows/bug-fix.md`. If the field is missing, treat it as `new-feature`
- `pipeline.current_phase` and `pipeline.current_phase_name`: the phase to resume
- The `status` of every phase

If Python is available, run `python .smiddy/tools/gates/check_gate.py <spec-folder>`. If it reports a `state:` failure, show it to the user and agree on a fix before continuing.

### Step 3 — Re-enter the correct phase

Take the first row that matches:

| State | What to do |
|---|---|
| `phases.review.status` is `blocked` and the current phase is `build` | The review requested changes. Run Phase 03 as rework: resolve the Blocking Issues in `review.md`, without starting over |
| Any other phase is `blocked` | Its output did not pass the next gate. Go back to that phase's prompt, complete the missing items, set its status to `done`, then run the gate again |
| The current phase is `pending` | The previous phase finished and this one never started. Load its prompt and start at its Gate Check |
| The current phase is `in_progress` | Load its prompt and continue from the first incomplete step. Do not repeat work already reflected in the spec or the code |
| The current phase is `done` and it is not `docs` | The session ended before the state advanced. Confirm the phase's Definition of Done, advance to the next phase, and start at its Gate Check |

Phase prompts are at `.smiddy/prompts/phases/0<N>-<phase-name>.md`.

### Step 4 — Continue normally

Once re-entered, follow the phase prompt as usual. State updates, gate checks, and Definition of Done all apply normally from this point.
