"""IT Support specialist: log diagnosis, runbook lookup, ticket drafting."""

from __future__ import annotations

from relay_agents.agents.base import BaseAgent, ExecutionContext, extract_path
from relay_agents.models import AgentResult, TaskStep, ToolResult

_WRITE_HINTS = ("draft", "write", "ticket", "plan", "remediation", "fix")


class ITSupportAgent(BaseAgent):
    name = "it_support"
    description = "Diagnoses log/incident requests and drafts safe remediation plans."
    allowed_tools = ("read_log_file", "search_runbook", "write_file")

    def run(self, step: TaskStep, ctx: ExecutionContext) -> AgentResult:
        tool_results: list[ToolResult] = []
        log_path = extract_path(step.objective, "log", "data/sample/app.log")
        log_result = ctx.call(self.name, "read_log_file", path=log_path)
        tool_results.append(log_result)
        if not log_result.ok:
            return AgentResult(
                agent_name=self.name,
                status="failed",
                summary=f"Could not read the log: {log_result.error}",
                tool_results=tool_results,
            )

        output = log_result.output
        exceptions = output.get("exceptions") or {}
        query = "timeout" if any("timeout" in name.lower() for name in exceptions) else "error"
        runbook = ctx.call(self.name, "search_runbook", query=query)
        tool_results.append(runbook)

        top_errors = output.get("top_errors") or []
        headline = top_errors[0]["message"] if top_errors else "no errors found"
        summary = (
            f"Read {output['line_count']} log lines from {output['path']}; "
            f"{output['error_count']} errors. Most frequent: {headline}. "
            f"Exceptions seen: {exceptions or 'none'}."
        )
        artifacts = {"log": output, "runbook_hits": runbook.output.get("hits", [])}

        if any(hint in step.objective.lower() for hint in _WRITE_HINTS):
            plan = (
                "# Remediation plan\n\n"
                f"## Evidence\n- Log: `{output['path']}`\n"
                f"- Errors: {output['error_count']} in {output['line_count']} lines\n"
                f"- Most frequent error: {headline}\n"
                f"- Exceptions: {exceptions or 'none'}\n\n"
                "## Suggested next steps\n"
                "1. Confirm the failing service and recent changes.\n"
                "2. Apply the matching runbook guidance.\n"
                "3. Monitor error rate after the change and record the outcome.\n"
            )
            write_result = ctx.call(
                self.name, "write_file", path="fix_plan.md", content=plan
            )
            tool_results.append(write_result)
            if write_result.ok:
                summary += f" Wrote remediation plan to {write_result.output['path']}."
                artifacts["fix_plan"] = write_result.output
            else:
                summary += (
                    " Writing the remediation plan was blocked "
                    f"({write_result.error}); no file was created."
                )
                return AgentResult(
                    agent_name=self.name,
                    status="needs_approval",
                    summary=summary,
                    artifacts=artifacts,
                    tool_results=tool_results,
                )
        return AgentResult(
            agent_name=self.name,
            status="ok",
            summary=summary,
            artifacts=artifacts,
            tool_results=tool_results,
        )
