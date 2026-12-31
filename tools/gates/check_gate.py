#!/usr/bin/env python3
"""Check the mechanical part of a Smiddy phase gate.

Covers what needs no judgement: files, status, filled-in sections, leftover
placeholders, the review decision and the pipeline state. The gate files in
.smiddy/governance/gates/ list what still has to be judged.

Exit codes: 0 pass, 1 fail, 2 could not run.
"""

import argparse
import json
import re
import sys
from pathlib import Path

PHASES = ["requirements", "design", "build", "review", "docs"]
WORKFLOWS = {"new-feature", "bug-fix"}
STATUSES = {"pending", "in_progress", "done", "blocked", "skipped"}
GATES = [
    "requirements-to-design",
    "requirements-to-build",
    "design-to-build",
    "build-to-review",
    "review-to-docs",
]
DECISIONS = {"Approved", "Approved with minor changes", "Changes required"}
AC_STATUSES = {"Satisfied", "Partially satisfied", "Not satisfied"}


class GateError(Exception):
    """The check could not run at all."""


def read(path):
    try:
        return path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise GateError(f"{path} not found")
    except (OSError, UnicodeDecodeError) as error:
        raise GateError(f"cannot read {path}: {error}")


def parse_state(text):
    """Parse the nested `key: value` subset of YAML that the state file uses."""
    root = {}
    stack = [(-1, root)]
    for number, raw in enumerate(text.splitlines(), 1):
        line = re.sub(r"\s+#.*$", "", raw).rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.match(r"^( *)([\w-]+):(?:\s+(.*))?$", line)
        if not match:
            raise GateError(f"state file line {number} is not `key: value`: {raw.strip()}")
        indent, key, value = len(match.group(1)), match.group(2), match.group(3)
        while indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1]
        if value is None:
            parent[key] = {}
            stack.append((indent, parent[key]))
        else:
            value = value.strip("\"'")
            parent[key] = {"null": None, "~": None, "true": True, "false": False}.get(value, value)
    return root


def strip_comments(text):
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)


def sections(text):
    """Map each heading to its lines. A parent includes its subsections."""
    result = {}
    open_headings = []
    in_fence = False
    for line in strip_comments(text).splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        heading = None if in_fence else re.match(r"^(#{2,6})\s+(.+?)\s*$", line)
        if heading:
            level = len(heading.group(1))
            open_headings = [(lv, name) for lv, name in open_headings if lv < level]
            open_headings.append((level, heading.group(2)))
            result.setdefault(heading.group(2), [])
        else:
            for _, name in open_headings:
                result[name].append(line)
    return result


def table_rows(lines):
    """Data rows of the first table in a section, as lists of cells."""
    rows = []
    for line in lines:
        if line.strip().startswith("|"):
            cells = re.split(r"(?<!\\)\|", line.strip().strip("|"))
            rows.append([cell.strip() for cell in cells])
        elif rows:
            break
    return rows[2:]


def field(text, name):
    match = re.search(rf"^\*\*{re.escape(name)}:\*\*[ \t]*(.*?)[ \t]*$", text, re.MULTILINE)
    return match.group(1) if match else None


