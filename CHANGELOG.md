# Changelog

## Unreleased

### Added

- Gate checker, `.smiddy/tools/gates/check_gate.py`, for the mechanical part of each gate and for the pipeline state file.
- Bug-fix workflow with its own prompt, spec template and gate. The `Workflow` field offered `bug-fix`, but nothing implemented it.
- Guardrails, `.smiddy/prompts/shared/guardrails.md`: what an assistant must ask about first, and an optional read-only start.
- Optional knowledge base step for Requirements, Design and Docs, off by default.
- `--top`, `--no-write` and `--root` in the token report. 0.2.0 listed them, but they were missing.
- Tests for the installer, gate checker and token report.

### Changed

- Phase 04 saves its report as `review.md` in the spec folder, so Docs, rework and later sessions can read it.
- The Copilot adapter installs to `.github/copilot-instructions.md`. Copilot does not load the old `.copilot/instructions.md`.
- The installer says so when an existing `CLAUDE.md` or Copilot file means Smiddy's instructions were not installed.

### Fixed

- The token report failed in every installed project because it looked for `.smiddy` one folder too low.
- Token reports are written to `.smiddy/reports/`, as documented.
- The resume prompt did not cover a phase that is still `pending`, or a return to Build after a review.
- Old paths in the governance READMEs, and a standards index entry for a file that does not exist.

## 0.2.0 - 2026-05-07

### Added

- Introduced **Token Usage Baseline**, a Smiddy-native way to estimate the token footprint of project artifacts before optimization.
- Added `.smiddy/tools/token_report.py`, an optional Python utility that scans Smiddy-controlled markdown and configuration files.
- Added generated Markdown and JSON reports under `.smiddy/reports/`.
- Added token usage breakdowns by artifact category, including context, governance, prompts, specs, docs, and other files.
- Added largest-file reporting to help users identify the main contributors to context size.
- Added support for `--top`, `--no-write`, and `--root` options.
- Added `.smiddy/prompts/setup/token-usage.md` to help AI assistants run and interpret the baseline report.

### Documentation

- Added README documentation for the Token Usage Baseline workflow.
- Added a note clarifying that reported usage is estimated, not exact provider billing.


## v0.1.0 - 2026-05-05

### Added
- Initial public release of Smiddy.
- Tool-agnostic SDLC autonomous pipeline framework.
- Phase-driven workflow: Requirements, Design, Build, Review, and Docs.
- Persona-based execution through Product Owner, Architect, Developer, and Reviewer roles.
- Claude Code adapter.
- GitHub Copilot adapter.
- Governance structure for decisions, standards, and gates.
- Phase gate checks to control quality before execution.
- Pipeline state tracking with `.pipeline-state.yml`.
- Resume prompt for interrupted sessions.
- Installation script for applying Smiddy to existing projects.

### Known Limitations
- Manual prompt-driven execution.
- No package manager distribution yet.
- No automated CLI beyond `install.sh`.
- No release automation yet.
