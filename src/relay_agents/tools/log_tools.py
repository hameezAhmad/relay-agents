"""Read-only log analysis and runbook search tools."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from relay_agents.models import RiskLevel
from relay_agents.tools.base import BaseTool, ToolError, require_str

_ERROR_RE = re.compile(r"\b(ERROR|CRITICAL|FATAL)\b[:\s-]*(.*)")
_EXCEPTION_RE = re.compile(r"\b([A-Z][A-Za-z]+(?:Error|Exception|Timeout))\b")


class ReadLogFileTool(BaseTool):
    name = "read_log_file"
    description = "Read a log file inside the project and group its errors."
    risk_level = RiskLevel.READ_ONLY

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        path = self.resolve_inside(require_str(arguments, "path"))
        if not path.is_file():
            raise ToolError(f"log file not found: {arguments['path']}")
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        errors: Counter[str] = Counter()
        exceptions: Counter[str] = Counter()
        for line in lines:
            match = _ERROR_RE.search(line)
            if match:
                errors[match.group(2).strip()[:160] or line.strip()[:160]] += 1
            for name in _EXCEPTION_RE.findall(line):
                exceptions[name] += 1
        return {
            "path": str(path.relative_to(self.project_root)),
            "line_count": len(lines),
            "error_count": sum(errors.values()),
            "top_errors": [
                {"message": message, "count": count}
                for message, count in errors.most_common(5)
            ],
            "exceptions": dict(exceptions.most_common(5)),
        }


class SearchRunbookTool(BaseTool):
    name = "search_runbook"
    description = "Search local runbook Markdown files for a keyword."
    risk_level = RiskLevel.READ_ONLY

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        query = require_str(arguments, "query").lower()
        runbook_dir = self.project_root / "data" / "sample" / "runbooks"
        hits: list[dict[str, str]] = []
        if runbook_dir.is_dir():
            for path in sorted(runbook_dir.glob("*.md")):
                text = path.read_text(encoding="utf-8", errors="replace")
                for line in text.splitlines():
                    if query in line.lower() and line.strip():
                        hits.append(
                            {
                                "file": path.name,
                                "line": line.strip()[:200],
                            }
                        )
                        break
        return {"query": query, "hits": hits[:5]}