class Check:
    def __init__(self, spec_dir):
        self.spec_dir = spec_dir
        self.results = []
        self.state = parse_state(read(spec_dir / ".pipeline-state.yml"))
        self.workflow = self.state.get("workflow", "new-feature")
        name = self.state.get("spec") or f"{spec_dir.name}.md"
        if not isinstance(name, str) or Path(name).name != name:
            raise GateError(f"state file: `spec` must be a file name in {spec_dir}")
        self.spec_text = read(spec_dir / name)
        self.spec = sections(self.spec_text)
        template = "_template-bug-fix.md" if self.workflow == "bug-fix" else "_template.md"
        self.template = sections(read(spec_dir.parent / template))

    def record(self, passed, message):
        self.results.append({"passed": bool(passed), "message": message})

    def content(self, name):
        """Lines the author wrote: whatever the template doesn't already contain."""
        boilerplate = {line.strip() for line in self.template.get(name, [])}
        return [line for line in self.spec.get(name, []) if line.strip() and line.strip() not in boilerplate]

    def filled(self, *names):
        for name in names:
            self.record(self.content(name), f"section `{name}` is filled in")

    def status(self, expected):
        actual = field(self.spec_text, "Status")
        self.record(actual == expected, f"spec status is `{expected}` (found `{actual}`)")

    def no_open_blockers(self):
        blockers = [
            row[0]
            for row in table_rows(self.spec.get("Open Questions", []))
            if len(row) >= 4 and "block" in " ".join(row[1:3]).lower() and not row[3]
        ]
        self.record(not blockers, "no unresolved blocking open questions" + (f": {', '.join(blockers)}" if blockers else ""))

    def no_placeholders(self):
        body = re.sub(r"`[^`\n]*`", "", strip_comments(self.spec_text))
        found = sorted(set(re.findall(r"\b(?:TBD|TODO)\b", body)))
        self.record(not found, "no placeholder text left" + (f": found {', '.join(found)}" if found else ""))

    def acceptance_criteria(self, minimum):
        rows = [row for row in table_rows(self.spec.get("Acceptance Criteria", [])) if len(row) >= 2 and row[1]]
        self.record(len(rows) >= minimum, f"at least {minimum} acceptance criteria (found {len(rows)})")
        return [row[0] for row in rows]

    def check_state(self):
        phases = self.state.get("phases")
        pipeline = self.state.get("pipeline")
        if not isinstance(phases, dict) or not isinstance(pipeline, dict):
            raise GateError("state file needs `pipeline` and `phases`")
        self.record(self.workflow in WORKFLOWS, f"state: workflow `{self.workflow}` is known")
        spec_workflow = field(self.spec_text, "Workflow")
        self.record(spec_workflow in (None, self.workflow), f"state: workflow matches the spec (`{spec_workflow}`)")

        problems = []
        for name in PHASES:
            phase = phases.get(name)
            status = phase.get("status") if isinstance(phase, dict) else None
            if status not in STATUSES:
                problems.append(f"{name} has status `{status}`")
            elif status == "skipped" and not (name == "design" and self.workflow == "bug-fix"):
                problems.append(f"{name} cannot be skipped")
        self.record(not problems, "state: phase statuses are valid" + (f": {'; '.join(problems)}" if problems else ""))

        number, name = str(pipeline.get("current_phase")), pipeline.get("current_phase_name")
        valid = number in {"1", "2", "3", "4", "5"} and PHASES[int(number) - 1] == name
        self.record(valid, f"state: current phase is consistent (`{number}`, `{name}`)")
        if not valid:
            raise GateError("state file: current_phase and current_phase_name do not match")
        return int(number)

    def default_gate(self, phase):
        if phase == 3 and self.workflow == "bug-fix":
            return "requirements-to-build"
        return {2: "requirements-to-design", 3: "design-to-build", 4: "build-to-review", 5: "review-to-docs"}.get(phase)

    def requirements_to_design(self):
        self.status("Draft")
        self.filled("Problem Statement", "Goals", "Non-Goals", "Constraints")
        stories = len(re.findall(r"^\W*As an? ", "\n".join(self.content("User Stories")), re.MULTILINE | re.IGNORECASE))
        self.record(stories >= 2, f"at least 2 user stories (found {stories})")
        self.acceptance_criteria(2)
        self.no_open_blockers()

    def requirements_to_build(self):
        self.record(self.workflow == "bug-fix", "this gate is only for the `bug-fix` workflow")
        # Rework after a review re-enters Build with a spec that is already In Review.
        review = self.state["phases"].get("review") or {}
        self.status("In Review" if review.get("status") == "blocked" else "Draft")
        self.filled("Problem Statement", "Steps to Reproduce", "Expected Behavior", "Actual Behavior")
        self.acceptance_criteria(1)
        self.no_placeholders()
        self.no_open_blockers()

    def design_to_build(self):
        self.status("In Review")
        self.filled("Proposed Design", "Interface Contracts")
        rows = [row for row in table_rows(self.spec.get("Affected Components", [])) if len(row) >= 2 and row[0] and row[1]]
        self.record(rows, "`Affected Components` names a component and its change type")
        self.no_placeholders()
        self.no_open_blockers()

    def build_to_review(self):
        self.status("In Review")
        self.record("Out-of-Scope Changes Discovered" in self.spec, "section `Out-of-Scope Changes Discovered` is present")
        if self.workflow == "bug-fix":
            self.filled("Root Cause", "Regression Test")
        self.no_placeholders()
        self.no_open_blockers()

    def review_to_docs(self):
        self.status("Approved")
        path = self.spec_dir / "review.md"
        self.record(path.is_file(), "`review.md` exists in the spec folder")
        if not path.is_file():
            return
        text = read(path)
        report = sections(text)
        decision = field(text, "Decision")
        self.record(decision in DECISIONS, f"review has one decision (found `{decision}`)")
        self.record(decision in DECISIONS - {"Changes required"}, "review decision is an approval")

        statuses = {row[0]: row[1] for row in table_rows(report.get("Acceptance Criteria Status", [])) if len(row) >= 2}
        missing = [ac for ac in self.acceptance_criteria(1) if statuses.get(ac) not in AC_STATUSES]
        self.record(not missing, "every acceptance criterion has a status" + (f": missing {', '.join(missing)}" if missing else ""))
        failed = [ac for ac, status in statuses.items() if status == "Not satisfied"]
        self.record(not failed, "no acceptance criterion is `Not satisfied`" + (f": {', '.join(failed)}" if failed else ""))
        for name in ("Blocking Issues", "Non-Blocking Issues", "Standards Candidates"):
            self.record(name in report, f"review section `{name}` is present")
        blocking = [line for line in report.get("Blocking Issues", []) if line.strip()]
        none = all(re.fullmatch(r"\W*none\W*", line.strip(), re.IGNORECASE) for line in blocking)
        self.record(none, "review lists no blocking issues")

    def run(self, gate):
        phase = self.check_state()
        gate = gate or self.default_gate(phase)
        if gate:
            getattr(self, gate.replace("-", "_"))()
        return gate


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check the mechanical part of a Smiddy phase gate.")
    parser.add_argument("spec_dir", type=Path, help="spec folder, e.g. .smiddy/specs/2026-01-31-my-feature")
    parser.add_argument("--gate", choices=GATES, help="gate to check (default: the one for the current phase)")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    args = parser.parse_args(argv)

    try:
        if not args.spec_dir.is_dir():
            raise GateError(f"{args.spec_dir} is not a folder")
        check = Check(args.spec_dir.resolve())
        gate = check.run(args.gate)
    except GateError as error:
        if args.json:
            print(json.dumps({"error": str(error)}))
        else:
            print(f"Error: {error}", file=sys.stderr)
        return 2

    passed = all(result["passed"] for result in check.results)
    if args.json:
        print(json.dumps({"gate": gate, "passed": passed, "results": check.results}))
    else:
        print(f"Gate: {gate or 'none before Requirements; state file only'}")
        for result in check.results:
            print(f"  {'PASS' if result['passed'] else 'FAIL'}  {result['message']}")
        print("Result: " + ("PASS (mechanical checks only)" if passed else "FAIL"))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
