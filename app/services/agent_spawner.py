"""
Nexus - Agent Spawner Service.

Responsible for spawning new Agents with distinct roles, skills, and tools.
Inspired by MiroFish agent generation + IronClaw agent architecture.

Includes interview/introspection capabilities:
- Interview individual agents about their state, reasoning, opinions
- Batch interview multiple agents with the same question
- Interview all agents in a swarm
"""

import asyncio
import uuid
from typing import Any, Optional

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AgentSpawnError
from app.core.prompt_builder import get_prompt_builder
from app.models.database import AgentModel
from app.services.llm_client import LLMClient, get_core_llm

logger = structlog.get_logger(__name__)

# ══════════════════════════════════════════════════════════════════════
# Base Tools — every agent is granted access to these (sandbox + test).
# Merged with template-specific tools at spawn time.
# ══════════════════════════════════════════════════════════════════════
AGENT_BASE_TOOLS: list[str] = [
    # ── Sandbox & Execution ──
    "execute_code",           # Run code in sandboxed env (Python/JS/Bash)
    "execute_command",        # Shell command execution
    "install_packages",       # Install Python packages in sandbox

    # ── Filesystem ──
    "read_file",
    "write_file",
    "list_files",
    "create_directory",
    "search_files",
    "delete_file",
    "move_file",
    "copy_file",
    "find_workspace_file",    # 🔍 Cross-workspace file search (fixes Docker path issues)
    "get_workspace_info",     # 📂 Workspace path diagnostics

    # ── Code Editing ──
    "edit_file",              # Search/replace editing
    "apply_diff",             # Patch-style editing
    "patch_file",             # Line-based patching

    # ── Web & API ──
    "web_search",
    "fetch_url",
    "http_request",

    # ── Testing & Build ──
    "run_tests",              # Run test suite
    "run_build",              # Build/compile project
    "check_project_health",   # Quick health check
    "project_scaffold",       # Create new project structure
    "install_dependencies",   # Install project deps

    # ── Data & Output ──
    "generate_report",
    "generate_chart",

    # ── Task Working Memory (per-task docs) ──
    "task_doc_write",
    "task_doc_read",
    "task_doc_list",
    "task_doc_search",
    "task_doc_edit",

    # ── Code Navigation ──
    "list_code_definitions",  # List symbols in a file (AST-based)
    "codebase_search",        # Semantic search across code
    "find_definitions",       # Go-to-definition
    "find_references",        # Find all usages
    "find_imports",           # Trace import chains

    # ── Utility ──
    "calculate",
    "current_datetime",
    "git",                    # Git operations
    "database_query",         # SQL queries
    "compress",
    "extract",
]

# Enrichment map: if agent has a base tool, auto-add related tools
_ENRICHMENT_MAP = {
    "web_search": ["web_search_news", "web_search_academic", "web_search_knowledge"],
    "execute_code": ["install_packages"],
    "execute_command": ["git"],
    "browser_navigate": ["browser_screenshot", "browser_click", "browser_type", "browser_extract"],
    "browser_ai_action": ["browser_ai_extract", "browser_ai_navigate_flow"],
    "generate_report": ["generate_word_document", "generate_csv", "generate_pdf", "generate_excel"],
    "task_doc_write": ["task_doc_edit", "task_doc_search", "task_doc_delete"],
    "run_tests": ["run_build", "check_project_health"],
    "project_scaffold": ["install_dependencies", "build_project"],
    "docker_compose_up": ["docker_compose_down", "docker_build", "docker_run", "docker_exec", "docker_logs", "docker_ps", "docker_network"],
    "image_generate": ["analyze_image", "describe_image"],
    "text_to_speech": ["speech_to_text"],
    "start_dev_server": ["stop_dev_server", "list_dev_servers", "get_server_logs"],
    "database_query": [],
    "rag_search": ["rag_index", "document_search"],
    "visual_check": ["visual_check_responsive"],
    "search_files": ["list_code_definitions", "codebase_search", "find_definitions", "find_references", "find_imports"],
    "cve_lookup": ["threat_intel_enrich", "ioc_validate", "audit_log"],
    "osint_domain_profile": ["dns_lookup", "network_topology_map", "audit_log"],
    "ioc_validate": ["threat_intel_enrich", "audit_log"],
    "evidence_acquire": ["audit_log"],
    "blockchain_trace": ["wallet_cluster", "transaction_graph", "audit_log"],
    "wallet_cluster": ["blockchain_trace", "transaction_graph", "audit_log"],
    "malware_sandbox_analyze": ["evidence_acquire", "ioc_validate", "audit_log"],
    "mobile_forensics_extract": ["evidence_acquire", "audit_log"],
    "port_scan": ["tcp_connect", "dns_lookup", "network_probe", "network_topology_map", "audit_log"],
}


