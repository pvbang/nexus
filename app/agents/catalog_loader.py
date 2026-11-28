"""
Nexus - Declarative YAML Agent Catalog Loader.

Loads all ``*.yaml`` agent manifests from ``app/agents/catalog/`` (plus an
optional custom directory configured via ``NEXUS_AGENT_CATALOG_DIR``) into the
runtime ``AGENT_TEMPLATES`` dictionary.

Uses ``yaml.safe_load`` when PyYAML is available, and falls back to a minimal
stdlib parser tailored to the catalog schema so lightweight/test environments
without PyYAML can still load and validate every agent definition.
"""

from __future__ import annotations

import copy
import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

CATALOG_DIR = Path(__file__).resolve().parent / "catalog"

# Deterministic file load order so role ordering matches historical AGENT_TEMPLATES.
_PREFERRED_FILE_ORDER = (
    "core.yaml",
    "engineering.yaml",
    "security.yaml",
    "business.yaml",
    "science_research.yaml",
    "creative_humanities.yaml",
)


def _parse_scalar(raw: str) -> Any:
    """Parse a single YAML scalar emitted by the catalog serializer."""
    val = raw.strip()
    if val == "true":
        return True
    if val == "false":
        return False
    if val in ("null", "~", ""):
        return None
    if val == "[]":
        return []
    if val == "{}":
        return {}
    if val.startswith('"') and val.endswith('"'):
        return json.loads(val)
    if val.startswith("'") and val.endswith("'"):
        return val[1:-1].replace("''", "'")
    try:
        if "." in val:
            return float(val)
        return int(val)
    except ValueError:
        return val


def _parse_catalog_yaml_stdlib(text: str) -> dict[str, dict[str, Any]]:
    """Minimal stdlib YAML parser for Nexus agent catalog manifests.

    Supports the exact subset used in ``app/agents/catalog/*.yaml``:
    - Top-level ``agents:`` mapping
    - 2-space role keys
    - 4-space field keys with scalar values, ``|`` or ``|-`` block scalars,
      6-space list items (``- ...``), and 6-space nested key/value maps.
    """
    lines = text.splitlines()
    agents: dict[str, dict[str, Any]] = {}
    in_agents = False
    current_role: Optional[str] = None
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue

        indent = len(line) - len(line.lstrip(" "))

        if indent == 0:
            in_agents = stripped == "agents:"
            current_role = None
            i += 1
            continue

        if not in_agents:
            i += 1
            continue

        if indent == 2 and stripped.endswith(":"):
            current_role = stripped[:-1].strip()
            agents[current_role] = {}
            i += 1
            continue

        if indent == 4 and current_role is not None:
            key, _, rest = stripped.partition(":")
            key = key.strip()
            rest = rest.strip()

            if rest in ("|", "|-", "|+"):
                block_lines: list[str] = []
                i += 1
                while i < n:
                    bline = lines[i]
                    if bline == "":
                        block_lines.append("")
                        i += 1
                        continue
                    bindent = len(bline) - len(bline.lstrip(" "))
                    if bindent >= 6:
                        block_lines.append(bline[6:])
                        i += 1
                    else:
                        break
                # Strip trailing empty lines generated as visual separators between roles
                while block_lines and block_lines[-1] == "":
                    block_lines.pop()
                content = "\n".join(block_lines)
                if rest == "|":
                    content += "\n"
                elif rest == "|+":
                    content += "\n\n"
                agents[current_role][key] = content
                continue

            if rest == "":
                # Peek ahead to determine whether nested list or nested dict
                j = i + 1
                while j < n and (not lines[j].strip() or lines[j].strip().startswith("#")):
                    j += 1
                if j < n and lines[j].startswith("      - "):
                    items: list[Any] = []
                    i = j
                    while i < n:
                        sline = lines[i]
                        sstrip = sline.strip()
                        if not sstrip or sstrip.startswith("#"):
                            i += 1
                            continue
                        sindent = len(sline) - len(sline.lstrip(" "))
                        if sindent >= 6 and sstrip.startswith("- "):
                            items.append(_parse_scalar(sstrip[2:]))
                            i += 1
                        else:
                            break
                    agents[current_role][key] = items
                    continue
                if j < n and (len(lines[j]) - len(lines[j].lstrip(" "))) >= 6:
                    mapping: dict[str, Any] = {}
                    i = j
                    while i < n:
                        mline = lines[i]
                        mstrip = mline.strip()
                        if not mstrip or mstrip.startswith("#"):
                            i += 1
                            continue
                        mindent = len(mline) - len(mline.lstrip(" "))
                        if mindent >= 6 and ":" in mstrip:
                            mk, _, mv = mstrip.partition(":")
                            mapping[mk.strip()] = _parse_scalar(mv)
                            i += 1
                        else:
                            break
                    agents[current_role][key] = mapping
                    continue
                agents[current_role][key] = None
                i += 1
                continue

            agents[current_role][key] = _parse_scalar(rest)
            i += 1
            continue

        i += 1

    return agents


def _load_yaml_file(path: Path) -> dict[str, dict[str, Any]]:
    """Load a single YAML catalog manifest into a role -> config dictionary."""
    raw_text = path.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore[import-untyped]

        data = yaml.safe_load(raw_text) or {}
        if isinstance(data, dict) and isinstance(data.get("agents"), dict):
            return data["agents"]
        return data if isinstance(data, dict) else {}
    except ImportError:
        return _parse_catalog_yaml_stdlib(raw_text)


def _iter_catalog_files(catalog_dir: Path) -> list[Path]:
    """Return catalog YAML files in deterministic preferred order."""
    if not catalog_dir.is_dir():
        return []
    found = {p.name: p for p in catalog_dir.glob("*.yaml")}
    ordered: list[Path] = []
    for name in _PREFERRED_FILE_ORDER:
        if name in found:
            ordered.append(found.pop(name))
    for name in sorted(found):
        ordered.append(found[name])
    return ordered


@lru_cache(maxsize=4)
def _load_cached(catalog_dir_str: str, custom_dir_str: str) -> dict[str, dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    for path in _iter_catalog_files(Path(catalog_dir_str)):
        merged.update(_load_yaml_file(path))
    if custom_dir_str:
        custom_path = Path(custom_dir_str)
        if custom_path.is_dir():
            for path in _iter_catalog_files(custom_path):
                merged.update(_load_yaml_file(path))
    return merged


def load_agent_catalog(
    catalog_dir: Optional[Path] = None,
    *,
    fresh_copy: bool = False,
) -> dict[str, dict[str, Any]]:
    """Load all declarative agent role templates from YAML manifests.

    Args:
        catalog_dir: Optional override directory (defaults to ``app/agents/catalog``).
        fresh_copy: If True, return a deep copy safe for caller mutation.

    Returns:
        Dictionary mapping role slug -> template configuration dict.
    """
    base_dir = str((catalog_dir or CATALOG_DIR).resolve())
    custom_dir = os.environ.get("NEXUS_AGENT_CATALOG_DIR", "").strip()
    catalog = _load_cached(base_dir, custom_dir)
    return copy.deepcopy(catalog) if fresh_copy else catalog


def get_agent_template(role: str) -> Optional[dict[str, Any]]:
    """Return a copy of a single agent role template, or None if not found."""
    tpl = load_agent_catalog().get(role)
    return copy.deepcopy(tpl) if tpl is not None else None


def list_agent_roles() -> list[str]:
    """Return all registered agent role slugs from the YAML catalog."""
    return list(load_agent_catalog().keys())
