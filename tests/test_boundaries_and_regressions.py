"""Architectural boundary and security regression tests."""

from __future__ import annotations

import ast
import unittest
from pathlib import Path

from tests._compat import REPO_ROOT


class TestSecurityAndArchitectureBoundaries(unittest.TestCase):
    def test_system_router_not_mounted_on_public_router(self) -> None:
        router_src = (REPO_ROOT / "app/api/v1/router.py").read_text(encoding="utf-8")
        # system.router must be mounted on protected_router, not public_router
        self.assertIn("protected_router.include_router(system.router", router_src)
        self.assertNotIn("public_router.include_router(system.router", router_src)

    def test_auth_rejects_refresh_tokens_on_access_verification(self) -> None:
        auth_src = (REPO_ROOT / "app/core/auth.py").read_text(encoding="utf-8")
        self.assertIn('expected_type: str = "access"', auth_src)
        self.assertIn("def get_ws_user", auth_src)

    def test_websocket_endpoints_enforce_authentication(self) -> None:
        ws_src = (REPO_ROOT / "app/api/ws.py").read_text(encoding="utf-8")
        self.assertIn("verify_token", ws_src)
        self.assertIn("is_auth_enabled", ws_src)

    def test_security_audit_uses_dynamic_is_auth_enabled(self) -> None:
        audit_src = (REPO_ROOT / "app/security/audit.py").read_text(encoding="utf-8")
        self.assertIn("is_auth_enabled()", audit_src)
        self.assertNotIn("from app.core.auth import AUTH_ENABLED", audit_src)

    def test_cli_cmd_chat_has_no_undefined_session_id_variable(self) -> None:
        cli_path = REPO_ROOT / "app/cli.py"
        tree = ast.parse(cli_path.read_text(encoding="utf-8"), filename=str(cli_path))
        cmd_chat = next(
            (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "cmd_chat"),
            None,
        )
        self.assertIsNotNone(cmd_chat)
        assert cmd_chat is not None

        # Verify every Load of `session_id` has an earlier assignment or parameter in cmd_chat
        assigned = {arg.arg for arg in cmd_chat.args.args}
        for node in ast.walk(cmd_chat):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                assigned.add(node.id)
        for node in ast.walk(cmd_chat):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id == "session_id":
                self.assertIn(
                    "session_id",
                    assigned,
                    "cmd_chat references session_id without binding it",
                )

    def test_dockerfile_does_not_copy_gitignored_profiles(self) -> None:
        dockerfile = (REPO_ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertNotIn("developer_profile.json", dockerfile)
        self.assertNotIn("Hermes-agent", dockerfile)

    def test_no_legacy_branding_in_runtime_configs(self) -> None:
        for rel in ("litellm_config.yaml", "docker-compose.unified.yml", "app/api/v1/endpoints/openai_compat.py"):
            content = (REPO_ROOT / rel).read_text(encoding="utf-8").lower()
            self.assertNotIn("mekongai", content, f"Legacy branding found in {rel}")


if __name__ == "__main__":
    unittest.main()
