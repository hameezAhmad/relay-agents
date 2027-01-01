"""Human approval gate for consequential tool calls."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum

from relay_agents.models import RiskLevel, ToolCall


class ApprovalMode(str, Enum):
    INTERACTIVE = "interactive"
    AUTO_APPROVE = "auto_approve"
    AUTO_DENY = "auto_deny"


@dataclass(frozen=True)
class PendingAction:
    tool_name: str
    agent_name: str
    risk_level: RiskLevel
    arguments_preview: str


class ApprovalGate:
    """Read-only tools run freely; anything else needs a human yes.

    ``AUTO_DENY`` is the safe default for CI and evaluations: high-risk
    tools are blocked and logged instead of executed.
    """

    def __init__(
        self,
        mode: ApprovalMode = ApprovalMode.INTERACTIVE,
        prompt_fn: Callable[[PendingAction], bool] | None = None,
    ) -> None:
        self.mode = mode
        self._prompt_fn = prompt_fn or self._terminal_prompt
        self.decisions: list[tuple[PendingAction, bool]] = []

    def approve(self, call: ToolCall, risk_level: RiskLevel) -> bool:
        if risk_level is RiskLevel.READ_ONLY:
            return True
        action = PendingAction(
            tool_name=call.tool_name,
            agent_name=call.agent_name,
            risk_level=risk_level,
            arguments_preview=_preview(call.arguments),
        )
        if self.mode is ApprovalMode.AUTO_APPROVE:
            approved = True
        elif self.mode is ApprovalMode.AUTO_DENY:
            approved = False
        else:
            approved = self._prompt_fn(action)
        self.decisions.append((action, approved))
        return approved

    @staticmethod
    def _terminal_prompt(action: PendingAction) -> bool:
        print(
            f"\nApproval needed: {action.agent_name} wants to run "
            f"{action.tool_name} ({action.risk_level.value})"
        )
        print(f"  arguments: {action.arguments_preview}")
        answer = input("Allow this action? [y/N] ").strip().lower()
        return answer in {"y", "yes"}


def _preview(arguments: dict[str, object], limit: int = 240) -> str:
    text = ", ".join(f"{key}={value!r}" for key, value in arguments.items())
    return text if len(text) <= limit else text[: limit - 3] + "..."
