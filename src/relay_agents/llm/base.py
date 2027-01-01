"""LLM provider contract.

The runtime owns tool execution. A provider only plans and summarises,
so the approval gate and audit log intercept every consequential action
regardless of which model is behind the interface.
"""

from __future__ import annotations

from typing import Protocol

from relay_agents.models import AgentResult, TaskStep

KNOWN_AGENTS = ("researcher", "writer", "planner", "it_support", "data_analyst")


class LLMProvider(Protocol):
    name: str

    def plan(self, prompt: str, max_steps: int) -> list[TaskStep]:
        """Turn a user prompt into a bounded list of specialist steps."""
        ...

    def summarize(self, prompt: str, results: list[AgentResult]) -> str:
        """Turn structured agent results into a final answer."""
        ...
