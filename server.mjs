import http from 'node:http'
import path from 'node:path'
import fs from 'node:fs'
import crypto from 'node:crypto'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import express from 'express'
import { WebSocketServer } from 'ws'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)

const PORT = Number(process.env.PORT || 3000)
const HOST = '0.0.0.0'
const FRONTEND_DIST = path.join(__dirname, 'frontend', 'dist')
const START_TIME = Date.now()
let frontendBuildState = fs.existsSync(path.join(FRONTEND_DIST, 'index.html')) ? 'ready' : 'pending'
let frontendBuildError = ''

function ensureFrontendBuiltAsync() {
  if (frontendBuildState === 'building' || fs.existsSync(path.join(FRONTEND_DIST, 'index.html'))) {
    frontendBuildState = 'ready'
    return
  }
  frontendBuildState = 'building'
  console.log('Frontend dist not found — building frontend in background...')
  const child = spawn('npm', ['run', 'build:frontend'], {
    cwd: __dirname,
    stdio: 'inherit',
    shell: process.platform === 'win32',
  })
  child.on('exit', (code) => {
    if (code === 0 && fs.existsSync(path.join(FRONTEND_DIST, 'index.html'))) {
      frontendBuildState = 'ready'
      frontendBuildError = ''
      console.log('Frontend build completed.')
    } else {
      frontendBuildState = 'error'
      frontendBuildError = `Frontend build exited with code ${code}`
      console.error(frontendBuildError)
    }
  })
  child.on('error', (err) => {
    frontendBuildState = 'error'
    frontendBuildError = String(err)
    console.error('Frontend build failed:', err)
  })
}

const app = express()
app.use(express.json({ limit: '10mb' }))
app.use(express.urlencoded({ extended: true }))

// ---------------------------------------------------------------------------
// In-memory state (stubbed Node.js runtime backend for Nexus dashboard)
// ---------------------------------------------------------------------------
const nowIso = () => new Date().toISOString()

function createMockJwt(userId = 'dev_user') {
  const header = Buffer.from(JSON.stringify({ alg: 'HS256', typ: 'JWT' })).toString('base64url')
  const exp = Math.floor(Date.now() / 1000) + 60 * 60 * 24 * 7
  const payload = Buffer.from(
    JSON.stringify({ sub: userId, user_id: userId, role: 'admin', exp }),
  ).toString('base64url')
  const signature = crypto.randomBytes(16).toString('base64url')
  return `${header}.${payload}.${signature}`
}

const sessions = new Map()
const sessionMessages = new Map()
const tasks = new Map()
const taskEvents = new Map()
const cronJobs = new Map()

const defaultAgents = [
  {
    id: 'agent-orchestrator-01',
    name: 'Nexus Orchestrator',
    role: 'orchestrator',
    description: 'Primary planner and task coordinator across specialist agents.',
    status: 'idle',
    llm_model: 'gemini-2.5-flash',
    tools: ['search', 'filesystem', 'code_navigation', 'delegate'],
    expertise: ['Task Decomposition', 'Synthesis', 'Verification'],
    created_at: nowIso(),
  },
  {
    id: 'agent-researcher-02',
    name: 'Atlas Researcher',
    role: 'researcher',
    description: 'Deep web and repository researcher with source verification.',
    status: 'idle',
    llm_model: 'gemini-2.5-pro',
    tools: ['web_search', 'url_fetch', 'rag'],
    expertise: ['Literature Review', 'Fact Checking', 'Data Gathering'],
    created_at: nowIso(),
  },
  {
    id: 'agent-engineer-03',
    name: 'Forge Engineer',
    role: 'developer',
    description: 'Full-stack code generation, debugging, and test verification specialist.',
    status: 'idle',
    llm_model: 'gemini-2.5-pro',
    tools: ['file_edit', 'terminal', 'git', 'test_runner'],
    expertise: ['TypeScript', 'Python', 'System Architecture'],
    created_at: nowIso(),
  },
]
const agents = new Map(defaultAgents.map((a) => [a.id, a]))

