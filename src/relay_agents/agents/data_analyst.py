"""Data Analyst specialist: schema inspection, profiling, anomaly flags."""

from __future__ import annotations

from relay_agents.agents.base import BaseAgent, ExecutionContext, extract_path
from relay_agents.models import AgentResult, TaskStep, ToolResult


class DataAnalystAgent(BaseAgent):
    name = "data_analyst"
    description = "Profiles CSV data and flags anomalies with reproducible stats."
    allowed_tools = ("inspect_csv_schema", "profile_csv")

    def run(self, step: TaskStep, ctx: ExecutionContext) -> AgentResult:
        tool_results: list[ToolResult] = []
        csv_path = extract_path(step.objective, "csv", "data/sample/sales.csv")
        schema = ctx.call(self.name, "inspect_csv_schema", path=csv_path)
        tool_results.append(schema)
        if not schema.ok:
            return AgentResult(
                agent_name=self.name,
                status="failed",
                summary=f"Could not inspect the dataset: {schema.error}",
                tool_results=tool_results,
            )
        profile = ctx.call(self.name, "profile_csv", path=csv_path)
        tool_results.append(profile)
        if not profile.ok:
            return AgentResult(
                agent_name=self.name,
                status="failed",
                summary=f"Could not profile the dataset: {profile.error}",
                tool_results=tool_results,
            )

        output = profile.output
        numeric = output.get("numeric") or {}
        drivers = ", ".join(
            f"{column} mean={stats['mean']} (min {stats['min']}, max {stats['max']})"
            for column, stats in list(numeric.items())[:3]
        )
        anomalies = output.get("anomalies") or []
        summary = (
            f"Profiled {output['row_count']} rows from {output['path']}. "
            f"Numeric summary: {drivers or 'no numeric columns'}. "
            f"Anomalies flagged (|z| >= 2.5): {len(anomalies)}"
            + (f", e.g. {anomalies[0]}." if anomalies else ".")
        )
        return AgentResult(
            agent_name=self.name,
            status="ok",
            summary=summary,
            artifacts={"schema": schema.output, "profile": output},
            tool_results=tool_results,
        )
