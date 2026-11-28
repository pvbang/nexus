"""
Nexus - Declarative Agent Catalog package.

Stores built-in agent role definitions as human-readable YAML manifests
under ``app/agents/catalog/`` so roles can be inspected, extended, or
overridden without editing Python service code.
"""

from app.agents.catalog_loader import (
    CATALOG_DIR,
    get_agent_template,
    list_agent_roles,
    load_agent_catalog,
)

__all__ = [
    "CATALOG_DIR",
    "get_agent_template",
    "list_agent_roles",
    "load_agent_catalog",
]
