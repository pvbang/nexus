import { convertExecutionEventsToTimeline, buildSupplementalTimeline } from '@/components/process/timeline-utils'
import type { ExecutionEvent } from '@/types/execution'

// Backend emits flat events (event_type at top level, payload fields alongside).
// MessageEventExplorer spreads `...fe.data` so assignment fields land at top level.
function ev(overrides: Record<string, unknown> & { event_type: string }): ExecutionEvent {
  return { timestamp: Date.now(), ...overrides } as unknown as ExecutionEvent
}

describe('convertExecutionEventsToTimeline — orchestrator plan events', () => {
  it('renders an Orchestrator Plan card for planning_done (regression: was swallowed by dead else-if)', () => {
    const items = convertExecutionEventsToTimeline([
      ev({
        event_type: 'planning_done',
        complexity: 'medium',
        agents_count: 2,
        turns_planned: 1,
        plan_summary: 'Reply to greeting and introduce capabilities',
        selected_agents: ['Knowledge Assistant'],
        assignments: [
          { agent: 'Knowledge Assistant', role: 'researcher', task: 'Greet and introduce', success_criteria: 'User is greeted' },
        ],
      }),
    ])

    const plan = items.find(
      (i) => i.kind === 'agent_thinking' && (i.data as { agentRole: string }).agentRole === 'orchestrator_plan',
    )
    expect(plan).toBeDefined()
    const content = (plan!.data as { content: string }).content
    // assignment detail must be visible
    expect(content).toContain('Knowledge Assistant')
    expect(content).toContain('Greet and introduce')
  })

  it('renders a card for next_turn_plan with assignments (regression: had no handler → fell through)', () => {
    const items = convertExecutionEventsToTimeline([
      ev({
        event_type: 'next_turn_plan',
        turn: 2,
        objective: 'Deep-dive analysis',
        assignments: [
          { agent_name: 'Analyst', agent_role: 'analyst', task: 'Analyze dataset', success_criteria: 'Data table produced' },
        ],
      }),
    ])

    const card = items.find(
      (i) => i.kind === 'agent_thinking' && (i.data as { agentRole: string }).agentRole === 'orchestrator_plan',
    )
    expect(card).toBeDefined()
    const content = (card!.data as { content: string }).content
    expect(content).toContain('Analyst')
    expect(content).toContain('Analyze dataset')
  })
})

// Helper: find first agent_thinking card whose content contains a substring
function findCardByContent(items: ReturnType<typeof convertExecutionEventsToTimeline>, needle: string) {
  return items.find(
    (i) => i.kind === 'agent_thinking' && (i.data as { content: string }).content.includes(needle),
  )
}

describe('convertExecutionEventsToTimeline — newly surfaced events', () => {
  it('renders evolution_insight (was lost: no content field → fallback dropped it)', () => {
    const items = convertExecutionEventsToTimeline([
      ev({
        event_type: 'evolution_insight',
        turn: 2,
        improvement_suggestions: ['Add edge-case tests'],
        blind_spots: ['Network failures not considered'],
        challenge_questions: ['Has this been verified?'],
        severity_score: 0.7,
      }),
    ])
    const card = findCardByContent(items, 'Evolution')
    expect(card).toBeDefined()
    expect((card!.data as { content: string }).content).toContain('Add edge-case tests')
  })

  it('renders metacognitive_insight including the user question when should_ask_user', () => {
    const items = convertExecutionEventsToTimeline([
      ev({
        event_type: 'metacognitive_insight',
        root_cause: 'Redundant search loop',
        concrete_action: 'Switch to first-principles reasoning',
        should_ask_user: true,
        user_question: 'Would you prefer speed or accuracy?',
      }),
    ])
    const card = findCardByContent(items, 'Redundant search loop')
    expect(card).toBeDefined()
    expect((card!.data as { content: string }).content).toContain('Would you prefer')
  })

  it('renders authorization_required as a blocking card', () => {
    const items = convertExecutionEventsToTimeline([
      ev({ event_type: 'authorization_required', target: '10.0.0.5', reason: 'Out-of-scope target' }),
    ])
    const card = findCardByContent(items, 'Authorization required')
    expect(card).toBeDefined()
    expect((card!.data as { content: string }).content).toContain('Out-of-scope target')
  })

  it('renders agent_failed as an error card with the failure reason', () => {
    const items = convertExecutionEventsToTimeline([
      ev({
        event_type: 'agent_failed',
        agent_name: 'Coder',
        agent_role: 'developer',
        failure_reason: 'Compile error in module X',
      }),
    ])
    const card = findCardByContent(items, 'Compile error in module X')
    expect(card).toBeDefined()
    expect((card!.data as { content: string }).content).toContain('Coder')
  })

  it('renders divergent_thinking_done and workspace_rollback and infrastructure_backoff', () => {
    const items = convertExecutionEventsToTimeline([
      ev({ event_type: 'divergent_thinking_done', strategy: 'Risk-first approach', key_insights: ['insight A'] }),
      ev({ event_type: 'workspace_rollback', turn: 3, restored_files: ['a.py', 'b.py'] }),
      ev({ event_type: 'infrastructure_backoff', consecutive_failures: 3, wait_seconds: 30, message: 'Waiting 30s' }),
    ])
    expect(findCardByContent(items, 'Risk-first approach')).toBeDefined()
    expect(findCardByContent(items, 'a.py')).toBeDefined()
    expect(findCardByContent(items, 'Waiting 30s')).toBeDefined()
  })
})

describe('buildSupplementalTimeline — live ProcessStream supplement', () => {
  it('includes orchestrator decision/insight events', () => {
    const items = buildSupplementalTimeline([
      ev({ event_type: 'evolution_insight', turn: 1, improvement_suggestions: ['x'] }),
      ev({ event_type: 'next_turn_plan', turn: 2, objective: 'go', assignments: [{ agent_name: 'A', task: 't' }] }),
      ev({ event_type: 'report_building', section: 'Final Report complete' }),
    ] as unknown as ExecutionEvent[])
    expect(items.length).toBeGreaterThanOrEqual(3)
  })

  it('does NOT include plan/tool/thinking events (buildTimeline already renders those — avoid dupes)', () => {
    const items = buildSupplementalTimeline([
      ev({ event_type: 'planning_done', plan_summary: 'sum', agents_count: 1 }),
      ev({ event_type: 'tool_start', tool: 'search', agent_name: 'A' }),
      ev({ event_type: 'agent_thinking', agent_name: 'A', content: 'hmm' }),
      ev({ event_type: 'synthesis_done' }),
    ] as unknown as ExecutionEvent[])
    expect(items.length).toBe(0)
  })

  it('returns empty for non-array input (defensive)', () => {
    expect(buildSupplementalTimeline(null as unknown as ExecutionEvent[])).toEqual([])
    expect(buildSupplementalTimeline(undefined as unknown as ExecutionEvent[])).toEqual([])
  })
})
