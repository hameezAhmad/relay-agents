"""Tool registry with per-agent allow-lists and approval enforcement."""

from __future__ import annotations

from relay_agents.models import ToolCall, ToolResult
from relay_agents.observability.logger import AuditLogger
from relay_agents.security.approval import ApprovalGate
from relay_agents.tools.base import BaseTool, ToolError


class ToolRegistry:
    """Least privilege by construction.

    An agent can only call tools on its allow-list, every call is checked
    against the approval gate according to the tool's risk level, and
    every outcome lands in the audit trace. Tool outputs are data, never
    instructions.
    """

    def __init__(
        self,
        tools: list[BaseTool],
        allow_lists: dict[str, set[str]],
        approval_gate: ApprovalGate,
        logger: AuditLogger | None = None,
    ) -> None:
        self._tools = {tool.name: tool for tool in tools}
        self._allow_lists = allow_lists
        self._gate = approval_gate
        self._logger = logger

    def execute(self, call: ToolCall) -> ToolResult:
        tool = self._tools.get(call.tool_name)
        if tool is None:
            return self._finish(call, ToolResult(call.tool_name, "failed", error="unknown tool"))
        if call.tool_name not in self._allow_lists.get(call.agent_name, set()):
            return self._finish(
                call,
                ToolResult(
                    call.tool_name,
                    "blocked",
                    error=f"{call.agent_name} is not allowed to use {call.tool_name}",
                ),
            )
        if not self._gate.approve(call, tool.risk_level):
            return self._finish(
                call,
                ToolResult(call.tool_name, "blocked", error="USER_REJECTED"),
            )
        try:
            output = tool.execute(call.arguments)
        except ToolError as exc:
            return self._finish(call, ToolResult(call.tool_name, "failed", error=str(exc)))
        except OSError as exc:
            return self._finish(call, ToolResult(call.tool_name, "failed", error=str(exc)))
        return self._finish(call, ToolResult(call.tool_name, "ok", output=output))

    def _finish(self, call: ToolCall, result: ToolResult) -> ToolResult:
        if self._logger is not None:
            self._logger.log(
                "tool_call",
                agent=call.agent_name,
                tool=call.tool_name,
                status=result.status,
                error=result.error,
            )
        return result