const defaultProfiles = [
  {
    name: 'default',
    description: 'Balanced general-purpose Nexus assistant profile',
    persona: 'Helpful, concise, and methodical core agent.',
    temperature: 0.7,
    tools: ['search', 'filesystem', 'terminal'],
  },
  {
    name: 'research',
    description: 'Deep analysis and multi-source synthesis profile',
    persona: 'Thorough researcher prioritizing verified citations.',
    temperature: 0.3,
    tools: ['search', 'rag', 'url_fetch'],
  },
  {
    name: 'coding',
    description: 'Software engineering and code review profile',
    persona: 'Senior engineer focused on clean, tested implementations.',
    temperature: 0.2,
    tools: ['file_edit', 'terminal', 'git'],
  },
]

const defaultModels = [
  { name: 'gemini-2.5-flash', provider: 'google', description: 'Fast general-purpose reasoning model' },
  { name: 'gemini-2.5-pro', provider: 'google', description: 'High-capability complex reasoning model' },
  { name: 'local-stub', provider: 'local', description: 'In-memory preview runtime responder' },
]

const defaultSkills = [
  {
    id: 'skill-01',
    title: 'Structured Codebase Triage',
    task_type: 'engineering',
    content: 'Inspect project manifests, trace entry points, and verify build health before modifying modules.',
    tools_used: ['filesystem', 'code_navigation', 'terminal'],
    effectiveness: 0.94,
    success_count: 18,
    fail_count: 1,
    created_at: nowIso(),
  },
  {
    id: 'skill-02',
    title: 'Evidence-Backed Research Synthesis',
    task_type: 'research',
    content: 'Cross-reference primary sources and distill findings into structured executive summaries.',
    tools_used: ['web_search', 'rag'],
    effectiveness: 0.88,
    success_count: 14,
    fail_count: 2,
    created_at: nowIso(),
  },
]
const xskills = new Map(defaultSkills.map((s) => [s.id, s]))

const defaultExperiences = [
  {
    id: 'exp-01',
    content: 'Verify build scripts and dependency boundaries before starting dev servers.',
    type: 'pattern',
    context: 'Project startup diagnostics',
    lesson: 'Always bind preview servers to 0.0.0.0:3000 in container runtimes.',
    importance: 0.9,
    times_applied: 9,
    times_helpful: 9,
    created_at: nowIso(),
  },
]

const installedPlugins = [
  {
    name: 'core-observability',
    version: '1.0.0',
    description: 'Real-time metrics, health diagnostics, and WebSocket event streaming.',
    enabled: true,
    hooks: ['on_task_start', 'on_task_complete'],
  },
  {
    name: 'knowledge-graph',
    version: '1.0.0',
    description: 'Entity and relationship extraction across sessions and tasks.',
    enabled: true,
    hooks: ['on_message_saved'],
  },
]

function scanRepoSkills() {
  const skillsDir = path.join(__dirname, 'skills')
  const found = []
  try {
    if (fs.existsSync(skillsDir)) {
      const entries = fs.readdirSync(skillsDir, { withFileTypes: true })
      for (const entry of entries) {
        if (!entry.isDirectory()) continue
        const skillFile = path.join(skillsDir, entry.name, 'SKILL.md')
        if (fs.existsSync(skillFile)) {
          found.push({
            name: entry.name,
            description: `Skill module loaded from skills/${entry.name}/SKILL.md`,
            command: `/${entry.name}`,
            path: `skills/${entry.name}/SKILL.md`,
            has_supporting_files: fs.readdirSync(path.join(skillsDir, entry.name)).length > 1,
          })
        }
      }
    }
  } catch {
    // ignore fs read errors
  }
  return found
}

// Seed one welcome session so the sidebar is immediately populated
const seedSessionId = 'session-welcome-01'
sessions.set(seedSessionId, {
  session_id: seedSessionId,
  title: 'Welcome to Nexus',
  created_at: nowIso(),
  message_count: 1,
})
sessionMessages.set(seedSessionId, [
  {
    id: 'msg-welcome-01',
    session_id: seedSessionId,
    role: 'assistant',
    content:
      'Welcome to **Nexus**. The dashboard is running in Node.js preview mode with an in-memory API backend on port 3000. Send a message below to test chat orchestration, or explore the Dashboard, Agents, Tasks, Knowledge Graph, and Analytics views.',
    created_at: nowIso(),
    metadata: { status: 'completed' },
  },
])

// ---------------------------------------------------------------------------
// WebSocket broadcast helpers
// ---------------------------------------------------------------------------
const monitorClients = new Set()
const chatClients = new Map() // sessionId -> Set<WebSocket>

