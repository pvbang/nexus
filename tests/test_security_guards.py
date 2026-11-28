"""Tests for SSRF protection, secret scanning, and startup security validation."""

from __future__ import annotations

import types
import unittest

from tests._compat import ensure_structlog, load_module_from_path

ensure_structlog()
ssrf_mod = load_module_from_path("nexus_test_ssrf", "app/security/ssrf_guard.py")
secret_mod = load_module_from_path("nexus_test_secret_scanner", "app/security/secret_scanner.py")
bootstrap_sec = load_module_from_path("nexus_test_bootstrap_security", "app/bootstrap/security.py")


class TestSSRFGuard(unittest.TestCase):
    def test_blocks_localhost_private_and_cloud_metadata(self) -> None:
        guard = ssrf_mod.SSRFGuard()
        blocked_urls = [
            "http://127.0.0.1:8000/api/v1/system/config",
            "http://localhost:5432/",
            "http://169.254.169.254/latest/meta-data/",
            "http://10.0.0.1/internal",
            "file:///etc/passwd",
        ]
        for url in blocked_urls:
            with self.subTest(url=url):
                result = guard.validate_url_sync(url)
                self.assertFalse(result.safe, f"Expected SSRF block for {url}")

    def test_allows_public_https_url(self) -> None:
        guard = ssrf_mod.SSRFGuard()
        result = guard.validate_url_sync("https://example.com/documentation")
        self.assertTrue(result.safe)


class TestSecretScanner(unittest.TestCase):
    def test_detects_and_redacts_common_credentials(self) -> None:
        scanner = secret_mod.SecretScanner()
        sample = (
            "AWS=AKIAIOSFODNN7EXAMPLE "
            "GH=ghp_1234567890abcdef1234567890abcdef1234 "
            "OPENAI=sk-proj-abcdefghijklmnopqrstuvwxyz1234567890"
        )
        scan_result = scanner.scan(sample)
        self.assertTrue(scan_result.has_secrets)
        self.assertGreaterEqual(len(scan_result.findings), 2)

        redacted = scanner.scan_and_redact(sample)
        self.assertNotIn("AKIAIOSFODNN7EXAMPLE", redacted)
        self.assertNotIn("ghp_1234567890abcdef1234567890abcdef1234", redacted)


class TestStartupSecurityValidation(unittest.TestCase):
    def test_production_rejects_default_secrets_and_missing_terminal_key(self) -> None:
        bad_secret = types.SimpleNamespace(
            is_production=True,
            app_secret_key="change-me-in-production",
            jwt_secret_key="strong-jwt-secret",
            terminal_api_key="strong-term-key",
        )
        with self.assertRaises(RuntimeError):
            bootstrap_sec.validate_startup_security(bad_secret)

        missing_term = types.SimpleNamespace(
            is_production=True,
            app_secret_key="strong-app-secret",
            jwt_secret_key="strong-jwt-secret",
            terminal_api_key="",
        )
        with self.assertRaises(RuntimeError):
            bootstrap_sec.validate_startup_security(missing_term)

    def test_production_accepts_hardened_config(self) -> None:
        good = types.SimpleNamespace(
            is_production=True,
            app_secret_key="prod-app-secret-value",
            jwt_secret_key="prod-jwt-secret-value",
            terminal_api_key="prod-term-secret-value",
        )
        bootstrap_sec.validate_startup_security(good)


if __name__ == "__main__":
    unittest.main()
