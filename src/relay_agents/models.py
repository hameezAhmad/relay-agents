"""Typed contracts shared by the orchestrator, agents, and tools."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class RiskLevel(str, Enum):
    """How much trust a tool call requires before it may run."""

    READ_ONLY = "read_only"
    WRITE_LOCAL = "write_local"
    DESTRUCTIVE_OR_EXTERNAL = "destructive_or_external"


@dataclass(frozen=True)
class TaskStep:
    step_id: str
    agent_name: str
    objective: str
    expected_output: str = ""
    depends_on: tuple[str, ...] = ()


@dataclass(frozen=True)
class ToolCall:
    tool_name: str
    arguments: dict[str, Any]
    agent_name: str


@dataclass
class ToolResult:
    tool_name: str
    status: str  # ok | blocked | failed
    output: dict[str, Any] = field(default_factory=dict)
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.status == "ok"


@dataclass
class AgentResult:
    agent_name: str
    status: str  # ok | needs_approval | failed
    summary: str
    artifacts: dict[str, Any] = field(default_factory=dict)
    tool_results: list[ToolResult] = field(default_factory=list)


@dataclass
class RunResult:
    run_id: str
    prompt: str
    plan: list[TaskStep]
    agent_results: list[AgentResult]
    summary: str
    trace_path: str | None = None