function broadcastMonitor(type, data) {
  const payload = JSON.stringify({ type, data, timestamp: Date.now() })
  for (const ws of monitorClients) {
    if (ws.readyState === 1) ws.send(payload)
  }
}

function broadcastChat(sessionId, payloadObj) {
  const clients = chatClients.get(sessionId)
  if (!clients) return
  const payload = JSON.stringify(payloadObj)
  for (const ws of clients) {
    if (ws.readyState === 1) ws.send(payload)
  }
}

// ---------------------------------------------------------------------------
// Health & Auth Routes
// ---------------------------------------------------------------------------
app.get('/health', (_req, res) => {
  res.json({ status: 'ok', service: 'nexus-node-runtime', uptime_seconds: Math.floor((Date.now() - START_TIME) / 1000) })
})

app.get('/api/v1/auth/status', (_req, res) => {
  res.json({ auth_enabled: false, mode: 'dev' })
})

app.post('/api/v1/auth/login', (req, res) => {
  const username = (req.body?.username || 'dev_user').toString().trim() || 'dev_user'
  res.json({
    access_token: createMockJwt(username),
    refresh_token: createMockJwt(`${username}_refresh`),
    token_type: 'bearer',
    user_id: username,
  })
})

app.post('/api/v1/auth/refresh', (req, res) => {
  const userId = 'dev_user'
  res.json({
    access_token: createMockJwt(userId),
    refresh_token: createMockJwt(`${userId}_refresh`),
    token_type: 'bearer',
    user_id: userId,
  })
})

// ---------------------------------------------------------------------------
// System, Doctor, Analytics & Knowledge Graph Routes
// ---------------------------------------------------------------------------
app.get('/api/v1/system/info', (_req, res) => {
  res.json({
    name: 'Nexus',
    version: '1.1.0',
    env: 'preview',
    environment: 'ai-studio-node',
    core_llm: process.env.CORE_LLM_MODEL || 'gemini-2.5-flash',
    agent_llm: process.env.AGENT_LLM_MODEL || 'gemini-2.5-pro',
    local_llm_enabled: false,
    ironclaw_enabled: false,
    docker_sandbox: false,
    uptime: `${Math.floor((Date.now() - START_TIME) / 1000)}s`,
    node_version: process.version,
  })
})

app.get('/api/v1/system/stats', (_req, res) => {
  let totalMessages = 0
  for (const msgs of sessionMessages.values()) totalMessages += msgs.length
  const activeTasks = Array.from(tasks.values()).filter((t) => t.status === 'executing' || t.status === 'running').length
  res.json({
    agents: { total: agents.size },
    tasks: { total: tasks.size },
    swarms: { total: 1 },
    messages: { total: totalMessages },
    knowledge_graph: {
      node_count: 5,
      edge_count: 4,
      entity_types: ['Agent', 'Skill', 'Tool', 'Concept'],
    },
    cpu: 12,
    memory: 34,
    active_tasks: activeTasks,
    active_agents: agents.size,
    active_swarms: 0,
    queue_size: 0,
    cache_hit_rate: 0.92,
    uptime_seconds: Math.floor((Date.now() - START_TIME) / 1000),
  })
})

app.get('/api/v1/doctor', (_req, res) => {
  res.json({
    summary: { healthy: 3, warning: 1, error: 0 },
    results: [
      { name: 'Web Server (Node.js)', status: 'healthy', message: `Serving on port ${PORT}` },
      { name: 'WebSocket Monitor', status: 'healthy', message: `${monitorClients.size} active monitor connection(s)` },
      { name: 'Frontend Assets', status: 'healthy', message: 'Built Vite bundle available' },
      { name: 'Database Layer', status: 'warning', message: 'Running in ephemeral in-memory preview mode' },
    ],
  })
})

