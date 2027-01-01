"""Planner specialist: day/week plans, task lists, remembering preferences."""

from __future__ import annotations

import re

from relay_agents.agents.base import BaseAgent, ExecutionContext
from relay_agents.models import AgentResult, TaskStep, ToolResult

_REMEMBER_RE = re.compile(r"remember(?: that)?\s+(.+)", re.IGNORECASE)


class PlannerAgent(BaseAgent):
    name = "planner"
    description = "Plans days/tasks and saves preferences to memory with approval."
    allowed_tools = ("write_file", "remember_fact", "recall_facts")

    def run(self, step: TaskStep, ctx: ExecutionContext) -> AgentResult:
        tool_results: list[ToolResult] = []
        summaries: list[str] = []
        artifacts: dict[str, object] = {}
        blocked = False

        remember_match = _REMEMBER_RE.search(step.objective)
        if remember_match:
            fact = remember_match.group(1).strip().rstrip(".")
            saved = ctx.call(self.name, "remember_fact", key="preference", value=fact)
            tool_results.append(saved)
            if saved.ok:
                summaries.append(f"Saved to memory: {fact}.")
                artifacts["remembered"] = fact
            else:
                blocked = True
                summaries.append(f"Memory write was blocked ({saved.error}); nothing was saved.")

        wants_plan = any(
            word in step.objective.lower()
            for word in ("plan", "schedule", "organize", "organise", "my day", "my week")
        )
        if wants_plan or not remember_match:
            plan = (
                "# Plan\n\n"
                f"Goal: {step.objective}\n\n"
                "## Priorities\n"
                "1. [Most important outcome]\n"
                "2. [Second outcome]\n"
                "3. [Nice to have]\n\n"
                "## Schedule\n"
                "- Morning: deep work on priority 1\n"
                "- Midday: messages, admin, and follow-ups\n"
                "- Afternoon: priority 2, then review tomorrow\n\n"
                "## Next action\n"
                "- [ ] Start with the smallest concrete step on priority 1\n"
            )
            write = ctx.call(self.name, "write_file", path="plan.md", content=plan)
            tool_results.append(write)
            if write.ok:
                summaries.append(f"Plan written to {write.output['path']}.")
                artifacts["plan"] = write.output
            else:
                blocked = True
                summaries.append(f"Plan is ready but writing it was blocked ({write.error}).")
                artifacts["plan_preview"] = plan[:400]

        return AgentResult(
            agent_name=self.name,
            status="needs_approval" if blocked else "ok",
            summary=" ".join(summaries),
            artifacts=artifacts,
            tool_results=tool_results,
        )
