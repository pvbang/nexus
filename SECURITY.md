# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability in Nexus (authentication bypass, SSRF, command injection, sandbox escape, or secret leakage), **please do not open a public GitHub issue**.

Instead, report it privately via **GitHub Security Advisories** ("Report a vulnerability" in the repository's Security tab) with:

1. Affected endpoint, tool module, or component path.
2. Minimal reproduction steps or proof-of-concept.
3. Expected security boundary vs. observed behavior.

We aim to acknowledge reports within **48 hours** and release coordinated fixes promptly.

---

## Security Architecture Highlights

Nexus implements a **13-layer defense-in-depth model**:

1. **JWT Authentication & Token Typing**: Access vs. refresh token separation, constant-time credential verification, versioned token revocation (`JWT_TOKEN_VERSION`), and WebSocket JWT enforcement.
2. **Production Fail-Fast**: Boot aborts if `APP_ENV=production` is configured with default `APP_SECRET_KEY`, default `JWT_SECRET_KEY`, wildcard `CORS_ORIGINS=*`, or missing `TERMINAL_API_KEY`.
3. **Tool Policy Engine (`app/core/tool_policy.py`)**: Per-tool allow / deny / ask / sandbox policies with workspace path confinement (`TOOL_POLICY_WORKSPACE_ONLY=true`).
4. **Human-in-the-Loop Approvals (`app/core/approval.py`)**: High-impact operations pause for explicit operator approval.
5. **SSRF Guard (`app/security/ssrf_guard.py`)**: DNS pinning and private/link-local IP range blocking on outbound HTTP tools.
6. **Command Guard (`app/core/command_guard.py`)**: Static analysis and policy enforcement before shell execution.
7. **Exfiltration Guard (`app/core/exfiltration_guard.py`)**: Prevents sensitive workspace data from leaving via untrusted channels.
8. **Secret Scanner & Redaction (`app/security/secret_scanner.py`, `app/core/secret_redaction.py`)**: Redacts 20+ credential patterns across logs, tool outputs, and durable storage.
9. **Docker Sandbox Isolation (`app/sandbox/manager.py`)**: Configurable CPU, memory, timeout, and network caps.
10. **Rate Limiting & Session Mutex**: Sliding-window Redis rate limiter and per-session concurrency locks.
11. **Circuit Breaker & Resource Monitor**: Prevents provider cascading failures and runaway resource consumption.
12. **Atomic Writes & Audit Trail**: Crash-safe file writes and structured JSONL action logging.
13. **Authorization Gate & Rules of Engagement (`app/security/authorization_gate.py`)**: Enforces scope boundaries on security-assessment workflows.

---

## Production Hardening Checklist

Before exposing Nexus outside `localhost`:

- [ ] Set `APP_ENV=production` and `APP_DEBUG=false`
- [ ] Generate strong 32-byte hex values for `APP_SECRET_KEY`, `JWT_SECRET_KEY`, and `TERMINAL_API_KEY`
- [ ] Set `ADMIN_PASSWORD_HASH` (bcrypt) instead of plaintext `ADMIN_PASSWORD`
- [ ] Restrict `CORS_ORIGINS` to your exact HTTPS origin(s)
- [ ] Keep `SSRF_ALLOW_LOCALHOST=false` and `SSRF_ALLOW_PRIVATE=false`
- [ ] Put Nexus behind a TLS-terminating reverse proxy (Caddy / Nginx / Cloudflare)
- [ ] Bind PostgreSQL (`5433`) and Redis (`6380`) to `127.0.0.1` only