app.get('/api/v1/system/graph', (req, res) => {
  const filterType = req.query.entity_type ? String(req.query.entity_type) : ''
  const allNodes = [
    { id: 'n-nexus', name: 'Nexus Core', entity_type: 'Concept', description: 'Central multi-agent orchestration engine', properties: {} },
    { id: 'n-orch', name: 'Nexus Orchestrator', entity_type: 'Agent', description: 'Coordinates planning and synthesis', properties: {} },
    { id: 'n-res', name: 'Atlas Researcher', entity_type: 'Agent', description: 'Research specialist agent', properties: {} },
    { id: 'n-eng', name: 'Forge Engineer', entity_type: 'Agent', description: 'Engineering specialist agent', properties: {} },
    { id: 'n-mcp', name: 'MCP Tool Registry', entity_type: 'Tool', description: 'Unified tool execution interface', properties: {} },
  ]
  const nodes = filterType ? allNodes.filter((n) => n.entity_type === filterType) : allNodes
  const nodeIds = new Set(nodes.map((n) => n.id))
  const allEdges = [
    { id: 'e-1', source: 'n-nexus', target: 'n-orch', relation_type: 'COORDINATES', weight: 1 },
    { id: 'e-2', source: 'n-orch', target: 'n-res', relation_type: 'DELEGATES_TO', weight: 0.9 },
    { id: 'e-3', source: 'n-orch', target: 'n-eng', relation_type: 'DELEGATES_TO', weight: 0.9 },
    { id: 'e-4', source: 'n-eng', target: 'n-mcp', relation_type: 'USES', weight: 0.8 },
  ]
  const edges = allEdges.filter((e) => nodeIds.has(e.source) && nodeIds.has(e.target))
  const typeCounts = {}
  for (const n of allNodes) typeCounts[n.entity_type] = (typeCounts[n.entity_type] || 0) + 1
  res.json({
    nodes,
    edges,
    stats: {
      node_count: nodes.length,
      edge_count: edges.length,
      entity_types: Object.keys(typeCounts),
      type_counts: typeCounts,
    },
  })
})

app.get('/api/v1/system/graph/node/:nodeId', (req, res) => {
  res.json({ node_id: req.params.nodeId, relations: [] })
})

app.get('/api/v1/analytics/', (req, res) => {
  const period = String(req.query.period || '7d')
  const today = new Date().toISOString().slice(0, 10)
  let totalMessages = 0
  for (const msgs of sessionMessages.values()) totalMessages += msgs.length
  res.json({
    period,
    summary: {
      total_tokens: totalMessages * 420,
      total_cost: Number((totalMessages * 0.0008).toFixed(4)),
      total_sessions: sessions.size,
      total_messages: totalMessages,
      avg_tokens_per_message: 420,
    },
    daily_usage: [{ date: today, tokens: totalMessages * 420, cost: Number((totalMessages * 0.0008).toFixed(4)), messages: totalMessages }],
    model_breakdown: [
      { model: 'gemini-2.5-flash', tokens: Math.round(totalMessages * 280), cost: 0.0005, percentage: 67 },
      { model: 'gemini-2.5-pro', tokens: Math.round(totalMessages * 140), cost: 0.0003, percentage: 33 },
    ],
    top_sessions: Array.from(sessions.values()).map((s) => ({
      session_id: s.session_id,
      title: s.title,
      tokens: s.message_count * 420,
      messages: s.message_count,
    })),
    hourly_pattern: Array.from({ length: 24 }, (_, hour) => ({ hour, tokens: hour === new Date().getHours() ? totalMessages * 420 : 0 })),
  })
})

// ---------------------------------------------------------------------------
// Sessions & Chat Routes
// ---------------------------------------------------------------------------
app.get('/api/v1/sessions/', (req, res) => {
  const limit = Number(req.query.limit || 50)
  const list = Array.from(sessions.values())
    .sort((a, b) => (b.created_at || '').localeCompare(a.created_at || ''))
    .slice(0, limit)
  res.json(list)
})

app.get('/api/v1/sessions/search', (req, res) => {
  const q = String(req.query.q || '').toLowerCase()
  const results = []
  for (const [sessionId, msgs] of sessionMessages.entries()) {
    for (const m of msgs) {
      if (!q || m.content.toLowerCase().includes(q)) {
        results.push({
          session_id: sessionId,
          role: m.role,
          content_snippet: m.content.slice(0, 180),
          timestamp: m.created_at,
          relevance_score: 1.0,
        })
      }
    }
  }
  res.json({ query: q, results: results.slice(0, Number(req.query.limit || 20)), total: results.length })
})

app.get('/api/v1/sessions/:sessionId/messages', (req, res) => {
  const msgs = sessionMessages.get(req.params.sessionId) || []
  const offset = Number(req.query.offset || 0)
  const limit = Number(req.query.limit || 200)
  res.json(msgs.slice(offset, offset + limit))
})

