"""Researcher specialist: answers from local notes, with sources."""

from __future__ import annotations

import re

from relay_agents.agents.base import BaseAgent, ExecutionContext
from relay_agents.models import AgentResult, TaskStep, ToolResult

_STOP = {
    "research", "find", "search", "explain", "what", "about", "notes",
    "please", "tell", "compare", "learn", "summarize", "summarise",
    "and", "draft", "short", "email", "message", "write",
}


def _query(objective: str) -> str:
    words = re.findall(r"[a-zA-Z][a-zA-Z-]+", objective.lower())
    kept = [word for word in words if word not in _STOP and len(word) > 2]
    return " ".join(kept[:6]) or objective


class ResearcherAgent(BaseAgent):
    name = "researcher"
    description = "Researches questions from local notes and cites what it found."
    allowed_tools = ("search_notes", "recall_facts", "write_file")

    def run(self, step: TaskStep, ctx: ExecutionContext) -> AgentResult:
        tool_results: list[ToolResult] = []
        query = _query(step.objective)
        notes = ctx.call(self.name, "search_notes", query=query)
        tool_results.append(notes)
        facts = ctx.call(self.name, "recall_facts", query=query.split()[0])
        tool_results.append(facts)
        hits = notes.output.get("hits", []) if notes.ok else []
        if hits:
            evidence = "; ".join(f"{hit['file']}: {hit['line']}" for hit in hits[:3])
            summary = f"Found {len(hits)} relevant note(s) for '{query}'. {evidence}"
        else:
            summary = (
                f"No local notes matched '{query}'. With the Gemini provider and a "
                "web-search tool this step would search externally; offline, Relay "
                "says so plainly instead of inventing an answer."
            )
        return AgentResult(
            agent_name=self.name,
            status="ok",
            summary=summary,
            artifacts={"notes": hits, "facts": facts.output.get("facts", [])},
            tool_results=tool_results,
        )
