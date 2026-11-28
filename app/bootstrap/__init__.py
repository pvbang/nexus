"""
Nexus - Modular Application Bootstrap Package.

Decomposes FastAPI startup/shutdown lifecycle into cohesive units:
- ``security``: fail-fast production secret/key checks, SSRF guard, startup audit
- ``channels``: omnichannel registration, connection, and CoreOrchestrator routing
- ``background``: leader election, cron/watchdog/dreaming/MCP/OpenClaw services & shutdown
- ``lifespan``: FastAPI async lifespan context manager orchestrating startup & teardown
"""

from app.bootstrap.channels import setup_channels
from app.bootstrap.lifespan import lifespan

__all__ = ["lifespan", "setup_channels"]