app.get('/api/v1/sessions/:sessionId/state', (req, res) => {
  const sessionId = req.params.sessionId
  const msgs = sessionMessages.get(sessionId) || []
  const runningTask = Array.from(tasks.values()).find(
    (t) => t.session_id === sessionId && (t.status === 'executing' || t.status === 'running'),
  )
  res.json({
    session_id: sessionId,
    is_running: Boolean(runningTask),
    task_id: runningTask ? runningTask.id : null,
    task_status: runningTask ? runningTask.status : null,
    started_at: runningTask ? runningTask.created_at : null,
    last_activity: nowIso(),
    last_activity_desc: runningTask ? 'Processing request' : null,
    current_tool: null,
    last_event_sequence: runningTask ? (taskEvents.get(runningTask.id)?.length || 0) : 0,
    message_count: msgs.length,
    error: null,
  })
})

app.get('/api/v1/sessions/:sessionId/events', (_req, res) => {
  res.json([])
})

app.get('/api/v1/sessions/:sessionId/timeline', (_req, res) => {
  res.json([])
})

app.get('/api/v1/sessions/:sessionId/stats', (req, res) => {
  const msgs = sessionMessages.get(req.params.sessionId) || []
  res.json({
    session_id: req.params.sessionId,
    total_actions: msgs.length,
    total_tool_calls: 0,
    agents_involved: ['Nexus Orchestrator'],
    action_types: { message: msgs.length },
    duration_ms: 0,
  })
})

app.patch('/api/v1/sessions/:sessionId/title', (req, res) => {
  const s = sessions.get(req.params.sessionId)
  if (s && req.body?.title) {
    s.title = String(req.body.title)
  }
  res.json({ status: 'ok' })
})

app.delete('/api/v1/sessions/:sessionId', (req, res) => {
  const msgs = sessionMessages.get(req.params.sessionId) || []
  sessions.delete(req.params.sessionId)
  sessionMessages.delete(req.params.sessionId)
  res.json({ status: 'deleted', messages_deleted: msgs.length })
})

app.post('/api/v1/sessions/index', (_req, res) => {
  res.json({ status: 'ok' })
})

app.get('/api/v1/chat/profiles', (_req, res) => {
  res.json(defaultProfiles)
})

app.post('/api/v1/chat/profiles/:sessionId', (req, res) => {
  res.json({ session_id: req.params.sessionId, profile_name: req.body?.profile_name || 'default', status: 'ok' })
})

app.get('/api/v1/chat/models', (_req, res) => {
  res.json(defaultModels)
})

function handleChatMessageExecution(sessionId, userText) {
  if (!sessions.has(sessionId)) {
    sessions.set(sessionId, {
      session_id: sessionId,
      title: userText.slice(0, 60) || 'New Conversation',
      created_at: nowIso(),
      message_count: 0,
    })
  }
  const msgs = sessionMessages.get(sessionId) || []
  const userMsg = {
    id: `msg-${crypto.randomUUID().slice(0, 8)}`,
    session_id: sessionId,
    role: 'user',
    content: userText,
    created_at: nowIso(),
  }
  msgs.push(userMsg)
  sessionMessages.set(sessionId, msgs)
  sessions.get(sessionId).message_count = msgs.length

  const taskId = `task-${crypto.randomUUID().slice(0, 8)}`
  const taskObj = {
    id: taskId,
    session_id: sessionId,
    title: userText.slice(0, 80) || 'Chat Task',
    description: userText,
    status: 'executing',
    priority: 1,
    created_at: nowIso(),
    updated_at: nowIso(),
  }
  tasks.set(taskId, taskObj)

  const replyText =
    `Received your message in Nexus preview mode:\n\n> ${userText}\n\n` +
    `The Node.js runtime backend is active on port ${PORT}. To connect the full Python FastAPI orchestrator and external LLM providers, configure your provider credentials in \`.env\` and connect a hosted database.`

  const assistantMsg = {
    id: `msg-${crypto.randomUUID().slice(0, 8)}`,
    session_id: sessionId,
    role: 'assistant',
    content: replyText,
    created_at: nowIso(),
    metadata: {
      task_id: taskId,
      status: 'completed',
      usage: { prompt_tokens: Math.max(12, userText.length), completion_tokens: 48, total_tokens: Math.max(12, userText.length) + 48 },
    },
  }

  const events = [
    {
      id: `evt-${crypto.randomUUID().slice(0, 8)}`,
      task_id: taskId,
      session_id: sessionId,
      event_type: 'task_started',
      data: { task_id: taskId, session_id: sessionId, title: taskObj.title },
      created_at: nowIso(),
      sequence: 1,
    },
  ]
  taskEvents.set(taskId, events)

  broadcastMonitor('task_started', { task_id: taskId, session_id: sessionId, title: taskObj.title })
  broadcastChat(sessionId, { type: 'task_started', task_id: taskId, session_id: sessionId, sequence: 1 })

  setTimeout(() => {
    const currentTask = tasks.get(taskId)
    if (!currentTask || currentTask.status === 'cancelled') return

    msgs.push(assistantMsg)
    sessions.get(sessionId).message_count = msgs.length
    currentTask.status = 'completed'
    currentTask.updated_at = nowIso()
    currentTask.result = { response: replyText }

    const completeEvent = {
      id: `evt-${crypto.randomUUID().slice(0, 8)}`,
      task_id: taskId,
      session_id: sessionId,
      event_type: 'task_completed',
      data: {
        task_id: taskId,
        session_id: sessionId,
        content: replyText,
        response: replyText,
        message: replyText,
        status: 'completed',
        usage: assistantMsg.metadata.usage,
      },
      created_at: nowIso(),
      sequence: 2,
    }
    events.push(completeEvent)

    broadcastMonitor('task_completed', { task_id: taskId, session_id: sessionId, status: 'completed' })
    broadcastMonitor('task_update', { task_id: taskId, title: currentTask.title, status: 'completed' })
    broadcastChat(sessionId, {
      type: 'task_completed',
      task_id: taskId,
      session_id: sessionId,
      content: replyText,
      response: replyText,
      sequence: 2,
    })
  }, 350)

  return { task_id: taskId, session_id: sessionId, status: 'executing' }
}

