"""Runtime configuration, loaded from the environment.

Model names are configuration, never hard-coded in agent classes, so the
project survives model renames and lets each role use a different model.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    project_root: Path
    max_steps: int = 5
    max_retries: int = 2
    timeout_seconds: float = 60.0
    orchestrator_model: str = "gemini-2.5-flash"
    specialist_model: str = "gemini-2.5-flash"
    fallback_model: str = "gemini-2.5-flash"

    @property
    def output_dir(self) -> Path:
        return self.project_root / "workspace" / "output"

    @property
    def trace_dir(self) -> Path:
        return self.project_root / "workspace" / "traces"

    @property
    def memory_db(self) -> Path:
        return self.project_root / "workspace" / "memory.db"

    @classmethod
    def from_env(cls, project_root: Path | None = None) -> Settings:
        root = project_root or Path.cwd()
        return cls(
            project_root=root.resolve(),
            max_steps=int(os.getenv("RELAY_MAX_STEPS", "5")),
            max_retries=int(os.getenv("RELAY_MAX_RETRIES", "2")),
            timeout_seconds=float(os.getenv("RELAY_TIMEOUT_SECONDS", "60")),
            orchestrator_model=os.getenv("ORCHESTRATOR_MODEL", "gemini-2.5-flash"),
            specialist_model=os.getenv("SPECIALIST_MODEL", "gemini-2.5-flash"),
            fallback_model=os.getenv("FALLBACK_MODEL", "gemini-2.5-flash"),
        )
