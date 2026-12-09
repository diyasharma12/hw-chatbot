"""Loads .env and exposes config as plain module-level constants."""

import os
import sys

from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "").strip()

DEFAULT_TIMEOUT = 10
SYSTEM_PROFILER_TIMEOUT = 20
MAX_TOOL_ROUNDS = 5
CPU_PERCENT_INTERVAL = 0.3


def require_llm_config() -> None:
    """Fail fast and clearly if .env isn't set up, instead of a confusing SDK error later."""
    missing = [
        name
        for name, value in [("GEMINI_API_KEY", GEMINI_API_KEY), ("GEMINI_MODEL", GEMINI_MODEL)]
        if not value
    ]
    if missing:
        print(
            f"Missing {', '.join(missing)} in .env. Copy .env.example to .env and fill it in.",
            file=sys.stderr,
        )
        sys.exit(1)
