# Nexus — Sub-Task Decomposition Pipeline

## Table of Contents

1. [Overview](#1-overview)
2. [Level 1: Turn-Based Decomposition (Primary)](#2-level-1-turn-based-decomposition)
3. [Level 2: Within-Turn Agent Assignments](#3-level-2-within-turn-agent-assignments)
4. [Level 3: Subtask Delegation (Nested Orchestration)](#4-level-3-subtask-delegation)
5. [Detailed Data Flow](#5-detailed-data-flow)
6. [Decomposition Patterns](#6-decomposition-patterns)
7. [Dependency & Ordering System](#7-dependency--ordering-system)
8. [Dynamic Replanning (Adaptive)](#8-dynamic-replanning)
9. [Current Limitations & Mitigations](#9-current-limitations--mitigations)
10. [Real-World Example](#10-real-world-example)

---

## 1. Overview

Nexus decomposes complex work across **3 hierarchical levels**:

```text
┌─────────────────────────────────────────────────────────────────────┐
│ USER REQUEST                                                        │
│ "Audit application X, identify vulnerabilities, and verify fixes"   │
└────────────────────────────────────┬────────────────────────────────┘
                                     │
                    ┌────────────────▼────────────────┐
                    │ LEVEL 1: Turn Decomposition      │
                    │ (Orchestrator planning)          │
                    │                                  │
                    │ Turn 1: Reconnaissance           │
                    │ Turn 2: Deep Analysis            │
                    │ Turn 3: Verification             │
                    │ Turn 4: Report                   │
                    └────────────────┬────────────────┘
                                     │
                    ┌────────────────▼────────────────┐
                    │ LEVEL 2: Agent Assignments       │
                    │ (Within each turn)               │
                    │                                  │
                    │ Turn 1:                          │
                    │   ├── recon_specialist: OSINT    │
                    │   ├── network_analyst: traffic   │
                    │   └── (parallel execution)       │
                    └────────────────┬────────────────┘
                                     │
                    ┌────────────────▼────────────────┐
                    │ LEVEL 3: Subtask Delegation      │
                    │ (Agent spawns sub-orchestrator)  │
                    │                                  │
                    │ Agent calls delegate_task():     │
                    │   └── Sub-orchestrator runs      │
                    │       isolated turn loop         │
                    │       (max depth: 3)             │
                    └─────────────────────────────────┘
```

---

## 2. Level 1: Turn-Based Decomposition

### Who decides?
**Nexus Orchestrator** (LLM, temperature `0.3`)

### When?
1. **Initially**: `plan_task()` — generates the initial `execution_plan`.
2. **After each turn**: `plan_next_turn()` — adapts the plan using evaluation feedback.

### Inputs to the Orchestrator

| Input | Content | Size |
|-------|---------|------|
| User message | Original user request | Full |
| Agent Catalog | 79 declarative agent templates with roles & expertise | ~2 KB |
| Memory Context | KG + RAG + XSkill + user profile | ~8 KB |
| Complexity hint | `simple` / `medium` / `complex` / `expert` | LLM-classified |

### Output (`execution_plan`)

```json
{
  "intent_analysis": "User wants a comprehensive security audit of a mobile application",
  "task_type": "security",
  "complexity": "expert",
  "selected_agents": [
    {"role": "recon_specialist", "name": "Recon Scout", "primary_responsibility": "OSINT & metadata"},
    {"role": "malware_analyst", "name": "RE Engineer", "primary_responsibility": "Binary/APK analysis"},
    {"role": "pentester", "name": "App Pentester", "primary_responsibility": "Authorized verification"},
    {"role": "exploit_developer", "name": "PoC Engineer", "primary_responsibility": "Reproducible PoC & remediation"}
  ],
  "execution_plan": [
    {
      "turn": 1,
      "objective": "Reconnaissance & Artifact Acquisition",
      "milestone": "Package metadata, endpoints, and tech stack mapped",
      "execution_mode": "parallel",
      "assignments": [
        {
          "agent_role": "recon_specialist",
          "task": "Collect metadata, domains, tech stack, and build artifacts",
          "success_criteria": "Complete inventory of domains, permissions, and target artifacts",
          "dependencies": [],
          "tools_hint": ["web_search", "docker_exec", "fetch_url"]
        },
        {
          "agent_role": "network_analyst",
          "task": "Inspect traffic and map API endpoints",
          "success_criteria": "Full API map and authentication flow documented",
          "dependencies": [],
          "tools_hint": ["device_exec", "fetch_url"]
        }
      ]
    },
    {
      "turn": 2,
      "objective": "Deep Reverse Engineering",
      "milestone": "Source decompiled, configurations inspected, attack surface mapped",
      "execution_mode": "parallel",
      "assignments": [
        {
          "agent_role": "malware_analyst",
          "task": "Decompile package, inspect source code, and audit hardcoded secrets",
          "success_criteria": "Authentication logic, exposed keys, and risky classes documented",
          "dependencies": ["recon_specialist"],
          "tools_hint": ["docker_exec", "read_file"]
        }
      ]
    }
  ]
}
```

### Turn Structuring Rules

```text
Orchestrator planning principles:
1. First turn ALWAYS gathers information (recon, research, workspace inspection)
2. Middle turns analyze, build, verify, and iterate
3. Final turn verifies deliverables and consolidates reporting

Each turn specifies:
- objective: concise one-sentence goal
- milestone: measurable definition of turn completion
- execution_mode: parallel (default) or sequential (dependency-ordered)
- assignments: actionable per-agent tasks
```

### Team Size & Turn Guidelines

| Complexity | Agents | Turns | Pattern |
|------------|--------|-------|---------|
| `simple` | 1 | 1 | Direct question → 1 specialist → done |
| `medium` | 2–3 | 2–4 | Research → Analyze → Synthesize |
| `complex` | 3–7 | 3–10 | Multi-domain iterative refinement |
| `expert` | 3–7+ | 3–10+ | Divergent Thinking + Structured Debate |

---

## 3. Level 2: Within-Turn Agent Assignments

### Data Structure

```python
@dataclass
class AgentAssignment:
    agent_role: str           # "pentester", "researcher", etc.
    agent_name: str           # "App Pentester"
    task_description: str     # Actionable task text
    success_criteria: str     # Measurable outcome
    dependencies: list[str]   # ["recon_specialist"] = must wait for upstream agent
    tools_hint: list[str]     # Suggested tools
```

### Execution Modes

#### Parallel Mode (Default)
```text
Turn 1 (parallel):
  ┌── Agent A starts ──────────────────────────────────┐
  ├── Agent B starts ──────────────────────────────────┤  (concurrent)
  └── Agent C starts ──────────────────────────────────┘

  Semaphore: max 3 concurrent LLM calls (configurable)
  Context: Agents see peers' thinking (from Discussion phase),
           but not peers' tool outputs (not yet completed).
```

#### Sequential Mode (Dependency-Ordered)
```text
Turn 2 (sequential):
  Agent A (no deps) ─────→ Result A posted to ContextSharing
       │
       └──→ Agent B (depends_on: A) ─────→ Result B
                │
                └──→ Agent C (depends_on: A, B) ─────→ Result C

  Context: Agent B receives Agent A's output (5 KB capped).
           Agent C receives outputs of both A and B.
```

### Topological Sort (Dependency Resolution)

```python
def _order_by_dependencies(assignments):
    """
    Input:  [A(deps=[]), B(deps=["A"]), C(deps=["A", "B"])]
    Output: [A, B, C]  — ordered by dependency satisfaction

    Algorithm:
    1. Select assignments whose dependencies are all resolved → append to "ready"
    2. Mark resolved and remove from remaining
    3. Repeat until empty or cycle detected (fallback: preserve original order)
    """
```

---

## 4. Level 3: Subtask Delegation

### When does an agent delegate?
An agent invokes `delegate_task()` autonomously when:
- A sub-problem is too complex for a single turn worker
- A different toolset or domain role is required (e.g., a researcher delegating code implementation)
- Isolated execution is needed without polluting the parent task context

### Mechanism

```text
Parent Agent (during turn execution)
    │
    ▼ calls delegate_task(description="Decompile package and audit configs")
    │
    ├── 1. Read parent context (TASK_BRIEF, TODO, ACTIVITY[-4KB])
    ├── 2. Create isolated subtask_id
    ├── 3. Spawn SubagentDelegator (nested orchestrator instance)
    │       └── Runs isolated turn loop (budget: max_iterations)
    │       └── Tools: filtered subset from parent
    │       └── Timeout: configurable
    ├── 4. Subtask completes → return structured result
    ├── 5. Merge subtask ACTIVITY into parent ACTIVITY.md
    └── 6. Clean up temporary subtask workspace
```

### Constraints
- **Max depth: 3** (`task → subtask → sub-subtask`)
- **Context injection**: Subtask inherits parent's `TASK_BRIEF`, `TODO`, and `ACTIVITY` tail
- **Result merge**: Up to 8 KB merged back into parent activity log
- **Workspace isolation**: Dedicated workspace cleaned up upon merge

### Tool Schema

```python
delegate_task(
    description: str,         # Sub-task description
    context: str = "",        # Optional extra context
    max_iterations: int = 5,  # Turn budget for sub-orchestrator
    tools: list[str] = [],    # Optional tool allowlist (empty = inherit)
    timeout: int = 300,       # Timeout in seconds
)
```

---

## 5. Detailed Data Flow

### End-to-End Request Flow

```text
USER: "Audit application X, identify vulnerabilities, and verify fixes"
    │
    ▼ ══════════════════════════════════════════════
    │ Phase 0: Smart Context Aggregation
    │ (Memory + KG + RAG + XSkill → 8 KB context)
    ▼ ══════════════════════════════════════════════
    │ Phase 1: Orchestrator Planning
    │
    │ LLM Input:
    │   system: planning prompt (agent catalog, rules, patterns)
    │   user:   message + memory_context
    │
    │ LLM Output (JSON):
    │   intent: "security audit + static analysis + verification"
    │   type: "security"
    │   complexity: "expert"
    │   agents: [recon, malware_analyst, pentester, exploit_dev]
    │   plan: [turn1: recon, turn2: RE, turn3: verify, turn4: report]
    │
    ▼ ══════════════════════════════════════════════
    │ Phase 1.5: Divergent Thinking (expert tasks only)
    │
    │ 3 parallel thinkers (temp 1.0):
    │   - Minimalist: "Decompile and scan secrets in 2 focused turns"
    │   - Unconventional: "Instrument runtime endpoints first, skip static boilerplate"
    │   - Reverse: "Start from high-impact sinks and trace backward to entry points"
    │
    │ Selector (temp 0.3): picks hybrid strategy
    │ → Injects strategy into Turn 1 assignments
    │
    ▼ ══════════════════════════════════════════════
    │ Phase 2: Create Workers (1 per agent role)
    │ Phase 3: Turn Loop begins...
    │
    │ ┌──────────────────────────────────────────┐
    │ │ TURN 1                                   │
    │ │                                          │
    │ │ Thinking Phase (parallel):               │
    │ │   recon_specialist: "Collect metadata    │
    │ │     and enumerate endpoints"             │
    │ │   network_analyst: "Capture auth flow    │
    │ │     and map API routes"                  │
    │ │                                          │
    │ │ Discussion Phase (parallel):             │
    │ │   recon → network: "Will share artifacts"│
    │ │   network → recon: "Need package ID"     │
    │ │                                          │
    │ │ Execution Phase (parallel, sem=3):       │
    │ │   recon: docker_exec("jadx ...")         │
    │ │   network: fetch_url(...)                │
    │ │                                          │
    │ │ → Turn Result: [AgentResult, ...]        │
    │ └──────────────────────────────────────────┘
    │
    ▼ ══════════════════════════════════════════════
    │ Evolution Agent (temp 1.0):
    │   "Blind spot: native .so libraries not yet inspected"
    │   severity: 0.6
    │
    ▼ ══════════════════════════════════════════════
    │ Orchestrator Evaluation:
    │
    │ Input:
    │   - Accumulated briefing (user request + accomplishments + gaps)
    │   - Turn 1 results (8 KB/agent cap)
    │   - Evolution insights
    │
    │ Output (JSON):
    │   progress: 30%
    │   decision: "continue"
    │   missing: ["native library analysis", "reproducible verification script"]
    │   next_focus: "Deep analysis of decompiled sources and native libs"
    │   next_assignments: [
    │     {role: "malware_analyst", task: "Analyze jadx output..."},
    │     {role: "exploit_developer", task: "Write verification harness..."}
    │   ]
    │
    ▼ ══════════════════════════════════════════════
    │ plan_next_turn():
    │
    │ 1. Check stagnation (metacognitive override if stuck)
    │ 2. Build AgentAssignment list from evaluation.next_assignments
    │ 3. Inject prior-work context ("Previously accomplished: X")
    │ 4. Inject failure warnings if an agent failed 2+ consecutive turns
    │ 5. Return TurnPlan(turn_number=2, ...)
    │
    ▼ ══════════════════════════════════════════════
    │ TURN 2, 3, ... (repeat until is_complete=True)
    │
    ▼ ══════════════════════════════════════════════
    │ Final Report → Summarize → Answer to User
    └══════════════════════════════════════════════
```

---

## 6. Decomposition Patterns

### Pattern 1: Standard (Default)
```text
Turn 1: Research/Gather (parallel agents)
Turn 2: Analyze/Process (parallel or sequential)
Turn 3: Synthesize/Verify (sequential, single agent)
Turn 4: Report/Deliver (single agent)
```
**When to use:** Most research, coding, and analytical tasks.

### Pattern 2: Generation–Debate–Evolution
```text
Turn 1: hypothesis_generator → propose candidates
Turn 2: scientific_critic + idea_ranker → evaluate & score
Turn 3: idea_evolver + proximity_mapper → refine & diversify
Turn 4: meta_reviewer → final synthesis
```
**When to use:** Ideation, brainstorming, and hypothesis exploration.

### Pattern 3: Deep Research
```text
Turn 1: researcher_A (topic 1) || researcher_B (topic 2) || researcher_C (topic 3)
Turn 2: analyst → cross-cutting synthesis across all researchers
Turn 3: writer → comprehensive report
```
**When to use:** Multi-source research and due diligence.

### Pattern 4: Security Audit (Domain-Specific)
```text
Turn 1: recon_specialist + network_analyst (parallel)
Turn 2: malware_analyst + vulnerability_researcher (parallel/sequential)
Turn 3: pentester + exploit_developer (sequential)
Turn 4: pentester → consolidated report
```
**When to use:** Authorized security assessments (auto-detected).

### Pattern 5: Build–Test–Fix (Engineering)
```text
Turn 1: developer → implement feature/fix
Turn 2: qa_engineer → test, security_reviewer → audit
Turn 3: developer → resolve Turn 2 findings
Turn 4: developer → final verification & delivery
```
**When to use:** Feature implementation and bug fixes.

---

## 7. Dependency & Ordering System

### Declaring Dependencies

```json
{
  "assignments": [
    {"agent_role": "recon_specialist", "dependencies": []},
    {"agent_role": "malware_analyst", "dependencies": ["recon_specialist"]},
    {"agent_role": "exploit_developer", "dependencies": ["recon_specialist", "malware_analyst"]}
  ]
}
```

### Sequential Execution

```python
# execution_mode = "sequential":
ordered = _order_by_dependencies(assignments)
# [recon (no deps), malware (dep: recon), exploit (dep: recon + malware)]

for assignment in ordered:
    result = await worker.execute(assignment, shared_context)
    context_sharing.add_result(result)  # visible to downstream agents
```

### Context Visibility

| Agent | Sees | Does Not See |
|-------|------|--------------|
| `recon` (runs first) | None | — |
| `malware` (after `recon`) | `recon` output (5 KB cap) | — |
| `exploit` (after both) | `recon` + `malware` outputs | — |

### Hybrid Parallel + Dependencies

```json
{
  "execution_mode": "parallel",
  "assignments": [
    {"role": "A", "dependencies": []},
    {"role": "B", "dependencies": []},
    {"role": "C", "dependencies": ["A"]}
  ]
}
```
Note: Currently, when `execution_mode == "parallel"`, all assignments launch concurrently regardless of `dependencies`; strict dependency ordering is enforced when `execution_mode == "sequential"`.

---

## 8. Dynamic Replanning

### Trigger: After Every Turn Evaluation

```python
# NexusOrchestrator.plan_next_turn(state, evaluation):
# Source 1: LLM evaluation next_assignments
# Source 2: Metacognitive override (when stagnant)
# Source 3: Evolution insights (injected into next_turn_focus)
# Source 4: Failure tracker (injects retry warnings)

if evaluation.is_complete:
    return None  # done

if stagnation_detected:
    # MetacognitiveAgent.analyze_blockage()
    # Override assignments with breakthrough action

assignments = evaluation.next_assignments
if not assignments:
    # Reassign all active agents to target missing_items

for assignment in assignments:
    # Inject prior-work context and failure warnings if applicable

return TurnPlan(...)
```

### When Plans Change Completely

1. **Stagnation** (`progress_delta < 5%` for 3+ consecutive turns): `MetacognitiveAgent` diagnoses the root cause, overrides assignments, and emits `metacognitive_insight` to the frontend.
2. **Repeated Agent Failure** (2+ consecutive failures): Injects a strategy-pivot warning or reassigns to a different specialist role.
3. **Evolution Severity `>= 0.8`**: Blocks premature completion and forces another turn incorporating Evolution recommendations.
4. **User Cancellation**: Breaks cleanly out of the turn loop and collects partial deliverables.

---

## 9. Current Limitations & Mitigations

### Limitation 1: Reactive Planning Without Look-Ahead
- **Current**: Next-turn planning relies primarily on the immediately preceding evaluation.
- **Impact**: A strategy chosen in Turn 2 may hit an avoidable dead end by Turn 4.
- **Mitigation**: Include a 2–3 turn strategic forecast inside evaluation prompts so dead ends trigger early pivots.

### Limitation 2: Single-Turn Dependency Scope
- **Current**: `dependencies` only reference peer roles within the same turn.
- **Impact**: Cross-turn handoffs rely on `previous_turns` summaries (6 KB cap).
- **Mitigation**: `get_accumulated_briefing()` and the `ALREADY COMPLETED` ledger ensure downstream turns know all prior milestones.

### Limitation 3: No Turn Rollback / Backtracking
- **Current**: Completed turns cannot be undone in place; corrections happen in Turn `N+1`.
- **Impact**: Misguided turns consume budget until corrected.
- **Mitigation**: `MetacognitiveAgent` detects unproductive loops and resets the execution strategy from the next turn.

### Limitation 4: Sequential Turns Across Boundaries
- **Current**: Agents parallelize within a turn, but Turn `N+1` waits for Turn `N` to evaluate.
- **Future Direction**: Pipeline overlapping (e.g., drafting sections while verification finishes).

### Limitation 5: Opt-In Subtask Delegation
- **Current**: Workers decide when to call `delegate_task()`; the Orchestrator does not auto-delegate.
- **Mitigation**: Prompt hints encourage delegation for isolated multi-step or cross-domain sub-problems.

### Limitation 6: Heuristic Progress Estimation
- **Current**: `progress_pct` is LLM-estimated rather than purely deterministic.
- **Mitigation**: Guardrails enforce a minimum floor (`< 80%` never completes), positive-delta continuation (`> 5%`), and Evolution severity vetoes (`>= 0.8`).

---

## 10. Real-World Example

### Case Study: Multi-Turn Mobile Audit (17 Turns → 3–5 Turns)

**Original Plan:**
```text
Turn 1: Recon (recon + network) — parallel
Turn 2: RE (malware_analyst + vuln_researcher) — parallel
Turn 3: Verification (pentester + vuln_researcher) — parallel
Turn 4: PoC & Remediation (exploit_developer) — sequential
Turn 5: Report (pentester) — single
```

**Observed Failure Mode (Pre-Upgrade):**
17 turns were consumed because agents lacked tool availability awareness (`jadx`/`frida`), failed to inspect existing workspace directories (`apk_analysis/`), and oscillated between blocked commands and documentation fallbacks.

**Expected Flow (With Self-Awareness + Metacognition):**
```text
Turn 1: Infrastructure Map confirms Docker & jadx availability.
        Agent inspects workspace, detects existing artifacts, and runs decompilation.
        → Concrete evidence produced in Turn 1.

Turn 2: Agent reads decompiled outputs from Turn 1 and maps attack surface & findings.

Turn 3: If hardware device is unavailable, MetacognitiveAgent pivots cleanly to
        generating user-runnable verification scripts instead of retrying blocked commands.

Total: 3–5 focused turns instead of 17.
```

---

## Appendix A: Core Data Models

```python
@dataclass
class TurnPlan:
    turn_number: int
    objective: str                    # What this turn achieves
    assignments: list[AgentAssignment]
    execution_mode: str = "parallel"  # "parallel" | "sequential"
    milestone: str = ""               # Measurable turn success criterion

@dataclass
class AgentAssignment:
    agent_role: str                   # e.g., "pentester"
    agent_name: str                   # e.g., "App Pentester"
    task_description: str             # Actionable assignment
    success_criteria: str = ""        # Measurable outcome
    dependencies: list[str] = []      # e.g., ["recon_specialist"]
    tools_hint: list[str] = []        # e.g., ["docker_exec", "read_file"]

@dataclass
class TurnResult:
    turn_number: int
    agent_results: list[AgentResult]
    orchestrator_evaluation: Optional[EvaluationResult]
    evolution_insight: Optional[EvolutionInsight]

@dataclass
class EvaluationResult:
    turn_number: int
    agent_evaluations: list[dict]     # per-agent: completed, quality, notes
    contradictions: list[str]
    missing_items: list[str]          # remaining gaps
    progress_pct: int                 # 0–100
    is_complete: bool
    next_turn_focus: str              # strategic direction
    next_assignments: list[dict]      # next turn work
```

---

## Appendix B: Decomposition Prompt Rules

```text
## PLANNING RULES
1. Start with the minimum viable team — add agents only when truly needed
2. Simple: 1 agent, 1 turn
3. Research: 2–3 agents, 2–4 turns
4. Complex: 3–7 agents, 3–10 turns
5. Each assignment MUST have measurable success criteria
6. Mark dependencies explicitly (empty = independent)
7. Prefer "parallel" when tasks are independent
8. Each turn MUST define a clear milestone
9. First turn gathers information; later turns synthesize and verify

## EXECUTION PATTERNS
- Standard: research → analysis → synthesis
- Generation-Debate-Evolution: ideation tasks
- Deep Research: comprehensive multi-source synthesis

## THOROUGHNESS MANDATE
- Be comprehensive — take no shortcuts
- Address both explicit and implicit requirements
- Schedule explicit verification steps after data gathering
```

---

## Appendix C: Comparison With Alternative Paradigms

| Dimension | Nexus (Turn-Based) | Tree-Based (AutoGPT-style) | DAG-Based (Workflow Graphs) |
|-----------|--------------------|----------------------------|-----------------------------|
| Structure | Sequential turns, parallel agents | Hierarchical task tree | Directed Acyclic Graph |
| Planning | Adaptive per turn | Upfront full tree | Upfront static DAG |
| Flexibility | High (replan every turn) | Low (rigid tree) | Medium |
| Context | Shared board per turn + ledger | Isolated per subtask | Passed along edges |
| Delegation | Optional (`delegate_task`) | Built-in parent→child | Built-in node→node |
| Recovery | Metacognition + Evolution | Retry node | Retry edge |
| Trade-off | Reactive, no rollback | Rigid, poor adaptation | High upfront setup cost |

---

*Source: `app/orchestration/` (`pipeline`, `nexus_orchestrator`, `turn_executor`, `models`, `prompts`)*
