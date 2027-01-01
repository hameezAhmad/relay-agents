"""Tool contract. Every tool declares its risk before it can run."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from relay_agents.models import RiskLevel


class ToolError(Exception):
    """A tool failed in a way the agent can read and adapt to."""


class BaseTool(ABC):
    name: str
    description: str
    risk_level: RiskLevel

    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root.resolve()

    @abstractmethod
    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Run the tool with validated arguments and return JSON-safe output."""

    def resolve_inside(self, raw_path: str, allowed_root: Path | None = None) -> Path:
        """Resolve a path and refuse anything outside the allowed root.

        This is the path-traversal guard: an agent (or a prompt injection
        inside a log file) cannot read ``/etc/passwd`` or write outside
        the sandbox by asking nicely.
        """
        root = (allowed_root or self.project_root).resolve()
        candidate = Path(raw_path)
        if not candidate.is_absolute():
            candidate = self.project_root / candidate
        resolved = candidate.resolve()
        if not resolved.is_relative_to(root):
            raise ToolError(f"path escapes sandbox: {raw_path}")
        return resolved


def require_str(arguments: dict[str, Any], key: str) -> str:
    value = arguments.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ToolError(f"argument '{key}' must be a non-empty string")
    return value
