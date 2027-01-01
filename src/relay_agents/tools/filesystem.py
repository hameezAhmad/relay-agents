"""Sandboxed file writing. This is the one write tool in the MVP."""

from __future__ import annotations

from typing import Any

from relay_agents.models import RiskLevel
from relay_agents.tools.base import BaseTool, require_str


class WriteFileTool(BaseTool):
    name = "write_file"
    description = "Write a text file inside workspace/output (approval required)."
    risk_level = RiskLevel.WRITE_LOCAL

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        output_root = self.project_root / "workspace" / "output"
        output_root.mkdir(parents=True, exist_ok=True)
        raw_path = require_str(arguments, "path")
        # Accept both "fix_plan.md" and "workspace/output/fix_plan.md".
        if not raw_path.startswith("workspace/"):
            raw_path = f"workspace/output/{raw_path}"
        path = self.resolve_inside(raw_path, allowed_root=output_root)
        content = arguments.get("content")
        if not isinstance(content, str):
            content = str(content or "")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return {
            "path": str(path.relative_to(self.project_root)),
            "bytes": len(content.encode("utf-8")),
        }