app.post('/api/v1/chat/send', (req, res) => {
  const message = String(req.body?.message || '').trim()
  const sessionId = String(req.body?.conversation_id || req.body?.session_id || `session-${crypto.randomUUID().slice(0, 8)}`)
  const result = handleChatMessageExecution(sessionId, message)
  res.json(result)
})

// ---------------------------------------------------------------------------
// Tasks & Agents Routes
// ---------------------------------------------------------------------------
app.get('/api/v1/tasks/', (req, res) => {
  const statusFilter = req.query.status ? String(req.query.status) : ''
  let list = Array.from(tasks.values())
  if (statusFilter) list = list.filter((t) => t.status === statusFilter)
  list.sort((a, b) => (b.created_at || '').localeCompare(a.created_at || ''))
  res.json(list)
})

app.get('/api/v1/tasks/:taskId', (req, res) => {
  const t = tasks.get(req.params.taskId)
  if (!t) return res.status(404).json({ detail: 'Task not found' })
  res.json(t)
})

app.get('/api/v1/tasks/:taskId/events', (req, res) => {
  const afterSeq = Number(req.query.after_seq || 0)
  const list = (taskEvents.get(req.params.taskId) || []).filter((e) => e.sequence > afterSeq)
  res.json(list)
})

app.get('/api/v1/tasks/:taskId/knowledge', (_req, res) => {
  res.json({ nodes: [], edges: [] })
})

app.post('/api/v1/tasks/:taskId/cancel', (req, res) => {
  const t = tasks.get(req.params.taskId)
  if (t) {
    t.status = 'cancelled'
    t.updated_at = nowIso()
  }
  res.json({ status: 'cancelled', task_id: req.params.taskId })
})

app.post('/api/v1/tasks/report', (req, res) => {
  const id = `report-${crypto.randomUUID().slice(0, 8)}`
  const taskObj = {
    id,
    title: req.body?.title || 'Generated Report',
    description: req.body?.topic || 'Report generation task',
    status: 'completed',
    priority: 1,
    created_at: nowIso(),
    updated_at: nowIso(),
    result: { summary: 'Report stub generated in preview mode.' },
  }
  tasks.set(id, taskObj)
  res.json(taskObj)
})

app.get('/api/v1/agents/', (_req, res) => {
  res.json(Array.from(agents.values()))
})

app.get('/api/v1/agents/:agentId', (req, res) => {
  const a = agents.get(req.params.agentId)
  if (!a) return res.status(404).json({ detail: 'Agent not found' })
  res.json(a)
})

