"""Personal-assistant tools: note search and long-term memory writes."""

from __future__ import annotations

from typing import Any

from relay_agents.memory.store import MemoryStore
from relay_agents.models import RiskLevel
from relay_agents.tools.base import BaseTool, require_str


class SearchNotesTool(BaseTool):
    name = "search_notes"
    description = "Search local Markdown/text notes for a keyword (read-only)."
    risk_level = RiskLevel.READ_ONLY

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        query = require_str(arguments, "query").lower()
        terms = [term for term in query.split() if len(term) > 2]
        hits: list[dict[str, str]] = []
        for folder in ("data/sample/notes", "data/sample/runbooks"):
            root = self.project_root / folder
            if not root.is_dir():
                continue
            for path in sorted(root.rglob("*")):
                if path.suffix.lower() not in {".md", ".txt"} or not path.is_file():
                    continue
                for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                    lowered = line.lower()
                    if line.strip() and not line.lstrip().startswith("#") and any(term in lowered for term in terms):
                        hits.append(
                            {
                                "file": str(path.relative_to(self.project_root)),
                                "line": line.strip()[:220],
                            }
                        )
                        break
        return {"query": query, "hits": hits[:8]}


class RememberFactTool(BaseTool):
    name = "remember_fact"
    description = "Save a fact/preference to long-term memory (approval required)."
    risk_level = RiskLevel.WRITE_LOCAL

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        key = require_str(arguments, "key")
        value = require_str(arguments, "value")
        store = MemoryStore(self.project_root / "workspace" / "memory.db")
        try:
            store.remember(key, value)
        finally:
            store.close()
        return {"remembered": {"key": key, "value": value}}


class RecallFactsTool(BaseTool):
    name = "recall_facts"
    description = "Recall saved facts/preferences matching a keyword (read-only)."
    risk_level = RiskLevel.READ_ONLY

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        query = require_str(arguments, "query")
        store = MemoryStore(self.project_root / "workspace" / "memory.db")
        try:
            facts = store.recall(query)
        finally:
            store.close()
        return {"query": query, "facts": [{"key": k, "value": v} for k, v in facts]}
