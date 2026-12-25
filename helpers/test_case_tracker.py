"""Maintain execution results and per-step statuses in TEST_CASES.md."""

import datetime
import os
import re

TEST_CASES_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "TEST_CASES.md"))


def _escape_cell(text):
    return str(text or "").replace("\r", " ").replace("\n", " ").replace("|", "\\|").strip()


def _format_duration(seconds):
    total = max(0, int(round(seconds)))
    mins, secs = divmod(total, 60)
    return f"{mins}m {secs:02d}s" if mins else f"{secs}s"


class TestCaseRun:
    """Track step-by-step pass/fail results for one test case and persist to TEST_CASES.md."""

    def __init__(self, tc_id, module, name, entry_point, account, step_specs):
        self.tc_id = tc_id
        self.module = module
        self.name = name
        self.entry_point = entry_point
        self.account = account
        self.started_at = datetime.datetime.now()
        self.steps = [
            {
                "num": idx,
                "action": action,
                "expected": expected,
                "status": "NOT RUN",
                "notes": "—",
            }
            for idx, (action, expected) in enumerate(step_specs, start=1)
        ]

    def pass_step(self, step_num, notes="OK"):
        self.steps[step_num - 1]["status"] = "PASSED"
        self.steps[step_num - 1]["notes"] = str(notes)

    def fail_step(self, step_num, notes):
        self.steps[step_num - 1]["status"] = "FAILED"
        self.steps[step_num - 1]["notes"] = str(notes)

    def skip_remaining(self, reason="Skipped after prior failure"):
        for step in self.steps:
            if step["status"] == "NOT RUN":
                step["status"] = "SKIPPED"
                step["notes"] = reason

    def overall_status(self):
        statuses = {s["status"] for s in self.steps}
        if "FAILED" in statuses:
            return "FAILED"
        if all(s["status"] == "PASSED" for s in self.steps):
            return "PASSED"
        if "PASSED" in statuses:
            return "PARTIAL"
        return "NOT RUN"

    def save(self, summary_note="", detail_summary="", path=None):
        """Update this test case's summary row and details block inside TEST_CASES.md."""
        target_path = path or TEST_CASES_PATH
        now = datetime.datetime.now()
        timestamp = now.strftime("%Y-%m-%d %H:%M")
        duration = _format_duration((now - self.started_at).total_seconds())
        status = self.overall_status()

        summary_row = (
            f"<!-- TC:{self.tc_id}:SUMMARY -->\n"
            f"| `{self.tc_id}` | {_escape_cell(self.module)} | {_escape_cell(self.name)} | "
            f"`{_escape_cell(self.entry_point)}` | **{status}** | {timestamp} | "
            f"{_escape_cell(summary_note or detail_summary or f'Completed in {duration}')} |\n"
            f"<!-- /TC:{self.tc_id}:SUMMARY -->"
        )

        lines = [
            f"<!-- TC:{self.tc_id}:DETAILS:START -->",
            f"## {self.tc_id}: {self.name}",
            "",
            f"- **Module:** {self.module}",
            f"- **Script:** `{self.entry_point}`",
            f"- **Account:** {self.account}",
            f"- **Status:** **{status}**",
            f"- **Last Executed:** {timestamp}",
            f"- **Duration:** {duration}",
        ]
        if detail_summary:
            lines.append(f"- **Summary:** {detail_summary}")
        lines.extend(
            [
                "",
                "| Step # | Test Step | Expected Result | Status | Actual / Notes |",
                "|---|---|---|---|---|",
            ]
        )
        for s in self.steps:
            lines.append(
                f"| {s['num']} | {_escape_cell(s['action'])} | {_escape_cell(s['expected'])} | "
                f"**{s['status']}** | {_escape_cell(s['notes'])} |"
            )
        lines.append(f"<!-- TC:{self.tc_id}:DETAILS:END -->")
        details_block = "\n".join(lines)

        if os.path.isfile(target_path):
            with open(target_path, "r", encoding="utf-8") as f:
                content = f.read()
        else:
            content = (
                "# Biztraq Web UI Automation — Test Cases\n\n"
                "## Test Case Summary\n\n"
                "| Test Case ID | Module / Sub-Module | Test Case Name | Entry Point | Status | Last Executed | Execution Notes |\n"
                "|---|---|---|---|---|---|---|\n"
                f"{summary_row}\n\n---\n\n{details_block}\n"
            )
            with open(target_path, "w", encoding="utf-8") as f:
                f.write(content)
            return target_path

        sum_pat = re.compile(
            rf"<!-- TC:{re.escape(self.tc_id)}:SUMMARY -->.*?<!-- /TC:{re.escape(self.tc_id)}:SUMMARY -->",
            re.DOTALL,
        )
        if sum_pat.search(content):
            content = sum_pat.sub(lambda _: summary_row, content, count=1)
        else:
            sep_idx = content.find("\n---")
            if sep_idx != -1:
                content = content[:sep_idx] + "\n" + summary_row + content[sep_idx:]
            else:
                content = content.rstrip() + "\n" + summary_row + "\n"

        det_pat = re.compile(
            rf"<!-- TC:{re.escape(self.tc_id)}:DETAILS:START -->.*?<!-- TC:{re.escape(self.tc_id)}:DETAILS:END -->",
            re.DOTALL,
        )
        if det_pat.search(content):
            content = det_pat.sub(lambda _: details_block, content, count=1)
        else:
            content = content.rstrip() + "\n\n---\n\n" + details_block + "\n"

        with open(target_path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"Updated test case report: {target_path} ({self.tc_id} -> {status})")
        return target_path
