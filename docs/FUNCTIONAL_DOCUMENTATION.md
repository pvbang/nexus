# Nexus — Functional Documentation

**Autonomous Multi-Agent AI Platform for Orchestration, Continual Learning, and Execution**

Version 1.1.0 | Feature Reference & Demonstration | June 2026

---

## Executive Summary

Nexus is a next-generation multi-agent AI platform where specialized AI agents collaborate through a structured planning and debate pipeline to solve complex, long-running tasks. The platform autonomously plans, debates, executes tools, evaluates output quality, and learns from experience without constant manual intervention.

**Nexus is an AI operating system, not a simple chatbot**, capable of:
- Deploying **teams of 7+ specialized agents** working together on a single complex objective
- Running **adversarial structured debate** to challenge assumptions and elevate output quality
- **Self-evolving new tools** at runtime when capability gaps are detected
- **Learning continuously** from execution trajectories via XSkill
- Operating **without interruption** through a zero-downtime provider fallback chain
- Communicating across 9 platforms: Web, Telegram, Discord, Slack, WhatsApp, Email, SMS, Signal, and Matrix

---

## Table of Contents

1. [Web User Interface](#1-web-user-interface)
2. [Multi-Agent Orchestration](#2-multi-agent-orchestration)
3. [Structured Discussion](#3-structured-discussion)
4. [Agent Skills & XSkill Learning](#4-agent-skills--xskill-learning)
5. [Knowledge Graph](#5-knowledge-graph)
6. [Workspace & Artifacts](#6-workspace--artifacts)
7. [Multi-Channel Communication](#7-multi-channel-communication)
8. [Security Assessment Capabilities](#8-security-assessment-capabilities)
9. [Project Builder](#9-project-builder)
10. [Analytics & Monitoring](#10-analytics--monitoring)
11. [Case Studies (Real Test Results)](#11-case-studies-real-test-results)
12. [Application Scenarios](#12-application-scenarios)
13. [Competitive Advantages](#13-competitive-advantages)
14. [Future Capabilities](#14-future-capabilities)
15. [Platform Capabilities](#15-platform-capabilities)

---

## 1. Web User Interface

### 1.1. Chat Interface

![Chat Screen](../tests/1.%20screenshot%20chat%20screen.png)

A three-panel workspace designed for live agent observability:

- **Navigation bar:** Nexus brand header, view tabs (Chat, Artifacts, Agents, Skills, XSkill, Graph, More), online status, and active model indicator.
- **Left sidebar:** Session history management, full-text search, and new conversation creation.
- **Center panel:** Primary conversation workspace with real-time SSE streaming, rich Markdown rendering (tables, syntax-highlighted code blocks, headings, links), and multi-format file upload.
- **Right panel:** Live Agent Process timeline showing reasoning steps, root cause analysis, and tool execution flows.

**Core capabilities:**
- Token-by-token streaming over SSE
- Full Markdown rendering with syntax highlighting
- Upload and ingestion of 50+ document, code, image, and archive formats
- Interactive mid-execution decisions when an agent requests operator confirmation
- Automatic session titling and persistent session replay
- Dark / Light / System themes with customizable presets and accent colors

### 1.2. Multi-Task Dashboard

Monitor multiple concurrent tasks in real time:
- Color-coded execution timelines per task
- Lifecycle status badges (`pending`, `decomposing`, `planning`, `executing`, `completed`, `failed`)
- Real-time WebSocket progress updates
- Hierarchical parent-child subtask tree visualization
- System health indicators (CPU, RAM, active agents, queue depth)
- Provider health metrics (success rate and latency per provider)
- Background pipeline metrics (XSkill, Knowledge Graph indexing, ontology generation)

### 1.3. Terminal Panel

- ANSI-colored command output
- Live inspection of tool output (`git`, `npm`, `docker`, test runners)
- Interactive terminal for operator commands

### 1.4. Analytics Dashboard

- Time-series token consumption charts
- Cost breakdown per provider and model
- Model distribution percentages
- Hourly and daily usage patterns
- Top sessions by token usage
- Provider latency and success-rate comparisons
- Budget alerts and configurable limits

---

## 2. Multi-Agent Orchestration

### 2.1. How It Works

![Multi-Agent Execution](../tests/2.%20screenshot%20multi%20agent%20thinking%20and%20task%20excution.png)

When given a complex request, Nexus automatically:
1. **Assesses complexity** and selects the optimal team size
2. **Assigns specialist agents**, each with role-specific prompts, skills, and tools
3. **Builds a turn-based plan** (`Plan → Think → Discuss → Execute → Evaluate`)
4. **Runs structured debate** where agents challenge each other and synthesize consensus
5. **Enforces quality thresholds** (80%+ completion guardrail with momentum preservation)
6. **Produces a comprehensive `FINAL_REPORT.md`** grounded in execution evidence

The UI displays each agent's status badge, role label, discussion cards, and granular tool steps.

### 2.2. Agent Registry

![Agent Registry](../tests/3.%20screenshot%20multi%20agent%20info.png)

Master-detail management interface for all agents:
- **Sidebar:** Searchable directory of specialist roles (Research Specialist, Code Engineer, Data Analyst, Frontend Developer, Backend Developer, Content Writer, Team Coordinator, Quality Judge, Critical Analyst, System Architect, and more).
- **Detail view:** Tabs (`Overview`, `Chat`, `Logs`, `History`) displaying description, personality, thinking style, skills, tools, domain background, and model assignment.

**Key capabilities:**
- **79 built-in agent templates** defined declaratively in `app/agents/catalog/*.yaml` across engineering, security, science, business, and creative domains
- **Role-based tool scoping** matching each specialist's responsibilities
- **Dynamic runtime spawning** for emerging task requirements
- **Direct agent chat** for targeted interviews or follow-up questions
- **Sub-agent delegation** up to nesting depth 3

**Example team for a security assessment task:**

| Agent | Role | Specialization |
|-------|------|----------------|
| CVE Research Analyst | `leader` / `researcher` | CVE database research, vulnerability history, disclosure tracking |
| Vulnerability Researcher | `vulnerability_researcher` | Source code auditing, root cause analysis, patch diffing |
| Penetration Tester | `pentester` | PoC development, exploit validation, attack simulation |
| Exploit Engineer | `exploit_developer` | Payload crafting, exploit chaining, verification |
| Network Analyst | `network_analyst` | Traffic inspection, protocol analysis |
| Forensics Analyst | `forensics_analyst` | Evidence collection, crash analysis, ASAN triage |
| Security Audit Analyst | `analyst` | CVSS scoring, impact analysis, report synthesis |

### 2.3. Execution Flow & Self-Reflection

![Multi-Agent Execution Detail](../tests/2.%20screenshot%20multi%20agent%20thinking%20and%20task%20excution%202.png)

The Process panel surfaces live **Self-Reflection** checkpoints during execution:
- **Color-coded reflection cards:** Missing sources, strategy pivots, quality score, and next steps
- **Continuous quality tracking:** Real-time rubric scoring detecting coverage gaps
- **Adaptive pivoting:** Automatic strategy shifts when endpoints block or fail

![Execution Results](../tests/2.%20screenshot%20multi%20agent%20thinking%20and%20task%20excution%203.png)

Live tool execution visibility:
- Agents run Docker commands, Python scripts, tests, and scanners directly
- Structured stdout/stderr, HTTP responses, and error diagnostics appear inline
- Downstream agents consume upstream outputs seamlessly
- Healthy checkpoints confirm execution remains on track

---

## 3. Structured Discussion

### 3.1. Debate Protocol

Nexus coordinates adversarial collaboration across agents:

```text
Round 1: Challenge + Support
├── Agent A reviews Agent B's plan → highlights gaps or faulty assumptions
├── Agent B reviews Agent A's plan → validates strong points
└── Each agent outputs structured challenges and supports

Round 2: Rebuttal
├── Challenged agents defend their approach with evidence
└── OR accept valid critiques and update their plan

Synthesis:
├── agreed_approaches: Consensus strategies for execution
├── unresolved_disagreements: Open questions requiring verification
└── key_insights: Novel takeaways surfaced during debate
```

### 3.2. Benefits

- **Lower error rates:** Weak assumptions are challenged before execution begins
- **Fewer blind spots:** Multi-perspective review catches edge cases a single agent misses
- **Knowledge synthesis:** Produces stronger combined strategies than single-agent prompting
- **Full transparency:** Every challenge, rebuttal, and synthesis is visible in the UI

### 3.3. Discussion Cards in the UI

Rendered inline in the process stream:
- **Challenge cards:** Highlighted peer critiques
- **Rebuttal cards:** Responses and plan revisions
- **Synthesis cards:** Consolidated team consensus streamed live

---

## 4. Agent Skills & XSkill Learning

### 4.1. Skills Library

![Skills Library](../tests/4.%20screenshot%20multi%20agent%20skills.png)

The **Skills Hub** presents built-in portable `SKILL.md` modules as searchable cards with category tags, inspection drawers, and one-click rescanning.

**Skill categories:**

| Category | Skills |
|----------|--------|
| **Development** | API Builder, Python Developer, coding-agent, code-review, github, jupyter-live-kernel |
| **Research** | Web Research, Data Analyst, domain-intel, research |
| **Content** | Content Writer, Report Generator, architecture-diagram |
| **Systems** | System Admin, project-deploy, browser-use, kanban-orchestrator |
| **Engineering Quality** | systematic-debugging, test-driven-development, requesting-code-review |
| **Integrations** | himalaya (email), canvas (OpenClaw), webhook-subscriptions, native-mcp |

New skills can be authored at runtime and hot-loaded via `scaffold_skill()` and `reload_skills()`.

### 4.2. XSkill Continual Learning

![XSkill Learning](../tests/5.%20screenshot%20%20agent%20XSkill%20—%20Continual%20Learning.png)

The **XSkill — Continual Learning** dashboard tracks:
- **Summary statistics:** Learned skills, accumulated experiences, and effectiveness ratings
- **Tabs:** Skills (reusable workflows), Experiences (tactical lessons), and analytics
- **Skill detail view:** Phased execution plans mapped to specialist roles

**Continual learning pipeline:**
1. **Experience Capture:** Records successful trajectories after non-trivial tasks
2. **Critique:** LLM-as-judge grades completeness, correctness, efficiency, methodology, and output quality
3. **Skill Extraction:** Distills successful plans into reusable multi-phase workflows
4. **Trajectory Compression:** Exports compact SFT training records
5. **Tree Search:** Beam search (`max_depth=3`, `branching_factor=3`) selects optimal skill compositions

**Impact:**
- Proven workflows are automatically injected into similar future tasks at top budget priority (score 90)
- Quality improves progressively across repeated task domains
- Faster convergence on recurring engineering and research workflows

### 4.3. Self-Evolution

Agents can synthesize new MCP tools on demand:
- Detect a missing capability and scaffold a custom Python tool module
- Generate validated implementations with OpenAI-compatible parameter schemas
- Test in isolation and dynamically register into the active session
- Persist under `app/mcp/tools/custom/` for future reuse

---

## 5. Knowledge Graph

### 5.1. Graph Visualization

![Knowledge Graph](../tests/6.%20screenshot%20Agent%20KnowledGraph.png)

Interactive force-directed network visualization:
- **Header metrics:** Total nodes and edges
- **12 color-coded entity types:** Organization, Protocol, Technology, Framework, Concept, Tool, Repository, Person, Company, Method, Platform, Product
- **Typed edges:** Semantic relations such as `caused_by`, `part_of`, `uses`, `affects`, `contains`, `created_by`
- **Controls:** Type filters, zoom/pan, fullscreen, and live refresh

### 5.2. Automatic Population

- Document indexing extracts named entities and relations automatically
- Task execution findings enrich the graph incrementally
- LLM-driven ontology generation organizes domain concepts

### 5.3. Graph-Powered Retrieval

Hybrid RAG leverages the graph for relationship-aware retrieval, multi-hop reasoning (`A → B → C`), and connected context enrichment.

---

## 6. Workspace & Artifacts

### 6.1. Task Workspace Layout

![Workspace](../tests/screenshot%20agent%20artifacts%20workspace%20worktree%20Context%20and%20Work.png)

Each task executes in an isolated workspace directory:

```text
workspace_data/tasks/{task_id}/
├── _context/              # Orchestration metadata & audit trail
│   ├── TASK_BRIEF.md      # Mission statement & team roster
│   ├── ROE.md             # Rules of Engagement
│   ├── TODO.md            # Living checklist
│   ├── ACTIVITY.md        # Full untruncated execution log
│   ├── DECISIONS.md       # Strategic decision log
│   ├── CONTEXT_INDEX.md   # Cross-reference index
│   ├── FINAL_REPORT.md    # Synthesized final report
│   ├── LEDGER.jsonl       # Structured agent ledger
│   └── EPOCHS.jsonl       # 10-turn epoch summaries
│
└── _work/                 # Agent deliverables (code, reports, data, evidence)
```

### 6.2. Artifact Viewers

![Artifacts](../tests/screenshot%20agent%20artifacts%20TASK_BRIEF.md.png)

Built-in previewers support 9 content categories:

| Format | Viewer |
|--------|--------|
| PDF | PDF.js renderer |
| DOCX | Document parser & rich display |
| Markdown | Rendered GitHub-flavored Markdown |
| Code | Syntax-highlighted viewer |
| HTML | Sandboxed preview |
| Image | Interactive image viewer |
| Audio | Inline audio player |
| Video | Inline video player |
| Generic | Plain-text inspector |

### 6.3. Generated Deliverables

Agents automatically organize reports, source code, PoC scripts, structured datasets (JSON/CSV/XLSX), screenshots, logs, and container configurations inside `_work/`.

---

## 7. Multi-Channel Communication

### 7.1. Supported Platforms (9)

| Platform | Features |
|----------|----------|
| **Web UI** | Full chat workspace, SSE streaming, live process timeline |
| **Telegram** | Rich messages, inline keyboards, file sharing |
| **Discord** | Slash commands, embeds, thread & guild support |
| **Slack** | Block Kit, Socket Mode, interactive actions |
| **WhatsApp** | Text and media messaging |
| **Email** | Thread tracking, attachments, HTML formatting |
| **SMS** | Concise notifications via Twilio |
| **Signal** | End-to-end encrypted messaging |
| **Matrix** | Decentralized E2EE rooms |
| **Webhook** | Generic HTTP event integrations |

### 7.2. Unified Routing

Agents share state across channels, adapt media formatting per transport, and route replies accurately back to the originating conversation.

---

## 8. Security Assessment Capabilities

### 8.1. Authorized Penetration Testing Workflow

For explicitly authorized engagements (`pentest_scope.yaml`), Nexus automates end-to-end assessment phases:
1. **ROE Generation:** Generates scope-locked Rules of Engagement with MITRE ATT&CK mappings
2. **Reconnaissance:** DNS mapping, port discovery, service and stack fingerprinting
3. **Vulnerability Analysis:** CVE research, attack surface mapping, CVSS scoring
4. **Exploitation Validation:** Controlled PoC development and exploit chain verification
5. **Post-Exploitation Analysis:** Privilege escalation and lateral movement assessment
6. **Evidence Collection:** Forensics, crash triage, ASAN reports, structured logs
7. **Reporting:** OWASP-aligned findings reports and remediation plans

**PTES Phase Progression:**

| Phase | Min Rounds | Next Phase |
|-------|------------|------------|
| `RECON` | 2 | `ENUMERATION` |
| `ENUMERATION` | 2 | `VULNERABILITY_SCAN` |
| `VULNERABILITY_SCAN` | 3 | `EXPLOITATION` |
| `EXPLOITATION` | 3 | `POST_EXPLOITATION` |
| `POST_EXPLOITATION` | 2 | `REPORTING` |
| `REPORTING` | 1 | `RECON` (re-test cycle) |

### 8.2. Docker Security Toolkit

Pre-built container (`--profile tools`) including `nmap`, `masscan`, `jadx`, `apktool`, `frida-tools`, `objection`, `mitmproxy`, `nuclei`, `ffuf`, `sqlmap`, `pwntools`, and `impacket`.

### 8.3. MITRE ATT&CK Integration

Findings are mapped directly to ATT&CK techniques for consistent categorization, risk scoring, and defensive prioritization.

---

## 9. Project Builder

### 9.1. Pipeline

```text
Blueprint → Scaffold → Implement → Test → Visual QA
```

1. **Blueprint:** Generates architecture, data models, API routes, and build order
2. **Scaffold:** Creates directory layout and installs dependencies
3. **Implement:** Generates production modules in dependency order
4. **Test:** Executes builds and automated test suites with error pattern auto-fixing
5. **Visual QA:** Captures multi-viewport screenshots via Playwright and evaluates UI quality

### 9.2. Highlights

- Reusable templates for web apps, APIs, and full-stack projects
- Iterative quality refinement loop until quality targets are met
- Managed dev server lifecycle with live preview URLs

---

## 10. Analytics & Monitoring

- **Token Usage Analytics:** Live token tracking, cost breakdowns per provider/model, hourly usage trends, and budget alerts
- **System Health:** Per-provider latency and success rates, circuit breaker status, queue depth, and background job metrics
- **Task Analytics:** Completion rates, agent performance comparisons, quality score trends, and XSkill learning curves

---

## 11. Case Studies (Real Test Results)

### 11.1. Case Study 1: Authorized Enterprise Web Portal Security Assessment

**Task:** Execute an authorized black-box security assessment against a staging enterprise portal stack (`portal.staging.example`) — from initial reconnaissance through exploitability validation.

**Team deployed:** 7 specialized agents (Recon Lead, Vulnerability Hunter, Pentester, Exploit Engineer, Network Analyst, Forensics Analyst, OSINT Collector)

**Execution Summary:**

| Phase | Results |
|-------|---------|
| **Reconnaissance** | DNS mapping, service port discovery, TLS analysis, subdomain enumeration |
| **Stack Fingerprinting** | Next.js 14 frontend, ASP.NET Core + ABP Framework API, CMS, MinIO S3 object storage, Elasticsearch on Kubernetes |
| **Vulnerability Identification** | 5 vulnerability classes identified and triaged |
| **PoC Development** | 4 Python verification scripts authored |
| **Evidence Collection** | 120+ exposed configuration artifacts archived and redacted |

**Key Findings Verified:**
1. **Elasticsearch CVE-2021-44228 (Log4j)** — Tested; confirmed patched with outbound egress blocked
2. **MinIO CVE-2023-28432** — Tested; confirmed authenticated endpoint enforcement
3. **ABP Framework Mass Assignment** — Identified with reproducible PoC
4. **Weak default credential hygiene** — Verified role-elevation risk on staging admin account
5. **Unauthenticated bucket/API exposure** — Identified misconfigured object storage and user directory leakage

**Outcome:** Completed full reconnaissance, vulnerability mapping, OWASP-structured reporting, and prioritized remediation guidance (66% objective score; RCE prevented by existing defensive controls, accurately documented without fabrication).

**Artifacts Size:** 34 MB (reports, PoC scripts, execution logs, sanitized evidence).

---

### 11.2. Case Study 2: CVE-2026-23918 Vulnerability Research (Apache HTTP Server)

**Task:** Research, construct an isolated lab, and reproduce CVE-2026-23918 — an Apache HTTP Server 2.4.66 `mod_http2` double-free vulnerability.

**Team deployed:** 7 agents (Researcher, Vulnerability Researcher, Lab Builder, Exploit Engineer, Pentester, Forensics Analyst, Security Auditor)

**Execution Summary:**

| Phase | Results |
|-------|---------|
| **Research** | Full CVE analysis and source-level root cause identification |
| **Lab Build** | Isolated Docker container with ASAN-instrumented Apache 2.4.66 |
| **Reproduction** | 3 distinct HTTP/2 trigger vectors implemented |
| **Evidence** | 32 independent crash events captured |
| **Analysis** | Source audit (`h2_mplx.c`), ASAN traces, and GDB output |

**Key Metrics:**

| Metric | Result |
|--------|--------|
| **CVSS Score** | 9.8 CRITICAL (re-scored from initial 8.8) |
| **Crash Rate** | 100% (32/32 attempts) |
| **Crash Signals** | 31× SIGSEGV (11), 1× SIGABRT (6) |
| **Reproducibility** | Deterministic (sequential callback execution, not a race condition) |
| **Trigger Complexity** | Minimal (2 HTTP/2 frames, 76 bytes, unauthenticated) |
| **Root Cause** | Duplicate entry in `m->spurge` array (`h2_mplx.c:606`) |
| **Deliverables** | Isolated Dockerfile, 3 PoC scripts, standalone `h2ghost.py` detector |

**Outcome:** Vulnerability confirmed with 100% deterministic reproduction, full root-cause trace, and a production-ready detection script.

---

### 11.3. Capabilities Demonstrated

| Capability | Evidence |
|------------|----------|
| **Multi-agent coordination** | 7 specialists collaborating across 5–6 turns |
| **Autonomous planning** | End-to-end execution from zero initial context |
| **Runtime tool creation** | Automated PoC scripts and standalone detectors |
| **Evidence rigor** | ASAN traces, crash dumps, structured verification logs |
| **Lab automation** | Automated ASAN-instrumented Docker test environments |
| **Adaptive strategy** | Automatic strategy pivots when initial vectors are blocked |
| **Continual learning** | Extracted skills retained for future security assessments |

---

## 12. Application Scenarios

- **Cybersecurity:** Authorized penetration testing, CVE research, code/config security auditing, incident forensics, red-team simulation, bug bounty workflows
- **Software Engineering:** Full-stack scaffolding, multi-perspective code reviews, automated debugging, refactoring, test generation, technical documentation
- **Research & Analysis:** Deep multi-source research with citations, statistical analysis, competitive benchmarking, technical due diligence
- **Enterprise Operations:** DevOps automation, technical writing, omnichannel support, DAG workflow orchestration, proactive monitoring
- **Education & Training:** Personalized memory-aware tutoring, automated lab provisioning, curriculum and assessment generation

---

## 13. Competitive Advantages

### 13.1. Comparison Matrix

| Feature | Nexus | ChatGPT | Claude Code | AutoGPT | CrewAI | LangGraph |
|---------|-------|---------|-------------|---------|--------|-----------|
| **Multi-Agent** | 7+ agents, structured debate | Single | Single | Sequential | Sequential | Graph-based |
| **Memory** | 4-layer progressive (L0→L3) | Limited | Session | File-based | None | Custom |
| **Continual Learning** | XSkill + trajectory export | None | None | None | None | None |
| **Tools** | 192+ MCP tools + self-evolve | Plugins | MCP | Limited | Limited | Custom |
| **Provider Lock-in** | None (8+ providers) | OpenAI | Anthropic | OpenAI | Any | Any |
| **Self-Healing** | Circuit breaker + fallback chain | No | No | No | No | No |
| **Free Tier Support** | Built-in (Kilo/Pollinations/g4f) | No | No | No | Depends | No |
| **Self-Hosted** | Single Docker Compose command | No | No | Yes | Yes | Yes |
| **Security Toolkit** | Full pentest & ROE framework | None | None | None | None | None |
| **Knowledge Graph** | Auto-populated GraphRAG + RAG | No | No | No | No | No |
| **Debate Protocol** | 2-round adversarial debate | No | No | No | No | No |
| **Channels** | 9 platforms | 1 | 1 | 1 | 1 | 1 |
| **Crash Recovery** | PostgreSQL checkpoint + resume | No | No | No | No | No |

### 13.2. Key Differentiators

1. **Adversarial Structured Debate:** Agents actively challenge and refine peer plans across two structured rounds before execution.
2. **4-Layer Progressive Memory + Dreaming:** Automatic distillation from raw events to scenes, personas, and offline sleep consolidation.
3. **Zero-Downtime Resilience:** Per-provider circuit breakers, credential rotation, and a free-tier fallback chain keep tasks running continuously.
4. **Runtime Self-Evolution:** Agents create, validate, and register new tools when built-in tools are insufficient.
5. **Quality-Driven Completion:** Deterministic guardrails prevent premature completion and trigger metacognitive recovery when progress stalls.
6. **Complete Execution Transparency:** Real-time SSE event streaming and untruncated `ACTIVITY.md` audit trails.
7. **13-Layer Defense-in-Depth:** From SSRF pinning and CommandGuard to human-in-the-loop approvals and secret redaction.

---

## 14. Future Capabilities

- **Short-Term (3–6 months):** Real-time voice interface, automated visual QA expansion, community skill marketplace, multi-tenant organization isolation
- **Medium-Term (6–12 months):** Long-running autonomous research programs, privacy-preserving federated learning, live multi-user collaboration, native mobile apps, third-party plugin marketplace
- **Long-Term Vision:** General-purpose enterprise AI operating system, distributed cross-instance orchestration, hardware/IoT bridges, self-optimizing harness tuning

---

## 15. Platform Capabilities

### 15.1. GitHub Automation & Bug Bounty
12 dedicated tools (`github_tools` + `bounty_tools`): fork, clone, PR creation, issue discovery, target verification, PR review monitoring, earnings ledger, and submission packaging.

### 15.2. Batch Execution
Execute prompts across multiple models or sessions in parallel via `POST /api/v1/batch/run`, tracked at `/admin/batch`.

### 15.3. Cron Scheduler & Skill Runner
Recurring tasks via APScheduler + croniter (`/api/v1/cron/jobs`) and on-demand/scheduled skill execution (`/api/v1/skill-runner/*`).

### 15.4. Hermes Agent Bridge
In-process MCP bridge exposing `hermes_agent_chat`, `hermes_code_edit`, `hermes_terminal`, and `hermes_search` under `/api/v1/hermes/*`.

### 15.5. Persistent Workflow Engine
Restart-safe DAG workflows stored in `.workflows.json` with Kahn topological ordering, parallel step batches (max 3), variable interpolation, and configurable failure handling (`stop` / `continue` / `retry`).

### 15.6. Plugin System & Approval Workflow
- **Backend & Frontend Plugins:** Manifest-driven discovery, lifecycle hooks, typed UI slots, and health diagnostics (`/api/v1/plugins/*`)
- **Human-in-the-Loop Approvals:** High-risk actions pause for explicit operator approval (`/api/v1/approvals/approve|deny`)

### 15.7. Session State, History & Interactive Decisions
- Durable session snapshots and deterministic event replay (`/api/v1/session-state/{id}/state|events`)
- Full-text session history search (`/api/v1/history`)
- Mid-execution interactive decisions (`/api/v1/decisions/{id}/answer`)

### 15.8. Extended Intelligence Toolkit
Blockchain tracing and wallet clustering, sandboxed malware and mobile forensics, lazy-loaded ADB/Frida device bridge, and cloud CLI execution.

### 15.9. Document Processing & Public Gateway
- **Document Processing:** MarkItDown ingestion for 50+ formats with OCR support
- **Public Gateway (port 18800):** Isolated minimal public surface with tokenized public inbox and 300s proxy timeout
- **OpenAI-Compatible API:** Drop-in `/v1/chat/completions` and `/v1/models` endpoints

### 15.10. Interface & Theming
- Pure English interface designed for international open-source collaboration
- Full Dark / Light / System themes with presets and custom accent colors

---

## Appendix A: Screenshot Gallery

| # | Screenshot | Description |
|---|------------|-------------|
| 1 | `1. screenshot chat screen.png` | Primary chat interface with multi-agent task |
| 2 | `2. screenshot multi agent thinking and task excution.png` | Multi-agent orchestration timeline with color-coded tasks |
| 3 | `2. screenshot multi agent thinking and task excution 2.png` | Vulnerability analysis & self-reflection cards |
| 4 | `2. screenshot multi agent thinking and task excution 3.png` | Live tool execution output |
| 5 | `3. screenshot multi agent info.png` | Agent registry and specialist details |
| 6 | `4. screenshot multi agent skills.png` | Skills Hub grid view |
| 7 | `5. screenshot agent XSkill — Continual Learning.png` | XSkill continual learning dashboard |
| 8 | `6. screenshot Agent KnowledGraph.png` | Interactive Knowledge Graph visualization |
| 9 | `screenshot agent artifacts TASK_BRIEF.md.png` | Task brief artifact preview |
| 10 | `screenshot agent artifacts workspace worktree Context and Work.png` | Task workspace directory tree |

---

## Appendix B: Case Study Output Metrics

### Case Study 1 (Authorized Staging Portal Assessment)

| Metric | Value |
|--------|-------|
| Total agents deployed | 7 |
| Execution turns | 5 |
| Total artifacts generated | 150+ files |
| Python verification scripts | 7 |
| Misconfigured artifacts collected | 120+ |
| Reports generated | 8 comprehensive reports |
| Total workspace size | 34 MB |
| Final progress | 66% |
| Vulnerability classes identified | 5 |

### Case Study 2 (CVE-2026-23918 Research)

| Metric | Value |
|--------|-------|
| Total agents deployed | 7 |
| Execution turns | 6 |
| Total artifacts generated | 30+ files |
| PoC & detection scripts | 4 |
| Crash events captured | 32 |
| Crash rate achieved | 100% |
| CVSS score determined | 9.8 CRITICAL |
| Source code analyzed | 32+ KB |
| Total workspace size | 2.9 MB |
| Final verdict | VULNERABILITY CONFIRMED |

---

## Appendix C: Quick Start Guide

### 5-Minute Deployment

```bash
# 1. Clone repository
git clone <repo-url> nexus && cd nexus

# 2. Configure environment (leave API keys blank to use free tier)
cp .env.example .env

# 3. Build and start stack
docker compose up -d --build

# 4. Access services
# Web UI:   http://localhost:8899
# API Docs: http://localhost:8899/api/docs
```

### Running Your First Task

1. Open `http://localhost:8899` in your browser.
2. Enter a task in Chat (e.g., `"Research CVE-2024-1234 and summarize mitigations"`).
3. Watch agents organize, debate, and execute tools live in the Process panel.
4. Inspect generated deliverables and reports in the Artifacts tab.

### Zero-Key Free Tier

Nexus works out of the box without paid API keys using its built-in fallback chain:
- **Kilo Gateway:** 200 free requests/hour
- **Pollinations AI:** Unlimited free inference
- **g4f (GPT4Free):** Free anonymous multi-provider fallback

---

## Appendix D: Technical Capability Summary

| Metric | Value |
|--------|-------|
| **Registered MCP tools** | 192+ (plus unlimited runtime self-evolution) |
| **Agent templates** | 79 specialized templates (`app/agents/catalog/*.yaml`) |
| **LLM providers** | 8+ (Bedrock, OpenAI, Gemini, OpenRouter, Kilo, Pollinations, g4f, Local) |
| **Communication channels** | 9 platforms |
| **Memory layers** | 4 (L0→L3) + Dreaming Engine |
| **Security layers** | 13 defense-in-depth layers |
| **Built-in skills** | 40+ portable `SKILL.md` modules |
| **Supported file formats** | 50+ (documents, code, images, audio, archives) |
| **API modules** | 25+ REST, SSE, and WebSocket routers |
| **Frontend routes** | 20+ |

---

*Document updated: June 2026 — Nexus v1.1.0*