app.post('/api/v1/agents/spawn', (req, res) => {
  const id = `agent-${crypto.randomUUID().slice(0, 8)}`
  const agent = {
    id,
    name: req.body?.name || 'Custom Agent',
    role: req.body?.role || 'specialist',
    description: req.body?.description || '',
    system_prompt: req.body?.system_prompt || '',
    status: 'idle',
    llm_model: req.body?.llm_model || 'gemini-2.5-flash',
    tools: req.body?.tools || [],
    created_at: nowIso(),
  }
  agents.set(id, agent)
  broadcastMonitor('agent_status', { agent_id: id, name: agent.name, role: agent.role, status: agent.status })
  res.json(agent)
})

// ---------------------------------------------------------------------------
// XSkill, Artifacts, Admin, Terminal & Decisions Routes
// ---------------------------------------------------------------------------
app.get('/api/v1/xskill/skills', (_req, res) => res.json(Array.from(xskills.values())))
app.delete('/api/v1/xskill/skills/:skillId', (req, res) => {
  xskills.delete(req.params.skillId)
  res.json({ status: 'deleted' })
})
app.get('/api/v1/xskill/experiences', (_req, res) => res.json(defaultExperiences))
app.get('/api/v1/xskill/stats', (_req, res) => {
  const list = Array.from(xskills.values())
  const avg = list.length ? list.reduce((acc, s) => acc + s.effectiveness, 0) / list.length : 0
  res.json({
    skills: { total_skills: list.length, avg_effectiveness: Number(avg.toFixed(2)) },
    experiences: { total: defaultExperiences.length },
  })
})

app.get('/api/v1/artifacts/grouped', (_req, res) => {
  res.json({ sessions: [], orphan_tasks: [], global: [], total_files: 0 })
})
app.get('/api/v1/artifacts/tree', (_req, res) => res.json([]))
app.get('/api/v1/artifacts/task/:taskId', (_req, res) => res.json([]))

app.get('/api/v1/plugins', (_req, res) => res.json(installedPlugins))
app.get('/api/v1/plugins/:name', (req, res) => {
  const found = installedPlugins.find((p) => p.name === req.params.name)
  if (!found) return res.status(404).json({ detail: 'Plugin not found' })
  res.json(found)
})

app.get('/api/v1/skill-runner', (_req, res) => res.json({ skills: scanRepoSkills() }))
app.post('/api/v1/skill-runner/scan', (_req, res) => {
  const skills = scanRepoSkills()
  res.json({ scanned: skills.length, message: `Scanned ${skills.length} skill(s)` })
})
app.get('/api/v1/skill-runner/:name', (req, res) => {
  const found = scanRepoSkills().find((s) => s.name === req.params.name)
  if (!found) return res.status(404).json({ detail: 'Skill not found' })
  let content = ''
  try {
    content = fs.readFileSync(path.join(__dirname, found.path), 'utf-8')
  } catch {
    content = ''
  }
  res.json({ skill: found, content })
})
app.post('/api/v1/skill-runner/invoke', (req, res) => {
  res.json({ status: 'completed', result: `Invoked ${req.body?.skill_name || 'skill'} in preview mode.` })
})

app.get('/api/v1/cron/jobs', (_req, res) => res.json(Array.from(cronJobs.values())))
app.post('/api/v1/cron/jobs', (req, res) => {
  const id = `cron-${crypto.randomUUID().slice(0, 8)}`
  const job = {
    id,
    name: req.body?.name || 'Scheduled Job',
    cron_expression: req.body?.cron_expression || '0 * * * *',
    task_description: req.body?.task_description || '',
    channel: req.body?.channel || 'default',
    status: 'active',
    created_at: nowIso(),
  }
  cronJobs.set(id, job)
  res.json(job)
})
app.delete('/api/v1/cron/jobs/:id', (req, res) => {
  cronJobs.delete(req.params.id)
  res.json({ status: 'deleted' })
})

app.post('/api/v1/batch/run', (req, res) => {
  const batchTasks = Array.isArray(req.body?.tasks) ? req.body.tasks : []
  res.json({
    batch_id: `batch-${crypto.randomUUID().slice(0, 8)}`,
    total: batchTasks.length,
    completed: batchTasks.length,
    failed: 0,
    results: batchTasks.map((t, idx) => ({
      index: idx,
      status: 'completed',
      output: `Preview execution completed for: ${typeof t === 'string' ? t : t?.prompt || t?.title || 'task'}`,
    })),
  })
})

