from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
CLI = REPO_ROOT / "scripts" / "token_eater.py"


class TokenEaterCLITest(unittest.TestCase):
    def run_cli(self, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["TOKEN_EATER_HOME"] = self.tempdir.name
        completed = subprocess.run(
            ["python3", str(CLI), *args],
            text=True,
            capture_output=True,
            env=env,
            cwd=REPO_ROOT,
            check=False,
        )
        if check and completed.returncode != 0:
            raise AssertionError(f"CLI failed:\nstdout:\n{completed.stdout}\nstderr:\n{completed.stderr}")
        return completed

    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def test_init_topic_creates_ready_workspace(self) -> None:
        result = self.run_cli(
            "init-topic",
            "--topic",
            "NotebookLM evaluation",
            "--trigger-mode",
            "manual",
            "--budget-mode",
            "coding_plan",
            "--model",
            "gpt-5.4",
            "--token-cap",
            "10000",
            "--language-focus",
            "english",
            "--content-types",
            "web,pdf",
            "--notebook-mode",
            "reuse_existing",
            "--notebook-url",
            "https://notebooklm.google.com/notebook/example",
            "--wait-for-start-signal",
        )
        payload = json.loads(result.stdout)
        self.assertEqual(payload["status"], "ready")
        config_path = Path(self.tempdir.name) / "data" / "topics" / "notebooklm-evaluation" / "config.json"
        self.assertTrue(config_path.exists())

    def test_shortlist_limit_is_enforced(self) -> None:
        self.test_init_topic_creates_ready_workspace()
        topic_id = "notebooklm-evaluation"
        for index in range(50):
            self.run_cli(
                "add-source",
                "--topic-id",
                topic_id,
                "--title",
                f"Source {index}",
                "--url",
                f"https://example.com/{index}",
                "--source-type",
                "web",
                "--reason",
                "high value",
                "--priority",
                str(100 - index),
                "--shortlist",
            )
        completed = self.run_cli(
            "add-source",
            "--topic-id",
            topic_id,
            "--title",
            "Overflow",
            "--url",
            "https://example.com/overflow",
            "--source-type",
            "web",
            "--reason",
            "overflow",
            "--priority",
            "1",
            "--shortlist",
            check=False,
        )
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("shortlisted pool is full", completed.stderr)

    def test_run_lifecycle_generates_report(self) -> None:
        self.run_cli(
            "init-topic",
            "--topic",
            "Token safety",
            "--trigger-mode",
            "manual",
            "--budget-mode",
            "coding_plan",
            "--model",
            "gpt-5.4",
            "--token-cap",
            "10000",
            "--language-focus",
            "english",
            "--content-types",
            "web",
            "--notebook-mode",
            "reuse_existing",
            "--notebook-id",
            "nb-123",
        )
        self.run_cli(
            "add-source",
            "--topic-id",
            "token-safety",
            "--title",
            "Policy",
            "--url",
            "https://example.com/policy",
            "--source-type",
            "web",
            "--reason",
            "baseline",
            "--priority",
            "90",
            "--shortlist",
        )
        start = self.run_cli(
            "start-run",
            "--topic-id",
            "token-safety",
            "--remaining-budget-before",
            "9000",
            "--confirm",
        )
        run_id = json.loads(start.stdout)["run_id"]
        self.run_cli(
            "set-active-sources",
            "--topic-id",
            "token-safety",
            "--run-id",
            run_id,
            "--source-id",
            "policy-90",
        )
        self.run_cli(
            "advance-run",
            "--topic-id",
            "token-safety",
            "--run-id",
            run_id,
            "--stage-id",
            "stage-1",
            "--subtask-id",
            "subtask-1",
            "--milestone-id",
            "milestone-1",
            "--event-type",
            "subtask_completed",
            "--resume-hint",
            "continue with validation",
        )
        self.run_cli(
            "finish-run",
            "--topic-id",
            "token-safety",
            "--run-id",
            run_id,
            "--status",
            "completed",
            "--remaining-budget-after",
            "8200",
        )
        report = self.run_cli(
            "generate-report",
            "--topic-id",
            "token-safety",
            "--run-id",
            run_id,
        )
        payload = json.loads(report.stdout)
        report_path = Path(payload["report_path"])
        self.assertTrue(report_path.exists())
        self.assertIn("Tokens consumed: 800", report_path.read_text(encoding="utf-8"))

    def test_configure_tools_and_provision_notebook(self) -> None:
        self.run_cli(
            "init-topic",
            "--topic",
            "Provision notebook",
            "--trigger-mode",
            "manual",
            "--budget-mode",
            "coding_plan",
            "--model",
            "gpt-5.4",
            "--token-cap",
            "10000",
            "--language-focus",
            "english",
            "--content-types",
            "web",
            "--notebook-mode",
            "create_new",
        )
        self.run_cli(
            "configure-tools",
            "--topic-id",
            "provision-notebook",
            "--create-notebook-command",
            'printf \'{"notebook_id":"nb-provisioned","notebook_url":"https://notebooklm.google.com/notebook/nb-provisioned"}\\n\'',
            "--token-budget-command",
            'printf "7777\\n"',
        )
        status = self.run_cli("status", "--topic-id", "provision-notebook")
        status_payload = json.loads(status.stdout)
        self.assertEqual(status_payload["status"], "ready")

        provision = self.run_cli(
            "provision-notebook",
            "--topic-id",
            "provision-notebook",
            "--execute",
        )
        provision_payload = json.loads(provision.stdout)
        self.assertEqual(provision_payload["notebook_id"], "nb-provisioned")

        budget = self.run_cli("read-budget", "--topic-id", "provision-notebook")
        self.assertEqual(json.loads(budget.stdout)["remaining_budget"], 7777)


if __name__ == "__main__":
    unittest.main()
