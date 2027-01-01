"""Deterministic offline provider.

This is not a fake demo: it implements the same provider contract as the
Gemini provider, so ``--demo`` exercises the real orchestrator, tool
registry, approval gate, memory, and audit logger with zero API cost.
Routing is keyword-based here; the Gemini provider plans with the model.
"""

from __future__ import annotations

import re

from relay_agents.models import AgentResult, TaskStep

_KEYWORDS: dict[str, tuple[str, ...]] = {
    "researcher": (
        "research", "find out", "search", "explain", "what is", "compare",
        "learn about", "notes about", "summarize", "summarise",
    ),
    "writer": (
        "draft", "write an email", "write a message", "email", "letter",
        "rewrite", "cover letter",
    ),
    "planner": (
        "plan", "schedule my", "schedule a", "remind", "todo", "to-do", "organize", "organise",
        "my day", "my week", "remember", "task list",
    ),
    "it_support": (
        "log", "crash", "ticket", "incident", "timeout", "error", "runbook",
        "vpn", "printer", "device", "password reset",
    ),
    "data_analyst": (
        "csv", "dataset", "sales", "anomal", "chart", "statistics",
        "average", "trend", "column", "analyze", "analyse",
    ),
}

_OBJECTIVES = {
    "researcher": "Research the request from local notes and cite sources",
    "writer": "Draft the requested text for human review; do not send it",
    "planner": "Create a concrete plan / save the stated preference with approval",
    "it_support": "Diagnose the IT issue with evidence and a safe next action",
    "data_analyst": "Profile the data and flag anomalies with reproducible stats",
}


class MockProvider:
    name = "mock"

    def plan(self, prompt: str, max_steps: int) -> list[TaskStep]:
        # Strip file paths first: "data/sample/app.log" is a log task,
        # not a data-analysis task, despite containing the word "data".
        lowered = re.sub(r"[\w./-]+\.(?:log|csv|md|txt)\b", " ", prompt.lower())
        hits: list[tuple[int, str]] = []
        for agent, keywords in _KEYWORDS.items():
            positions = [lowered.find(keyword) for keyword in keywords]
            found = [pos for pos in positions if pos >= 0]
            if found:
                hits.append((min(found), agent))
        agents = [agent for _, agent in sorted(hits)]
        # "Draft a remediation ticket" is IT work, not general writing,
        # unless the user explicitly asked for an email/message/letter.
        if (
            "writer" in agents
            and "it_support" in agents
            and not any(word in lowered for word in ("email", "message", "letter"))
        ):
            agents.remove("writer")
        if not agents:
            agents = ["researcher"]
        steps: list[TaskStep] = []
        for index, agent in enumerate(agents[:max_steps], start=1):
            steps.append(
                TaskStep(
                    step_id=f"step-{index}",
                    agent_name=agent,
                    objective=prompt,
                    expected_output=_OBJECTIVES[agent],
                    depends_on=tuple(step.step_id for step in steps),
                )
            )
        return steps

    def summarize(self, prompt: str, results: list[AgentResult]) -> str:
        lines = [f"Request: {prompt}", ""]
        for result in results:
            lines.append(f"[{result.agent_name}] {result.summary}")
        return "\n".join(lines)
