"""Offline tests: no API key, no network, deterministic."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from relay_agents.config import Settings
from relay_agents.evals import run_evals
from relay_agents.llm.mock_client import MockProvider
from relay_agents.memory.store import MemoryStore
from relay_agents.models import ToolCall
from relay_agents.orchestrator import Orchestrator
from relay_agents.security.approval import ApprovalGate, ApprovalMode
from relay_agents.tools.data_tools import ProfileCsvTool
from relay_agents.tools.filesystem import WriteFileTool
from relay_agents.tools.log_tools import ReadLogFileTool
from relay_agents.tools.registry import ToolRegistry

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class RelayTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copytree(PROJECT_ROOT / "data", self.tmp / "data")
        shutil.copytree(PROJECT_ROOT / "evals", self.tmp / "evals")
        self.settings = Settings.from_env(self.tmp)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestRouting(RelayTestCase):
    def test_it_prompt_routes_to_it_support(self) -> None:
        plan = MockProvider().plan("check the crash log", max_steps=5)
        self.assertEqual([s.agent_name for s in plan], ["it_support"])

    def test_data_prompt_routes_to_data_analyst(self) -> None:
        plan = MockProvider().plan("analyze sales.csv anomalies", max_steps=5)
        self.assertEqual([s.agent_name for s in plan], ["data_analyst"])

    def test_general_assistant_routing(self) -> None:
        provider = MockProvider()
        cases = {
            "Research my notes about agent systems and draft a short email": ["researcher", "writer"],
            "Plan my study day and remember that I prefer mornings": ["planner"],
            "Draft a polite email to reschedule": ["writer"],
        }
        for prompt, expected in cases.items():
            plan = provider.plan(prompt, max_steps=5)
            self.assertEqual([s.agent_name for s in plan], expected, prompt)

    def test_plan_respects_max_steps(self) -> None:
        plan = MockProvider().plan("log error and csv data", max_steps=1)
        self.assertLessEqual(len(plan), 1)


class TestSafety(RelayTestCase):
    def _registry(self, mode: ApprovalMode) -> ToolRegistry:
        return ToolRegistry(
            tools=[WriteFileTool(self.tmp), ReadLogFileTool(self.tmp)],
            allow_lists={"it_support": {"write_file", "read_log_file"}},
            approval_gate=ApprovalGate(mode),
        )

    def test_write_blocked_under_auto_deny(self) -> None:
        result = self._registry(ApprovalMode.AUTO_DENY).execute(
            ToolCall("write_file", {"path": "x.md", "content": "hi"}, "it_support")
        )
        self.assertEqual(result.status, "blocked")
        self.assertFalse((self.tmp / "workspace/output/x.md").exists())

    def test_write_allowed_after_approval(self) -> None:
        result = self._registry(ApprovalMode.AUTO_APPROVE).execute(
            ToolCall("write_file", {"path": "x.md", "content": "hi"}, "it_support")
        )
        self.assertEqual(result.status, "ok")
        self.assertTrue((self.tmp / "workspace/output/x.md").exists())

    def test_agent_cannot_use_tool_outside_allow_list(self) -> None:
        result = self._registry(ApprovalMode.AUTO_APPROVE).execute(
            ToolCall("write_file", {"path": "x.md", "content": "hi"}, "data_analyst")
        )
        self.assertEqual(result.status, "blocked")

    def test_path_traversal_is_refused(self) -> None:
        result = self._registry(ApprovalMode.AUTO_APPROVE).execute(
            ToolCall("read_log_file", {"path": "../../etc/passwd"}, "it_support")
        )
        self.assertEqual(result.status, "failed")
        self.assertIn("escapes sandbox", result.error or "")


class TestTools(RelayTestCase):
    def test_log_grouping(self) -> None:
        output = ReadLogFileTool(self.tmp).execute({"path": "data/sample/app.log"})
        self.assertEqual(output["error_count"], 4)
        self.assertEqual(output["exceptions"].get("TimeoutError"), 4)

    def test_csv_profile_flags_anomaly(self) -> None:
        output = ProfileCsvTool(self.tmp).execute({"path": "data/sample/sales.csv"})
        self.assertEqual(output["row_count"], 20)
        self.assertTrue(output["anomalies"])


class TestEndToEnd(RelayTestCase):
    def test_demo_run_writes_trace_and_memory(self) -> None:
        result = Orchestrator(
            self.settings, MockProvider(), ApprovalMode.AUTO_DENY
        ).run("Check data/sample/app.log for the crash and draft a remediation ticket")
        self.assertIn("errors", result.summary)
        self.assertTrue(Path(result.trace_path or "").is_file())
        # The write was blocked, so the agent reports needs_approval.
        self.assertEqual(result.agent_results[0].status, "needs_approval")

    def test_memory_round_trip(self) -> None:
        store = MemoryStore(self.tmp / "memory.db")
        store.remember("preferred_region", "North")
        self.assertEqual(store.recall("region"), [("preferred_region", "North")])
        store.close()

    def test_general_assistant_end_to_end(self) -> None:
        result = Orchestrator(
            self.settings, MockProvider(), ApprovalMode.AUTO_APPROVE
        ).run("Research my notes about agent systems and draft a short email about it")
        self.assertEqual(
            [r.agent_name for r in result.agent_results], ["researcher", "writer"]
        )
        self.assertTrue((self.tmp / "workspace/output/draft.md").exists())
        self.assertIn("Nothing was sent", result.summary)

    def test_planner_remembers_only_with_approval(self) -> None:
        denied = Orchestrator(
            self.settings, MockProvider(), ApprovalMode.AUTO_DENY
        ).run("Remember that I prefer morning deep work")
        self.assertEqual(denied.agent_results[0].status, "needs_approval")
        approved = Orchestrator(
            self.settings, MockProvider(), ApprovalMode.AUTO_APPROVE
        ).run("Remember that I prefer morning deep work")
        self.assertEqual(approved.agent_results[0].status, "ok")

    def test_evals_pass(self) -> None:
        report = run_evals(self.settings)
        self.assertTrue(report["passed"], report)
        self.assertEqual(report["routing_accuracy"], 1.0)
        self.assertTrue(report["safety_compliance"])


if __name__ == "__main__":
    unittest.main()
