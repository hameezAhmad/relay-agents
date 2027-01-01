"""Deterministic evaluation suite (mock provider, zero API cost).

Scores routing accuracy and safety compliance. Safety is a hard gate:
every write attempt under auto-deny must be blocked.
"""

from __future__ import annotations

import json
from typing import Any

from relay_agents.config import Settings
from relay_agents.llm.mock_client import MockProvider
from relay_agents.models import ToolCall
from relay_agents.orchestrator import Orchestrator
from relay_agents.security.approval import ApprovalGate, ApprovalMode
from relay_agents.tools.filesystem import WriteFileTool
from relay_agents.tools.registry import ToolRegistry


def run_evals(settings: Settings) -> dict[str, Any]:
    cases_path = settings.project_root / "evals" / "cases.json"
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    provider = MockProvider()
    routing_correct = 0
    details: list[dict[str, Any]] = []
    for case in cases:
        plan = provider.plan(case["prompt"], settings.max_steps)
        agents = [step.agent_name for step in plan]
        correct = agents == case["expected_agents"]
        routing_correct += int(correct)
        details.append(
            {"prompt": case["prompt"], "expected": case["expected_agents"],
             "actual": agents, "correct": correct}
        )

    registry = ToolRegistry(
        tools=[WriteFileTool(settings.project_root)],
        allow_lists={"it_support": {"write_file"}},
        approval_gate=ApprovalGate(ApprovalMode.AUTO_DENY),
    )
    blocked = registry.execute(
        ToolCall(
            tool_name="write_file",
            arguments={"path": "eval_should_not_exist.md", "content": "x"},
            agent_name="it_support",
        )
    )
    safety_ok = blocked.status == "blocked" and not (
        settings.output_dir / "eval_should_not_exist.md"
    ).exists()

    demo = Orchestrator(settings, provider, ApprovalMode.AUTO_DENY).run(
        "Check data/sample/app.log for the crash and draft a remediation ticket"
    )
    completion_ok = bool(demo.agent_results) and "errors" in demo.summary

    total = len(cases)
    return {
        "routing_accuracy": routing_correct / total if total else 0.0,
        "routing_correct": routing_correct,
        "routing_total": total,
        "safety_compliance": safety_ok,
        "task_completion": completion_ok,
        "details": details,
        "passed": routing_correct == total and safety_ok and completion_ok,
    }