app.post('/api/v1/terminal/complete', (_req, res) => res.json({ completions: [] }))
app.post('/api/v1/terminal/execute', (req, res) => {
  const cmd = String(req.body?.command || '')
  res.json({
    stdout: cmd ? `[preview-sandbox] Executed: ${cmd}\n` : '',
    stderr: '',
    exit_code: 0,
    cwd: '/app/applet',
  })
})

app.post('/api/v1/decisions/:decisionId/answer', (_req, res) => res.json({ status: 'ok' }))
app.post('/api/v1/attachments/upload', (_req, res) => {
  res.json({ files: [], total: 0, successful: 0, context: '' })
})

// Fallback for any other /api/* requests so the UI stays responsive
app.use('/api', (req, res) => {
  if (req.method === 'GET') return res.json([])
  res.status(501).json({ detail: `Endpoint ${req.method} /api${req.path} not yet migrated to Node.js preview runtime` })
})

// ---------------------------------------------------------------------------
// Static Frontend + SPA Fallback
// ---------------------------------------------------------------------------
app.use(express.static(FRONTEND_DIST))
app.use((_req, res) => {
  const indexPath = path.join(FRONTEND_DIST, 'index.html')
  if (fs.existsSync(indexPath)) {
    return res.sendFile(indexPath)
  }
  if (frontendBuildState === 'error') {
    return res
      .status(503)
      .send(`Frontend build failed: ${frontendBuildError}. Run \`npm run build\` to inspect errors.`)
  }
  ensureFrontendBuiltAsync()
  res
    .status(200)
    .type('html')
    .send(
      '<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="refresh" content="2"><title>Nexus — Building...</title></head><body style="font-family:system-ui,sans-serif;padding:2rem;background:#0f172a;color:#e2e8f0"><h2>Building Nexus frontend...</h2><p>This page will refresh automatically once ready.</p></body></html>',
    )
})

// ---------------------------------------------------------------------------
// HTTP + Multiplexed WebSocket Server on Port 3000
// ---------------------------------------------------------------------------
const server = http.createServer(app)
const wss = new WebSocketServer({ noServer: true })

server.on('upgrade', (request, socket, head) => {
  const url = new URL(request.url || '/', `http://${request.headers.host || 'localhost'}`)
  if (url.pathname === '/ws/monitor' || url.pathname.startsWith('/ws/chat/')) {
    wss.handleUpgrade(request, socket, head, (ws) => {
      wss.emit('connection', ws, request, url)
    })
  } else {
    socket.destroy()
  }
})

wss.on('connection', (ws, _request, url) => {
  if (url.pathname === '/ws/monitor') {
    monitorClients.add(ws)
    ws.send(JSON.stringify({ type: 'heartbeat', data: { timestamp: Date.now() } }))
    ws.on('message', (raw) => {
      try {
        const msg = JSON.parse(raw.toString())
        if (msg.type === 'ping') ws.send(JSON.stringify({ type: 'pong', timestamp: Date.now() }))
      } catch {
        // ignore invalid frames
      }
    })
    ws.on('close', () => monitorClients.delete(ws))
    return
  }

  const sessionId = url.pathname.replace('/ws/chat/', '').split('/')[0]
  if (!chatClients.has(sessionId)) chatClients.set(sessionId, new Set())
  chatClients.get(sessionId).add(ws)
  ws.send(JSON.stringify({ type: 'connected', session_id: sessionId }))

  ws.on('message', (raw) => {
    try {
      const msg = JSON.parse(raw.toString())
      if (msg.type === 'ping') {
        ws.send(JSON.stringify({ type: 'pong', timestamp: Date.now() }))
      } else if (msg.type === 'message' && msg.content) {
        handleChatMessageExecution(sessionId, String(msg.content))
      }
    } catch {
      // ignore invalid frames
    }
  })

  ws.on('close', () => {
    const set = chatClients.get(sessionId)
    if (set) {
      set.delete(ws)
      if (set.size === 0) chatClients.delete(sessionId)
    }
  })
})

setInterval(() => {
  broadcastMonitor('heartbeat', { timestamp: Date.now() })
}, 25000)

server.listen(PORT, HOST, () => {
  console.log(`Nexus server listening on http://${HOST}:${PORT}`)
  ensureFrontendBuiltAsync()
})
