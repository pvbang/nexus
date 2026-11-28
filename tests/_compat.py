"""Test compatibility helpers for running under minimal stdlib or full venv."""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent


def ensure_structlog() -> None:
    """Install a lightweight no-op structlog stub when structlog is absent."""
    if "structlog" in sys.modules:
        return
    try:
        import structlog  # noqa: F401
    except ImportError:
        stub = types.ModuleType("structlog")

        class _NoopLogger:
            def __getattr__(self, _name: str) -> Any:
                return lambda *args, **kwargs: None

        stub.get_logger = lambda *args, **kwargs: _NoopLogger()  # type: ignore[attr-defined]
        sys.modules["structlog"] = stub


def load_module_from_path(module_name: str, relative_path: str) -> types.ModuleType:
    """Load a Python module directly by repo-relative path without triggering package __init__."""
    if module_name in sys.modules:
        return sys.modules[module_name]
    full_path = REPO_ROOT / relative_path
    spec = importlib.util.spec_from_file_location(module_name, full_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not create spec for {full_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module
