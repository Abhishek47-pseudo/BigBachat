"""Shared pytest configuration and deterministic test environment fixtures."""

from __future__ import annotations

import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")

for path in (ROOT_DIR, BACKEND_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

# Ensure deterministic, offline-safe defaults for CI and local regression runs
os.environ.setdefault("ENVIRONMENT", "testing")
os.environ.setdefault("AI_DISABLE_LIVE_LLM", "true")
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
os.environ.setdefault("AUTH_ENABLED", "false")