def build_agent_tool_list(template: dict[str, Any]) -> list[str]:
    """Build complete tool list for an agent: BASE_TOOLS + template + enrichment.

    Reusable by spawn_from_template and rebuild-prompts endpoint.
    """
    template_tools = list(template.get("tools") or [])

    seen: set[str] = set()
    tool_names: list[str] = []

    # Base tools (every agent)
    for t in AGENT_BASE_TOOLS:
        if t not in seen:
            seen.add(t)
            tool_names.append(t)

    # Template-specific tools
    for t in template_tools:
        if t not in seen:
            seen.add(t)
            tool_names.append(t)

    # Auto-enrich
    for base_tool, extra_tools in _ENRICHMENT_MAP.items():
        if base_tool in seen:
            for et in extra_tools:
                if et not in seen:
                    seen.add(et)
                    tool_names.append(et)

    return tool_names


# Predefined agent templates for common roles.
#
# NOTE: system_prompt is NOW auto-generated by PromptBuilder at spawn time.
# Templates only store description, personality, skills, tools metadata.
# The old _TOOL_INSTRUCTION (~40 lines duplicated per agent) is REMOVED.
# PromptBuilder.build_system_prompt(agent_type=role) generates everything
# including the tool catalog auto-generated from ToolRegistry.
#
# Each template now includes rich identity fields:
# - default_name: human-friendly name (not just "role Agent")
# - avatar: emoji representing the agent's domain
# - expertise: list of expertise tags for matching/display
# - thinking_style: how this agent approaches problems
# - background: deep domain knowledge description

from app.agents.catalog_loader import load_agent_catalog

# Built-in agent templates loaded declaratively from app/agents/catalog/*.yaml
AGENT_TEMPLATES: dict[str, dict[str, Any]] = load_agent_catalog()


