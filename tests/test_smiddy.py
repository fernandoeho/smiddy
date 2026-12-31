"""End-to-end tests: install Smiddy into a temp project and use what was installed."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def find_bash():
    # On Windows a bare `bash` can resolve to WSL, which cannot see Windows paths.
    git = shutil.which("git")
    if os.name == "nt" and git:
        for parent in Path(git).parents:
            if (parent / "bin" / "bash.exe").is_file():
                return str(parent / "bin" / "bash.exe")
    return shutil.which("bash")


def run(*command):
    env = {**os.environ, "PYTHONUTF8": "1"}
    return subprocess.run([str(part) for part in command], capture_output=True, text=True, encoding="utf-8", env=env)


def install(target, *flags):
    return run(find_bash(), (REPO / "install.sh").as_posix(), Path(target).as_posix(), *flags)


def fill(text, replacements):
    for old, new in replacements:
        if text.count(old) != 1:
            raise AssertionError(f"expected one match for {old!r}, found {text.count(old)}")
        text = text.replace(old, new)
    return text


STATUS_LINE = "**Status:** Draft | In Review | Approved | Done"
REVIEW = """## Review Report: Export

**Decision:** Approved

### Summary
Fine.

### Acceptance Criteria Status
| AC | Status | Notes |
|---|---|---|
| AC-1 | Satisfied | |
| AC-2 | Partially satisfied | |

### Blocking Issues
None

### Non-Blocking Issues
None

