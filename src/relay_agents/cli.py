"""Command-line interface: demo, run, eval."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from relay_agents.config import Settings
from relay_agents.evals import run_evals
from relay_agents.llm.base import LLMProvider
from relay_agents.llm.mock_client import MockProvider
from relay_agents.orchestrator import Orchestrator
from relay_agents.security.approval import ApprovalMode

DEMO_PROMPTS = (
    "Research my notes about agent systems and draft a short email about it",
    "Plan my study day and remember that I prefer morning deep work",
    "Check data/sample/app.log for the crash, then analyze data/sample/sales.csv",
)


def _provider(name: str, settings: Settings) -> LLMProvider:
    if name == "gemini":
        from relay_agents.llm.gemini_client import GeminiProvider

        return GeminiProvider(settings)
    return MockProvider()


def _approval_mode(args: argparse.Namespace) -> ApprovalMode:
    if getattr(args, "yes", False):
        return ApprovalMode.AUTO_APPROVE
    if getattr(args, "auto_deny", False):
        return ApprovalMode.AUTO_DENY
    return ApprovalMode.INTERACTIVE


def _print_result(result: object) -> None:
    summary = getattr(result, "summary", "")
    run_id = getattr(result, "run_id", "")
    trace_path = getattr(result, "trace_path", None)
    print(summary)
    print(f"\nrun_id: {run_id}")
    if trace_path:
        print(f"trace:  {trace_path}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="relay-agents",
        description="Relay: a typed, auditable multi-agent runtime powered by Gemini.",
    )
    parser.add_argument("--root", type=Path, default=Path.cwd(),
                        help="Project root (default: current directory)")
    sub = parser.add_subparsers(dest="command", required=True)

    demo = sub.add_parser("demo", help="Run the offline demo tasks (no API key needed)")
    demo.add_argument("--yes", action="store_true",
                      help="Approve the sandboxed file write in the demo")
    demo.add_argument("--auto-deny", action="store_true",
                      help="Block all writes (safe CI mode)")

    run = sub.add_parser("run", help="Run one request")
    run.add_argument("prompt")
    run.add_argument("--provider", choices=("mock", "gemini"), default="mock")
    run.add_argument("--yes", action="store_true", help="Auto-approve write tools")
    run.add_argument("--auto-deny", action="store_true", help="Block all write tools")

    sub.add_parser("eval", help="Run the deterministic evaluation suite")

    args = parser.parse_args(argv)
    settings = Settings.from_env(args.root)

    if args.command == "eval":
        report = run_evals(settings)
        print(json.dumps(report, indent=2))
        return 0 if report["passed"] else 1

    if args.command == "demo":
        mode = _approval_mode(args)
        if mode is ApprovalMode.INTERACTIVE:
            print("Demo runs offline with the mock provider. "
                  "You will be asked before any file is written.\n")
        orchestrator = Orchestrator(settings, MockProvider(), mode)
        for prompt in DEMO_PROMPTS:
            print(f"=== {prompt}\n")
            _print_result(orchestrator.run(prompt))
            print()
        return 0

    try:
        provider = _provider(args.provider, settings)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    result = Orchestrator(settings, provider, _approval_mode(args)).run(args.prompt)
    _print_result(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
