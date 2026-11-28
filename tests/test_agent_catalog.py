"""Tests for the declarative YAML agent catalog loader (app/agents/catalog/)."""

from __future__ import annotations

import unittest

from app.agents.catalog_loader import (
    CATALOG_DIR,
    get_agent_template,
    list_agent_roles,
    load_agent_catalog,
)


class TestAgentCatalog(unittest.TestCase):
    def test_catalog_directory_contains_domain_manifests(self) -> None:
        yaml_files = sorted(p.name for p in CATALOG_DIR.glob("*.yaml"))
        self.assertGreaterEqual(len(yaml_files), 6)
        self.assertIn("core.yaml", yaml_files)
        self.assertIn("engineering.yaml", yaml_files)
        self.assertIn("security.yaml", yaml_files)

    def test_loads_all_builtin_templates_with_required_fields(self) -> None:
        catalog = load_agent_catalog()
        self.assertGreaterEqual(len(catalog), 75)

        required_fields = {
            "default_name",
            "avatar",
            "background",
            "personality",
            "expertise",
            "thinking_style",
            "knowledge",
            "tools",
        }
        for role, cfg in catalog.items():
            with self.subTest(role=role):
                self.assertIsInstance(cfg, dict)
                missing = required_fields - set(cfg.keys())
                self.assertFalse(missing, f"Role {role} missing fields: {missing}")
                self.assertTrue(str(cfg["default_name"]).strip())
                self.assertIsInstance(cfg["tools"], list)
                self.assertGreater(len(cfg["tools"]), 0)

    def test_core_roles_present_and_isolated_copy(self) -> None:
        roles = list_agent_roles()
        for expected in ("researcher", "developer", "analyst", "architect", "pentester"):
            self.assertIn(expected, roles)

        tpl = get_agent_template("developer")
        self.assertIsNotNone(tpl)
        assert tpl is not None
        tpl["default_name"] = "MUTATED"
        fresh = get_agent_template("developer")
        assert fresh is not None
        self.assertNotEqual(fresh["default_name"], "MUTATED")


if __name__ == "__main__":
    unittest.main()