### Standards Candidates
None
"""


def setUpModule():
    # Installing is the slow part, so do it once and give each test a copy.
    global installed
    temp = tempfile.TemporaryDirectory()
    unittest.addModuleCleanup(temp.cleanup)
    installed = Path(temp.name)
    result = install(installed)
    if result.returncode:
        raise AssertionError(result.stdout + result.stderr)


class Project(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "project"
        shutil.copytree(installed, self.root)
        self.smiddy = self.root / ".smiddy"


class InstallTests(Project):
    def test_installs_both_adapters_where_the_tools_load_them(self):
        self.assertTrue((self.root / ".claude/CLAUDE.md").is_file())
        self.assertTrue((self.root / ".github/copilot-instructions.md").is_file())
        self.assertFalse((self.root / ".copilot").exists())

    def test_keeps_existing_adapter_and_says_so(self):
        adapter = self.root / ".claude/CLAUDE.md"
        adapter.write_text("mine", encoding="utf-8")
        result = install(self.root)
        self.assertEqual(adapter.read_text(encoding="utf-8"), "mine")
        self.assertIn("won't load Smiddy", result.stdout)

    def test_every_referenced_file_is_installed(self):
        missing = []
        files = [*self.smiddy.rglob("*.md"), self.root / ".claude/CLAUDE.md", self.root / ".github/copilot-instructions.md"]
        for file in files:
            for ref in re.findall(r"\.smiddy/[\w./-]+\.(?:md|yml|py)\b", file.read_text(encoding="utf-8")):
                example = "yyyy" in ref or "ADR-" in ref or ref.startswith(".smiddy/reports/")
                if not example and not (self.root / ref).is_file():
                    missing.append(f"{file.relative_to(self.root)}: {ref}")
        self.assertEqual(missing, [])


class TokenReportTests(Project):
    def report(self, *args):
        return run(sys.executable, self.smiddy / "tools/tokens/token_report.py", *args)

    def test_writes_reports_from_the_installed_location(self):
        self.assertEqual(self.report().returncode, 0)
        first = json.loads((self.smiddy / "reports/token-usage.json").read_text(encoding="utf-8"))
        self.assertGreater(first["summary"]["files"], 10)
        self.report()
        second = json.loads((self.smiddy / "reports/token-usage.json").read_text(encoding="utf-8"))
        self.assertEqual(first["summary"], second["summary"], "reports must not count themselves")

    def test_options(self):
        result = self.report("--no-write", "--top", "2")
        largest = result.stdout.split("## Largest Files")[1]
        self.assertEqual(largest.count("| `.smiddy/"), 2)
        self.assertFalse((self.smiddy / "reports").exists())
        self.assertEqual(self.report("--root", self.smiddy).returncode, 1)


class GateTests(Project):
    def make_spec(self, bug=False):
        folder = self.smiddy / "specs/2026-01-31-export"
        folder.mkdir()
        self.state = folder / ".pipeline-state.yml"
        self.spec = folder / "2026-01-31-export.md"
        prompt = (self.smiddy / "prompts/phases/01-requirements.md").read_text(encoding="utf-8")
        state = re.search(r"```yaml\n(.*?)```", prompt, re.DOTALL).group(1)
        state = state.replace("<yyyy-mm-dd>-<feature-name>.md", self.spec.name)
        template = self.smiddy / "specs" / ("_template-bug-fix.md" if bug else "_template.md")
        text = template.read_text(encoding="utf-8").replace(STATUS_LINE, "**Status:** Draft")
        if bug:
            state = state.replace("workflow: new-feature", "workflow: bug-fix").replace(
                "design:\n    status: pending", "design:\n    status: skipped"
            )
            text = fill(text, [
                ("_Who is affected, how badly, and since when (if known)?_", "Exports lose the last row."),
                ("_Numbered steps, starting from a known state. Include the version or commit and any relevant configuration._", "1. Export 3 rows"),
                ("_What should happen._", "3 rows"),
                ("_What happens instead. Include the exact error text, without secrets or personal data._", "2 rows"),
                ("| AC-1 | |", "| AC-1 | Exports all rows |"),
            ])
        else:
            text = fill(text, [
                ("_One paragraph. What user pain or system gap does this address? Why now?_", "Users retype data."),
                ("- [ ] Goal 1\n- [ ] Goal 2", "- [ ] Export works"),
                ("- Non-goal 1 — _why it is out of scope_", "- PDF — not asked for"),
                ("_Add one block per story._", "As a user, I want to export, so that I can share.\nAs an admin, I want to audit, so that I can check."),
                ("| AC-1 | |", "| AC-1 | Exports all rows |"),
                ("| AC-2 | |", "| AC-2 | Logs the export |"),
                ("- Technical:", "- Technical: CSV only"),
            ])
        self.state.write_text(state, encoding="utf-8")
        self.spec.write_text(text, encoding="utf-8")
        return folder

    def set_state(self, *replacements):
        self.state.write_text(fill(self.state.read_text(encoding="utf-8"), replacements), encoding="utf-8")

    def set_spec(self, *replacements):
        self.spec.write_text(fill(self.spec.read_text(encoding="utf-8"), replacements), encoding="utf-8")

    def at_phase(self, number, name):
        text = re.sub(r"current_phase: \d", f"current_phase: {number}", self.state.read_text(encoding="utf-8"))
        text = re.sub(r"current_phase_name: \w+", f"current_phase_name: {name}", text)
        self.state.write_text(text, encoding="utf-8")

    def check(self, *args):
        result = run(sys.executable, self.smiddy / "tools/gates/check_gate.py", self.state.parent, "--json", *args)
        self.assertEqual(result.stderr, "")
        data = json.loads(result.stdout)
        if "error" in data:
            self.assertEqual(result.returncode, 2)
            return data["error"]
        self.assertEqual(result.returncode, 0 if data["passed"] else 1)
        self.gate = data["gate"]
        return [item["message"] for item in data["results"] if not item["passed"]]

    def test_feature_passes_every_gate(self):
        folder = self.make_spec()
        self.assertEqual(self.check(), [])
        self.assertIsNone(self.gate)

        self.at_phase(2, "design")
        self.assertEqual(self.check(), [])
        self.assertEqual(self.gate, "requirements-to-design")

        self.at_phase(3, "build")
        self.set_spec(
            ("**Status:** Draft", "**Status:** In Review"),
            ("### Affected Components\n", "Stream rows to CSV.\n\n### Affected Components\n"),
            ("| | add / modify / delete | |", "| exporter | add | |"),
            ("_Describe new or changed public APIs, event schemas, or data contracts._", "`export(rows) -> bytes`, raises `ValueError`"),
        )
        self.assertEqual(self.check(), [])
        self.assertEqual(self.gate, "design-to-build")

        self.at_phase(4, "review")
        self.assertEqual(self.check(), [])
        self.assertEqual(self.gate, "build-to-review")

        self.at_phase(5, "docs")
        self.set_spec(("**Status:** In Review", "**Status:** Approved"))
        (folder / "review.md").write_text(REVIEW, encoding="utf-8")
        self.assertEqual(self.check(), [])
        self.assertEqual(self.gate, "review-to-docs")

    def test_bug_fix_skips_design_and_needs_a_root_cause(self):
        self.make_spec(bug=True)
        self.at_phase(3, "build")
        self.assertEqual(self.check(), [])
        self.assertEqual(self.gate, "requirements-to-build")

        self.set_spec(("**Status:** Draft", "**Status:** In Review"))
        self.assertEqual(len(self.check()), 1)
        self.set_state(("review:\n    status: pending", "review:\n    status: blocked"))
        self.assertEqual(self.check(), [], "rework re-enters Build with the spec In Review")

        self.at_phase(4, "review")
        self.assertEqual(self.check(), ["section `Root Cause` is filled in", "section `Regression Test` is filled in"])

    def test_untouched_template_fails(self):
        self.make_spec()
        shutil.copy(self.smiddy / "specs/_template.md", self.spec)
        failures = " ".join(self.check("--gate", "requirements-to-design"))
        for expected in ("spec status", "Problem Statement", "Goals", "Non-Goals", "Constraints", "user stories", "acceptance criteria"):
            self.assertIn(expected, failures)

    def test_placeholders_and_blockers_fail(self):
        self.make_spec()
        self.set_spec(("| Q-1 | | | |", "| Q-1 | Which format? (blocker) | Ana | |"), ("- Security:", "- Security: TBD"))
        failures = " ".join(self.check("--gate", "design-to-build"))
        self.assertIn("open questions: Q-1", failures)
        self.assertIn("found TBD", failures)

    def test_unapproved_reviews_fail(self):
        folder = self.make_spec()
        self.set_spec(("**Status:** Draft", "**Status:** Approved"))
        self.at_phase(5, "docs")
        self.assertIn("`review.md` exists in the spec folder", self.check())
        for old, new in (
            ("**Decision:** Approved", "**Decision:** Changes required"),
            ("**Decision:** Approved", "**Decision:** Approved | Changes required"),
            ("| AC-2 | Partially satisfied | |", "| AC-2 | Not satisfied | |"),
            ("| AC-2 | Partially satisfied | |\n", ""),
            ("### Blocking Issues\nNone", "### Blocking Issues\n- SQL injection in export.py:4"),
        ):
            with self.subTest(new=new):
                (folder / "review.md").write_text(fill(REVIEW, [(old, new)]), encoding="utf-8")
                self.assertNotEqual(self.check(), [])

    def test_bad_state(self):
        self.make_spec()
        self.set_state(("design:\n    status: pending", "design:\n    status: skipped"))
        self.assertIn("design cannot be skipped", " ".join(self.check()))
        self.at_phase(2, "build")
        self.assertIn("do not match", self.check())
        self.state.unlink()
        self.assertIn("not found", self.check())


if __name__ == "__main__":
    unittest.main()
