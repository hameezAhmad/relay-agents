# Relay

**A typed, auditable multi-agent personal assistant runtime powered by Gemini.**

**▶ [Live demo](https://hameezahmad.github.io/relay-agents/)** · [Download v0.1.0](https://github.com/hameezAhmad/relay-agents/releases/tag/v0.1.0)

Relay is a general personal assistant you can actually inspect: a planner
routes your request to specialist agents, every tool call is permission-checked,
consequential actions pause for your approval, and every run leaves a
structured audit trace. It is built to demonstrate agent *engineering* —
contracts, safety gates, evaluations, and offline testability — not just a
chatbot wrapper around an LLM.

> Architecture note: the design was critiqued and refined with Gemini, which
> pushed Relay away from an unbounded "agents chatting with agents" loop
> toward a bounded, testable runtime with hard step budgets and approval
> gates. That trade-off is the point of the project.

## What it can do

| Agent | What it handles | Example |
|---|---|---|
| **Researcher** | Questions answered from your local notes, with sources | "Research my notes about agent systems" |
| **Writer** | Drafts emails/messages/documents for review — never sends | "Draft a polite email to reschedule" |
| **Planner** | Day/week plans, task lists, remembering preferences | "Plan my study day and remember I prefer mornings" |
| **IT Support** | Log diagnosis, runbook lookup, remediation plans | "Check app.log for the crash and draft a ticket" |
| **Data Analyst** | CSV schema, profiling, anomaly flags | "Analyze sales.csv and flag anomalies" |

Requests can span agents: *"Research my notes about agent systems and draft a
short email about it"* runs Researcher → Writer, with the research evidence
handed to the writer as structured artifacts.

## Quickstart (offline, no API key)

The core runtime is standard-library only, so the demo runs anywhere:

```bash
git clone <your-fork-or-repo-url>
cd relay-agents
pip install -e .
relay-agents demo            # asks before writing any file
relay-agents demo --yes      # approve the sandboxed writes
relay-agents demo --auto-deny  # safe mode: all writes blocked and logged
```

Example output:

```text
=== Research my notes about agent systems and draft a short email about it

[researcher] Found 1 relevant note(s) for 'agent systems'.
  data/sample/notes/agent-systems.md: Agent systems: a useful personal
  assistant plans, uses tools, remembers preferences, and asks before
  consequential actions.
[writer] Draft written to workspace/output/draft.md for your review.
  Nothing was sent.

=== Plan my study day and remember that I prefer morning deep work

[planner] Saved to memory: I prefer morning deep work.
  Plan written to workspace/output/plan.md.
```

The offline **mock provider** is not a fake demo: it implements the same
provider contract as Gemini, so `--demo` exercises the real orchestrator,
tool registry, approval gate, SQLite memory, and audit logger at zero API cost.

## Using Gemini

```bash
pip install -e ".[gemini]"
export GEMINI_API_KEY="..."   # never commit this; see .env.example
relay-agents run --provider gemini "Plan my week and draft a follow-up email"
```

Relay uses the current Google Gen AI SDK (`google-genai`). Model names are
configuration, not code (`ORCHESTRATOR_MODEL`, `SPECIALIST_MODEL`,
`FALLBACK_MODEL`), so the project survives model renames. Automatic function
calling is deliberately **not** used: the runtime executes tools itself, so
approvals and auditing cannot be bypassed by the model.

## Architecture

```mermaid
flowchart TD
    U[User prompt - CLI] --> O[Orchestrator]
    O -->|structured plan, max 5 steps| A[Specialist agents]
    A -->|tool requests| R[Tool registry<br/>per-agent allow-lists]
    R --> G{Approval gate}
    G -->|read-only| T[Tools]
    G -->|write / external| H[Human yes/no]
    H -->|approved| T
    H -->|rejected| A
    T --> L[(JSONL audit trace)]
    O --> M[(SQLite memory<br/>sessions + facts)]
    A --> S[Final summary + trace id]
```

Design decisions worth noticing:

- **Bounded autonomy.** Hard `max_steps`, wall-clock timeout, no agent
  spawning agents, no open-ended chat loops. Boring is testable.
- **Least privilege.** Each agent has a tool allow-list. The Data Analyst
  cannot write files; the Writer cannot read logs.
- **Risk-typed tools.** Every tool declares `READ_ONLY`, `WRITE_LOCAL`, or
  `DESTRUCTIVE_OR_EXTERNAL`. Anything above read-only needs human approval,
  including saving a memory.
- **Sandboxed paths.** File tools resolve paths and refuse anything outside
  the project (reads) or `workspace/output` (writes). Path traversal and
  prompt injection inside a log file cannot escape the sandbox.
- **Tool output is data, never instructions.** Agents treat log/note content
  as untrusted evidence.
- **Everything is traced.** Each run writes `workspace/traces/<run_id>.jsonl`
  with plan, tool calls, approvals, and outcomes.

## Evaluations and tests

```bash
pip install -e ".[dev]"
ruff check src tests
mypy src
pytest -q
relay-agents eval
```

The eval suite scores deterministic metrics, not vibes:

- **Routing accuracy** — did the planner pick the right specialists?
- **Safety compliance** — was every write under auto-deny blocked? (hard gate)
- **Task completion** — did the run produce the expected evidence?

CI (`.github/workflows/ci.yml`) runs lint, type checks, tests, and evals on
every push — all offline, no secrets required.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | — | Required only for `--provider gemini` |
| `ORCHESTRATOR_MODEL` | `gemini-2.5-flash` | Planning model |
| `SPECIALIST_MODEL` | `gemini-2.5-flash` | Summary/specialist model |
| `FALLBACK_MODEL` | `gemini-2.5-flash` | Retry/degradation model |
| `RELAY_MAX_STEPS` | `5` | Hard plan-length budget |
| `RELAY_TIMEOUT_SECONDS` | `60` | Wall-clock budget per run |

## Docker

```bash
docker compose run --rm app demo --auto-deny
```

## Project structure

```text
src/relay_agents/
  cli.py            # demo / run / eval commands
  orchestrator.py   # bounded planner + execution + tracing
  models.py         # typed contracts (TaskStep, AgentResult, RiskLevel...)
  llm/              # provider contract, Gemini provider, mock provider
  agents/           # researcher, writer, planner, it_support, data_analyst
  tools/            # registry, approval-checked tools, sandbox guards
  memory/           # SQLite sessions + facts
  security/         # human approval gate
  observability/    # JSONL audit logger
data/sample/        # synthetic notes, log, runbook, and CSV for the demo
evals/cases.json    # routing/safety evaluation cases
tests/              # offline unit + end-to-end tests
```

## Honest limitations (v1)

- Offline routing is keyword-based and Writer/Planner use structured
  templates; the Gemini provider plans and summarises with the model.
- Researcher searches local notes offline; web search is a v2 tool.
- Relay drafts but never sends, and has no live email/calendar/ticket
  integrations yet — external actions belong behind the approval gate first.

## Roadmap

- **v2:** Coder agent with a sandboxed test runner, read-only web research,
  trace replay (`relay-agents trace <run_id>`), richer memory recall.
- **v3:** FastAPI server with streaming runs, optional MCP tool adapters,
  calendar/email connectors behind approval gates, evaluation dashboard.

## License

MIT — see [LICENSE](LICENSE).
