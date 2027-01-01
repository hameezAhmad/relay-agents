"""Planner/orchestrator with hard budgets.

The orchestrator is deliberately boring: plan once, run bounded steps in
order, record everything. No open-ended agent chat loops, no agents
spawning agents. Boring is what makes it testable.
"""

from __future__ import annotations

import time
import uuid

from relay_agents.agents.base import BaseAgent, ExecutionContext
from relay_agents.agents.data_analyst import DataAnalystAgent
from relay_agents.agents.it_support import ITSupportAgent
from relay_agents.agents.planner import PlannerAgent
from relay_agents.agents.researcher import ResearcherAgent
from relay_agents.agents.writer import WriterAgent
from relay_agents.config import Settings
from relay_agents.llm.base import LLMProvider
from relay_agents.memory.store import MemoryStore
from relay_agents.models import AgentResult, RunResult
from relay_agents.observability.logger import AuditLogger
from relay_agents.security.approval import ApprovalGate, ApprovalMode
from relay_agents.tools.data_tools import InspectCsvSchemaTool, ProfileCsvTool
from relay_agents.tools.filesystem import WriteFileTool
from relay_agents.tools.log_tools import ReadLogFileTool, SearchRunbookTool
from relay_agents.tools.personal import RecallFactsTool, RememberFactTool, SearchNotesTool
from relay_agents.tools.registry import ToolRegistry


class Orchestrator:
    def __init__(
        self,
        settings: Settings,
        provider: LLMProvider,
        approval_mode: ApprovalMode = ApprovalMode.INTERACTIVE,
    ) -> None:
        self.settings = settings
        self.provider = provider
        self.approval_mode = approval_mode
        self.agents: dict[str, BaseAgent] = {
            agent.name: agent
            for agent in (
                ResearcherAgent(),
                WriterAgent(),
                PlannerAgent(),
                ITSupportAgent(),
                DataAnalystAgent(),
            )
        }

    def run(self, prompt: str) -> RunResult:
        run_id = uuid.uuid4().hex[:12]
        logger = AuditLogger(self.settings.trace_dir, run_id)
        memory = MemoryStore(self.settings.memory_db)
        registry = ToolRegistry(
            tools=[
                ReadLogFileTool(self.settings.project_root),
                SearchRunbookTool(self.settings.project_root),
                InspectCsvSchemaTool(self.settings.project_root),
                ProfileCsvTool(self.settings.project_root),
                WriteFileTool(self.settings.project_root),
                SearchNotesTool(self.settings.project_root),
                RememberFactTool(self.settings.project_root),
                RecallFactsTool(self.settings.project_root),
            ],
            allow_lists={
                name: set(agent.allowed_tools) for name, agent in self.agents.items()
            },
            approval_gate=ApprovalGate(self.approval_mode),
            logger=logger,
        )
        logger.log("run_started", provider=self.provider.name, prompt=prompt)
        started = time.monotonic()
        plan = self.provider.plan(prompt, self.settings.max_steps)[: self.settings.max_steps]
        logger.log(
            "plan_created",
            steps=[
                {"step_id": step.step_id, "agent": step.agent_name} for step in plan
            ],
        )
        ctx = ExecutionContext(
            run_id=run_id, prompt=prompt, execute_tool=registry.execute
        )
        results: list[AgentResult] = []
        for step in plan:
            if time.monotonic() - started > self.settings.timeout_seconds:
                results.append(
                    AgentResult(
                        agent_name=step.agent_name,
                        status="failed",
                        summary="Run stopped: wall-clock timeout exceeded.",
                    )
                )
                break
            agent = self.agents.get(step.agent_name)
            if agent is None:
                results.append(
                    AgentResult(
                        agent_name=step.agent_name,
                        status="failed",
                        summary=f"Unknown agent: {step.agent_name}",
                    )
                )
                continue
            logger.log("step_started", step_id=step.step_id, agent=step.agent_name)
            result = agent.run(step, ctx)
            results.append(result)
            ctx.artifacts[step.step_id] = result.artifacts
            ctx.artifacts[step.agent_name] = result.artifacts
            logger.log(
                "step_finished",
                step_id=step.step_id,
                agent=step.agent_name,
                status=result.status,
            )
        summary = self.provider.summarize(prompt, results)
        status = "ok" if all(result.status == "ok" for result in results) else "partial"
        memory.record_session(run_id, prompt, status)
        memory.close()
        logger.log("run_finished", status=status)
        return RunResult(
            run_id=run_id,
            prompt=prompt,
            plan=plan,
            agent_results=results,
            summary=summary,
            trace_path=str(logger.path),
        )