class AgentSpawner:
    """
    Service for creating and managing Agents.

    Can create agents from predefined templates or let the Core LLM
    dynamically design new agents based on task requirements.

    Supports REUSING agents: if an idle agent matching the role exists,
    it will be reassigned to the new swarm instead of creating a new one.
    """

    def __init__(self, db: AsyncSession, llm: Optional[LLMClient] = None):
        self.db = db
        self.llm = llm or get_core_llm()

    @staticmethod
    def _default_agent_model() -> str:
        """Get actual agent model name from config instead of hardcoded default."""
        try:
            from app.config import get_settings
            _s = get_settings()
            return _s.agent_llm_model or _s.core_llm_model or "auto"
        except Exception:
            return "auto"

    async def find_reusable_agent(
        self,
        role: str,
        swarm_id: Optional[uuid.UUID] = None,
        required_expertise: Optional[list[str]] = None,
    ) -> Optional[AgentModel]:
        """
        Find an idle agent that can be reused for the requested role.

        Priority matching:
        1. Exact role match (idle, no swarm)
        2. Expertise overlap match (if required_expertise provided)

        An agent is reusable when:
        - Same role OR has matching expertise
        - Currently in 'idle' status (not belonging to any active swarm)
        - swarm_id = None (not assigned to any swarm)
        """
        from sqlalchemy import select

        # Priority 1: Exact role match
        result = await self.db.execute(
            select(AgentModel)
            .where(
                AgentModel.role == role,
                AgentModel.status == "idle",
                AgentModel.swarm_id.is_(None),
            )
            .order_by(AgentModel.updated_at.desc())
            .limit(1)
        )
        agent = result.scalar_one_or_none()

        # Priority 2: Expertise overlap match
        if not agent and required_expertise:
            result = await self.db.execute(
                select(AgentModel)
                .where(
                    AgentModel.status == "idle",
                    AgentModel.swarm_id.is_(None),
                )
                .order_by(AgentModel.updated_at.desc())
                .limit(20)
            )
            candidates = result.scalars().all()
            best_match = None
            best_score = 0
            for candidate in candidates:
                agent_expertise = candidate.expertise or []
                overlap = len(set(agent_expertise) & set(required_expertise))
                if overlap > best_score:
                    best_score = overlap
                    best_match = candidate
            if best_match and best_score >= 2:  # At least 2 expertise tags overlap
                agent = best_match
                logger.info(
                    "agent_reused_by_expertise",
                    agent_id=str(agent.id),
                    name=agent.name,
                    original_role=agent.role,
                    requested_role=role,
                    expertise_overlap=best_score,
                )

        if agent:
            # Assign agent to the new swarm
            agent.swarm_id = swarm_id
            agent.status = "active"
            logger.info(
                "agent_reused",
                agent_id=str(agent.id),
                name=agent.name,
                role=role,
                swarm_id=str(swarm_id) if swarm_id else None,
            )
        return agent

    async def release_agents(self, swarm_id: uuid.UUID) -> int:
        """
        Release all agents of a swarm after completion.

        Agents transition to 'idle' status and become available for reuse.
        """
        from sqlalchemy import select, update

        result = await self.db.execute(
            update(AgentModel)
            .where(AgentModel.swarm_id == swarm_id)
            .values(status="idle", swarm_id=None)
            .returning(AgentModel.id)
        )
        released_ids = result.all()
        count = len(released_ids)

        logger.info("agents_released", swarm_id=str(swarm_id), count=count)
        return count

    async def terminate_agent(self, agent_id: uuid.UUID) -> bool:
        """Terminate an agent (marks as terminated, does not delete from DB)."""
        from sqlalchemy import select

        result = await self.db.execute(
            select(AgentModel).where(AgentModel.id == agent_id)
        )
        agent = result.scalar_one_or_none()
        if agent:
            agent.status = "terminated"
            agent.swarm_id = None
            logger.info("agent_terminated", agent_id=str(agent_id))
            return True
        return False

    async def get_agent_stats(self) -> dict[str, Any]:
        """Get agent statistics grouped by status."""
        from sqlalchemy import func, select

        result = await self.db.execute(
            select(AgentModel.status, func.count(AgentModel.id))
            .group_by(AgentModel.status)
        )
        stats = {row[0]: row[1] for row in result.all()}
        stats["total"] = sum(stats.values())
        return stats

    async def spawn(
        self,
        role: str,
        name: Optional[str] = None,
        swarm_id: Optional[uuid.UUID] = None,
        parent_agent_id: Optional[uuid.UUID] = None,
        user_id: Optional[str] = None,
        overrides: Optional[dict[str, Any]] = None,
    ) -> AgentModel:
        """Convenience method: spawn agent from template by role.

        Proxies to spawn_from_template(). Accepts optional user_id for
        compatibility with orchestrator force-swarm calls (user_id is
        stored in overrides for audit trail).
        """
        _overrides = overrides or {}
        if user_id:
            _overrides["spawned_by"] = user_id
        return await self.spawn_from_template(
            role=role,
            name=name,
            swarm_id=swarm_id,
            parent_agent_id=parent_agent_id,
            overrides=_overrides,
        )

    async def spawn_from_template(
        self,
        role: str,
        name: Optional[str] = None,
        swarm_id: Optional[uuid.UUID] = None,
        parent_agent_id: Optional[uuid.UUID] = None,
        overrides: Optional[dict[str, Any]] = None,
    ) -> AgentModel:
        """Create an agent from an existing template.

        System prompt is auto-generated by PromptBuilder based on agent role.
        Tool catalog is built from ToolRegistry metadata, filtered by
        the template's `tools` list so agent only sees relevant tools.
        Now includes rich identity fields: avatar, expertise, thinking_style, background.
        """
        template = AGENT_TEMPLATES.get(role)
        if not template:
            raise AgentSpawnError(f"Unknown agent template: {role}")

        # Use template's default_name or generate one
        agent_name = name or template.get("default_name") or f"{role.title()} Agent #{uuid.uuid4().hex[:6]}"
        config = {**template}
        if overrides:
            config.update(overrides)

        # ── Merge tools: AGENT_BASE_TOOLS ∪ template tools ∪ enriched ──
        tool_names = build_agent_tool_list(config)
        config["tools"] = tool_names

        # Auto-generate system prompt via PromptBuilder (replaces _TOOL_INSTRUCTION)
        prompt_builder = get_prompt_builder()
        system_prompt = prompt_builder.build_system_prompt(
            agent_type=role,
            tool_names=tool_names,  # Filter: agent only sees its assigned tools
            include_self_solving=(role != "judge"),
        )

        agent = AgentModel(
            name=agent_name,
            role=role,
            description=config.get("description"),
            status="idle",
            personality=config.get("personality"),
            system_prompt=system_prompt,
            skills=config.get("skills", {}),
            tools=config.get("tools", []),
            llm_model=config.get("llm_model") or self._default_agent_model(),
            # Rich identity fields
            avatar=config.get("avatar"),
            expertise=config.get("expertise", []),
            thinking_style=config.get("thinking_style"),
            background=config.get("background"),
            parent_agent_id=parent_agent_id,
            swarm_id=swarm_id,
            config=overrides or {},
        )

        self.db.add(agent)
        await self.db.flush()

        logger.info(
            "agent_spawned_from_template",
            agent_id=str(agent.id),
            name=agent.name,
            role=role,
            avatar=agent.avatar,
            expertise=agent.expertise,
            tools_count=len(tool_names) if tool_names else 0,
        )
        return agent

    async def spawn_dynamic(
        self,
        task_description: str,
        swarm_id: Optional[uuid.UUID] = None,
        parent_agent_id: Optional[uuid.UUID] = None,
        constraints: Optional[dict[str, Any]] = None,
    ) -> AgentModel:
        """
        Automatically design and create a new agent based on task requirements.

        Core LLM will analyze the task and decide:
        - Appropriate role with unique identity
        - Rich personality & thinking style
        - Domain expertise tags
        - Required skills & tools

        The agent is designed to think independently,
        debate with other agents, and contribute deep specialized perspectives.
        """
        design_prompt = [
            {
                "role": "system",
                "content": (
                    "You are an Agent Designer for Nexus — a multi-agent AI system.\n\n"
                    "Given a task description, design an AI agent with UNIQUE identity and deep expertise.\n"
                    "The agent must be able to think independently, debate with other agents, and contribute "
                    "unique perspectives based on their expertise.\n\n"
                    "Return JSON with these fields:\n"
                    "- name: Creative, professional name that reflects expertise (NOT generic like 'Agent 1')\n"
                    "- role: one-word role identifier (e.g., researcher, developer, analyst)\n"
                    "- avatar: single emoji that represents this agent's domain\n"
                    "- description: 2-3 sentences describing what this agent does and why they're uniquely qualified\n"
                    "- personality: Brief but vivid personality description including communication style\n"
                    "- thinking_style: one of: systematic, creative, analytical, critical, pragmatic, empirical, empathetic, strategic, pedagogical, adversarial\n"
                    "- background: 2-3 sentences about this agent's 'experience' and deep domain knowledge\n"
                    "- expertise: list of 3-6 specific expertise tags (lowercase, underscore-separated)\n"
                    "- skills: dict of skill_name -> boolean (3-5 skills)\n"
                    "- tools: list of tool names from the categories below:\n"
                    "  WEB: web_search, web_search_news, web_search_academic, web_search_medical, fetch_url, http_request\n"
                    "  BROWSER: browser_navigate, browser_extract, browser_ai_action, browser_screenshot\n"
                    "  FILES: write_file, read_file, search_files, patch_file, list_files, edit_file\n"
                    "  CODE: execute_code, execute_command, install_packages\n"
                    "  DATA: generate_report, generate_chart, generate_word_document, generate_csv, generate_excel, generate_pdf\n"
                    "  DATABASE: database_query, rag_search, document_search\n"
                    "  DOCKER: docker_compose_up, docker_build, docker_run, docker_exec, docker_logs, docker_ps\n"
                    "  NETWORK: port_scan, tcp_connect, dns_lookup, network_probe, ssh_exec\n"
                    "  MEDIA: image_generate, analyze_image, text_to_speech, speech_to_text\n"
                    "  VISUAL: visual_check, visual_check_responsive\n"
                    "  COLLABORATION: delegate_task, invoke_specialist\n"
                    "  TRANSLATION: translate_text\n"
                    "  DEV SERVER: start_dev_server, stop_dev_server\n"
                    "  Choose ONLY tools relevant to the agent's domain. Don't include everything.\n"
                ),
            },
            {
                "role": "user",
                "content": f"Design an agent for this task:\n{task_description}",
            },
        ]

        if constraints:
            design_prompt.append({
                "role": "user",
                "content": f"Additional constraints: {constraints}",
            })

        try:
            design = await self.llm.chat_json(design_prompt, temperature=0.5)
        except Exception as e:
            logger.error("agent_design_failed", error=str(e))
            raise AgentSpawnError(f"Failed to design agent: {e}")

        # ── Enrich tool list (same as spawn_from_template) ──
        tool_names = list(design.get("tools") or [])
        # Ensure baseline tools for all dynamic agents
        for _baseline in ("web_search", "execute_code", "http_request",
                          "task_doc_write", "task_doc_read", "task_doc_list",
                          "read_file", "write_file"):
            if _baseline not in tool_names:
                tool_names.append(_baseline)
        _enrichment_map = {
            "web_search": ["web_search_news", "web_search_academic"],
            "execute_code": ["install_packages"],
        }
        for base_tool, extra_tools in _enrichment_map.items():
            if base_tool in tool_names:
                for et in extra_tools:
                    if et not in tool_names:
                        tool_names.append(et)

        # ── Build system_prompt via PromptBuilder (standardized) ──
        role = design.get("role", "generalist")
        try:
            prompt_builder = get_prompt_builder()
            system_prompt = prompt_builder.build_system_prompt(
                agent_type=role,
                tool_names=tool_names,
                skill_context=design.get("system_prompt", ""),
                include_self_solving=(role != "judge"),
            )
        except Exception as pb_err:
            # Fallback: use LLM-generated prompt if PromptBuilder fails
            logger.warning(
                "prompt_builder_fallback_dynamic",
                error=str(pb_err),
                role=role,
            )
            system_prompt = design.get("system_prompt") or ""

        agent = AgentModel(
            name=design.get("name", f"Dynamic Agent #{uuid.uuid4().hex[:6]}"),
            role=role,
            description=design.get("description"),
            status="idle",
            personality=design.get("personality"),
            system_prompt=system_prompt,
            skills=design.get("skills", {}),
            tools=tool_names,
            llm_model=design.get("llm_model") or self._default_agent_model(),
            # Rich identity fields from dynamic design
            avatar=design.get("avatar", "🤖"),
            expertise=design.get("expertise", []),
            thinking_style=design.get("thinking_style", "analytical"),
            background=design.get("background"),
            parent_agent_id=parent_agent_id,
            swarm_id=swarm_id,
            config={"designed_for": task_description, "constraints": constraints},
        )

        self.db.add(agent)
        await self.db.flush()

        logger.info(
            "agent_spawned_dynamic",
            agent_id=str(agent.id),
            name=agent.name,
            role=agent.role,
            avatar=agent.avatar,
            expertise=agent.expertise,
            task=task_description[:100],
        )
        return agent

    async def spawn_swarm_for_task(
        self,
        task_description: str,
        swarm_id: uuid.UUID,
    ) -> list[AgentModel]:
        """
        Analyze a task and automatically create an appropriate group of agents.

        Core LLM will decide how many agents are needed and what roles.
        """
        # Build available roles catalog dynamically from AGENT_TEMPLATES
        _role_catalog_lines = []
        for _role, _tmpl in AGENT_TEMPLATES.items():
            _avatar = _tmpl.get("avatar", "🤖")
            _desc = _tmpl.get("description", "")[:80]
            _expertise = ", ".join((_tmpl.get("expertise") or [])[:3])
            _role_catalog_lines.append(f"  - {_role} {_avatar}: {_desc} [{_expertise}]")
        _role_catalog = "\n".join(_role_catalog_lines)

        planning_prompt = [
            {
                "role": "system",
                "content": (
                    "You are a Swarm Planner for Nexus — a multi-agent system with "
                    f"{len(AGENT_TEMPLATES)} specialist agents across IT, science, business, creative, "
                    "humanities, and everyday domains.\n\n"
                    "Given a task, plan the OPTIMAL team of agents. Return JSON with:\n"
                    "- agents: list of agent definitions, each with:\n"
                    "  - role: agent role from the catalog below (or 'custom' for novel domains)\n"
                    "  - name: descriptive agent name\n"
                    "  - purpose: why this agent is needed for THIS specific task\n"
                    "  - custom_prompt: additional instructions if role is custom\n"
                    "- strategy: debate|consensus|hierarchical|parallel\n"
                    "- reasoning: why this team composition is optimal\n\n"
                    "## AVAILABLE AGENT ROLES\n"
                    f"{_role_catalog}\n\n"
                    "## PLANNING RULES\n"
                    "- Choose agents from DIFFERENT domains for diverse perspectives\n"
                    "- Keep teams small (2-5 agents) for efficiency\n"
                    "- Include a 'judge' or 'critic' for quality assurance in debates\n"
                    "- Match agent expertise to task requirements precisely\n"
                    "- For non-IT tasks (finance, science, law, etc.), use domain specialists\n"
                    "- Prefer 'debate' strategy when multiple perspectives add value\n"
                    "- Prefer 'hierarchical' when task has clear subtask decomposition\n\n"
                    "## CRITICAL: UNDERSTAND THE TASK INTENT\n"
                    "Read the task carefully. Match the PRIMARY INTENT to the right role:\n"
                    "- Task is about EARNING money/income/bounties/revenue → money_maker, bounty_hunter, developer\n"
                    "- Task is about ATTACKING/TESTING security of a target → pentester, recon_specialist\n"
                    "- Task is about ANALYZING code/data → analyst, researcher\n"
                    "- Task is about BUILDING software → developer, architect\n\n"
                    "DO NOT confuse these intents:\n"
                    "- 'earn money by finding bugs' = money_maker (earning is the goal)\n"
                    "- 'test this server for vulnerabilities' = pentester (security testing is the goal)\n"
                    "- Files like developer_profile.json, .env = system config, NOT hacking targets\n"
                    "- 'bounty' in earning context = money_maker, NOT pentester\n"
                ),
            },
            {
                "role": "user",
                "content": f"Plan a team for this task:\n{task_description}",
            },
        ]

        try:
            plan = await self.llm.chat_json(planning_prompt, temperature=0.5)
        except Exception as e:
            logger.error("swarm_planning_failed", error=str(e))
            raise AgentSpawnError(f"Failed to plan swarm: {e}")

        agents: list[AgentModel] = []
        agent_defs = plan.get("agents", [])
        reused_count = 0

        for agent_def in agent_defs:
            role = agent_def.get("role", "generalist")

            # Prioritize reusing an idle agent with the same role
            existing_agent = await self.find_reusable_agent(role, swarm_id)
            if existing_agent:
                agents.append(existing_agent)
                reused_count += 1
                continue

            # If no suitable agent found → create a new one
            if role in AGENT_TEMPLATES:
                agent = await self.spawn_from_template(
                    role=role,
                    name=agent_def.get("name"),
                    swarm_id=swarm_id,
                    overrides={"purpose": agent_def.get("purpose", "")},
                )
            else:
                agent = await self.spawn_dynamic(
                    task_description=agent_def.get("purpose", task_description),
                    swarm_id=swarm_id,
                )
            agents.append(agent)

        logger.info(
            "swarm_agents_ready",
            swarm_id=str(swarm_id),
            agent_count=len(agents),
            reused=reused_count,
            new_spawned=len(agents) - reused_count,
            roles=[a.role for a in agents],
            strategy=plan.get("strategy", "debate"),
        )
        return agents

    # ========================================
    # Agent Interview / Introspection
    # ========================================

    async def interview_agent(
        self,
        agent_id: uuid.UUID,
        question: str,
    ) -> dict[str, Any]:
        """
        Interview a specific agent — ask it about its state, reasoning, or opinions.

        Creates a temporary LLM conversation with the agent's system prompt + memory,
        sends the question, and returns the response.

        Works even when agent is not in an active swarm — recreates from template + memory.

        Returns:
            {"agent_id": str, "agent_name": str, "question": str, "response": str}
        """
        from sqlalchemy import select

        result = await self.db.execute(
            select(AgentModel).where(AgentModel.id == agent_id)
        )
        agent = result.scalar_one_or_none()
        if not agent:
            raise AgentSpawnError(f"Agent not found: {agent_id}")

        # Build interview conversation with agent's full context
        messages: list[dict[str, str]] = []

        # System prompt: agent identity + interview context
        system_content = agent.system_prompt or ""
        if agent.personality:
            system_content += f"\n\nYour personality: {agent.personality}"
        system_content += (
            "\n\nYou are being interviewed. Answer the question honestly based on "
            "your role, expertise, and any knowledge you have. Be specific and insightful."
        )
        messages.append({"role": "system", "content": system_content})

        # Load agent memory if available (persistent memory files)
        try:
            from app.memory.agent_memory_files import AgentMemoryFiles
            memory_files = AgentMemoryFiles(str(agent_id), agent.name)
            memory_prompt = memory_files.load_memory_prompt()
            if memory_prompt:
                messages.append({
                    "role": "system",
                    "content": f"Your memory context:\n{memory_prompt}",
                })
        except Exception:
            pass  # Graceful if memory unavailable

        messages.append({"role": "user", "content": question})

        try:
            llm_result = await self.llm.chat(
                messages,
                temperature=0.7,
                max_tokens=2048,
            )
            response = llm_result.get("content", "No response generated.")
        except Exception as e:
            logger.error(
                "interview_agent_failed",
                agent_id=str(agent_id),
                error=str(e),
            )
            response = f"Interview failed: {e}"

        logger.info(
            "agent_interviewed",
            agent_id=str(agent_id),
            agent_name=agent.name,
            question_preview=question[:80],
        )

        return {
            "agent_id": str(agent_id),
            "agent_name": agent.name,
            "role": agent.role,
            "question": question,
            "response": response,
        }

    async def interview_batch(
        self,
        agent_ids: list[uuid.UUID],
        question: str,
    ) -> list[dict[str, Any]]:
        """
        Interview multiple agents with the same question.

        Uses asyncio.gather() for parallel interviews.

        Returns:
            List of interview results, one per agent.
        """
        tasks = [
            self.interview_agent(aid, question)
            for aid in agent_ids
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        interviews: list[dict[str, Any]] = []
        for i, result in enumerate(results):
            if isinstance(result, BaseException):
                interviews.append({
                    "agent_id": str(agent_ids[i]),
                    "agent_name": "unknown",
                    "question": question,
                    "response": f"Interview error: {result}",
                    "error": True,
                })
            else:
                interviews.append(result)

        logger.info(
            "batch_interview_done",
            total=len(agent_ids),
            success=sum(1 for r in interviews if not r.get("error")),
        )
        return interviews

    async def interview_swarm(
        self,
        swarm_id: uuid.UUID,
        question: str,
    ) -> list[dict[str, Any]]:
        """
        Interview all agents in a swarm.

        Finds all agents belonging to the swarm and interviews them in parallel.
        """
        from sqlalchemy import select

        result = await self.db.execute(
            select(AgentModel).where(AgentModel.swarm_id == swarm_id)
        )
        agents = result.scalars().all()

        if not agents:
            # Fallback: look for recently active agents (may have been in this swarm)
            result = await self.db.execute(
                select(AgentModel)
                .where(AgentModel.status.in_(["idle", "active"]))
                .order_by(AgentModel.updated_at.desc())
                .limit(10)
            )
            agents = result.scalars().all()

        if not agents:
            return []

        agent_ids = [a.id for a in agents]
        return await self.interview_batch(agent_ids, question)

    # ========================================
    # Default Agent Seeding
    # ========================================

    async def seed_default_agents(self) -> list[AgentModel]:
        """
        Pre-populate DB with one agent per template role.

        Idempotent: skips roles that already have an idle agent.
        Called at startup or via API to ensure default agents exist.

        Returns list of newly created agents (empty if all existed).
        """
        from sqlalchemy import select

        created: list[AgentModel] = []

        for role, template in AGENT_TEMPLATES.items():
            # Check if agent for this role already exists
            result = await self.db.execute(
                select(AgentModel)
                .where(AgentModel.role == role)
                .limit(1)
            )
            existing = result.scalar_one_or_none()
            if existing:
                continue  # Already have an agent for this role

            try:
                agent = await self.spawn_from_template(role=role)
                created.append(agent)
                logger.info(
                    "default_agent_seeded",
                    role=role,
                    name=agent.name,
                    agent_id=str(agent.id),
                )
            except Exception as e:
                logger.warning(
                    "default_agent_seed_failed",
                    role=role,
                    error=str(e),
                )

        if created:
            await self.db.commit()
            logger.info(
                "default_agents_seeded",
                count=len(created),
                roles=[a.role for a in created],
            )

        return created
