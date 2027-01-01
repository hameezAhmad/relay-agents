"""Specialist agent contract and shared execution context."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from relay_agents.models import AgentResult, TaskStep, ToolCall, ToolResult

ToolExecutor = Callable[[ToolCall], ToolResult]


@dataclass
class ExecutionContext:
    run_id: str
    prompt: str
    execute_tool: ToolExecutor
    artifacts: dict[str, Any] = field(default_factory=dict)

    def call(self, agent_name: str, tool_name: str, **arguments: Any) -> ToolResult:
        return self.execute_tool(
            ToolCall(tool_name=tool_name, arguments=arguments, agent_name=agent_name)
        )


class BaseAgent(ABC):
    name: str
    description: str
    allowed_tools: tuple[str, ...]

    @abstractmethod
    def run(self, step: TaskStep, ctx: ExecutionContext) -> AgentResult:
        """Execute one planned step and return a structured result."""


def extract_path(text: str, suffix: str, default: str) -> str:
    match = re.search(rf"[\w./-]+\.{suffix}\b", text)
    return match.group(0) if match else default
