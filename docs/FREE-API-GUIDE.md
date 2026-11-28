# Free LLM & Tool API Guide for Nexus

Nexus supports several free LLM, embedding, and web-search providers out of the box with **zero API keys required**.

---

## Overview of Free LLM Providers

| Provider | Base URL | Auth | Rate Limit | Models |
|----------|----------|------|-----------|--------|
| **Kilo Gateway** | `https://api.kilo.ai/api/gateway/v1` | None (IP-based) | 200 req/hr/IP | `kilo-auto/free`, `nemotron-120b`, `poolside-laguna` |
| **Pollinations AI** | `https://text.pollinations.ai/openai` | None | Unlimited* | `openai`, `mistral`, `llama`, `qwen` |
| **GPT4Free (g4f)** | Local Python library | None | Provider-dependent | `gpt-4o`, `gpt-4`, `claude`, `llama-3` |

> *Pollinations does not publish a fixed quota, though rate throttling applies under heavy load.

---

## 1. Kilo Gateway (Recommended)

Default zero-config provider that automatically routes requests to the best available free model.

### `.env` Configuration

```env
CORE_LLM_PROVIDER=kilo
CORE_LLM_MODEL=kilo-auto/free
KILO_GATEWAY_ENABLED=true
KILO_GATEWAY_BASE_URL=https://api.kilo.ai/api/gateway/v1
```

### Direct `curl` Example

```bash
curl -X POST https://api.kilo.ai/api/gateway/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer anonymous" \
  -d '{
    "model": "kilo-auto/free",
    "messages": [{"role": "user", "content": "Hello!"}],
    "temperature": 0.7,
    "max_tokens": 1024
  }'
```

### Python Example (OpenAI SDK)

```python
from openai import AsyncOpenAI

client = AsyncOpenAI(
    api_key="anonymous",
    base_url="https://api.kilo.ai/api/gateway/v1",
)

response = await client.chat.completions.create(
    model="kilo-auto/free",
    messages=[{"role": "user", "content": "Hello!"}],
    temperature=0.7,
    max_tokens=1024,
)
print(response.choices[0].message.content)
```

### Free Models on Kilo

| Model ID | Description |
|----------|-------------|
| `kilo-auto/free` | Automatically routes to the strongest available free model |
| `nvidia/nemotron-3-super-120b-a12b:free` | Nemotron 3 Super 120B (strong reasoning) |
| `poolside/laguna-m.1:free` | Poolside Laguna (coding & general tasks) |
| `openrouter/free` | OpenRouter free-tier models |

### Streaming

```python
stream = await client.chat.completions.create(
    model="kilo-auto/free",
    messages=[{"role": "user", "content": "Write a short poem"}],
    stream=True,
)
async for chunk in stream:
    if chunk.choices[0].delta.content:
        print(chunk.choices[0].delta.content, end="")
```

---

## 2. Pollinations AI

Free, OpenAI-compatible text endpoint requiring no account signup.

### `.env` Configuration

```env
CORE_LLM_PROVIDER=pollinations
CORE_LLM_MODEL=openai
POLLINATION_ENABLED=true
POLLINATION_BASE_URL=https://text.pollinations.ai/openai
```

### Direct `curl` Example

```bash
curl -X POST https://text.pollinations.ai/openai/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "openai",
    "messages": [{"role": "user", "content": "Hello!"}],
    "temperature": 0.7,
    "max_tokens": 1024
  }'
```

### Python Example

```python
from openai import AsyncOpenAI

client = AsyncOpenAI(
    api_key="not-needed",
    base_url="https://text.pollinations.ai/openai",
)

response = await client.chat.completions.create(
    model="openai",  # or: mistral, llama, qwen
    messages=[{"role": "user", "content": "Hello!"}],
)
print(response.choices[0].message.content)
```

### Available Models on Pollinations

| Model ID | Backend |
|----------|---------|
| `openai` | GPT-4o mini |
| `mistral` | Mistral Large |
| `llama` | Llama 3.x |
| `qwen` | Qwen 2.5 |

---

## 3. GPT4Free (`g4f`)

Python library aggregating multiple free third-party providers. Requires optional package installation.

### Installation

```bash
pip install g4f
```

### `.env` Configuration

```env
G4F_ENABLED=true
```

### Python Example

```python
import g4f
import asyncio

# Synchronous call
response = g4f.ChatCompletion.create(
    model="gpt-4o",
    messages=[{"role": "user", "content": "Hello!"}],
)
print(response)

# Async streaming
async def stream_g4f():
    response = g4f.ChatCompletion.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": "Write a poem"}],
        stream=True,
    )
    for chunk in response:
        print(chunk, end="")

asyncio.run(stream_g4f())
```

### Notes on `g4f`

- Less stable than Kilo Gateway or Pollinations because it depends on upstream community endpoints.
- Does not reliably support function calling / tool use.
- Recommended strictly as a last-resort fallback.

---

## 4. Calling via the Nexus OpenAI-Compatible API

Nexus exposes `/v1/chat/completions`, acting as an OpenAI-compatible proxy with automatic failover across configured providers.

### External Client Configuration (Cursor, Continue.dev, LangChain, etc.)

```env
OPENAI_BASE_URL=http://localhost:8000/v1
OPENAI_API_KEY=nexus
```

### `curl` Example

```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer nexus" \
  -d '{
    "model": "nexus",
    "messages": [{"role": "user", "content": "Explain quantum computing"}],
    "stream": true
  }'
```

### Python Example

```python
from openai import OpenAI

client = OpenAI(
    api_key="nexus",
    base_url="http://localhost:8000/v1",
)

response = client.chat.completions.create(
    model="nexus",
    messages=[{"role": "user", "content": "Hello!"}],
    stream=True,
)
for chunk in response:
    if chunk.choices[0].delta.content:
        print(chunk.choices[0].delta.content, end="")
```

---

## 5. Automatic Fallback Chain

Nexus automatically fails over across providers when errors or rate limits occur:

```text
Core Provider → Agent Provider → Kilo Free Models → Pollinations → g4f
```

Detailed precedence:

1. **Core LLM** (primary configured provider)
2. **Agent LLM** (if configured separately from Core)
3. **Kilo Gateway**: `kilo-auto/free` → `nemotron-120b:free` → `poolside-laguna:free`
4. **Pollinations**: `openai` → `mistral` → `llama` → `qwen`
5. **g4f**: `gpt-4o` → `gpt-4` → `claude` → `llama-3`

Every provider is guarded by:
- **Circuit Breaker**: Automatically trips after consecutive failures.
- **Cooldown Recovery**: Half-open probes restore healthy providers automatically.
- **Retry + Exponential Backoff**: 3 retries with randomized jitter.

### Custom Fallback Order

```env
# Format: provider:model:api_key (api_key optional)
LLM_FALLBACK_PROVIDERS=openrouter:meta-llama/llama-3-8b-instruct:free,kilo:kilo-auto/free
```

---

## 6. Free Embeddings

### Option A: HuggingFace (Offline, No API Key)

```env
EMBEDDING_PROVIDER=huggingface
EMBEDDING_MODEL=Qwen/Qwen3-Embedding-0.6B
```

Downloads on first startup and caches locally thereafter. Supports multilingual text out of the box.

### Option B: Local Ollama

```env
EMBEDDING_PROVIDER=local
EMBEDDING_MODEL=nomic-embed-text
EMBEDDING_BASE_URL=http://localhost:11434/v1
```

### Automatic Embedding Fallback

Regardless of the primary embedding provider, Nexus can fall back to the local `Qwen3-Embedding-0.6B` model if the remote provider fails.

---

## 7. Free Web Search APIs

| Service | Free Tier | Config |
|---------|-----------|--------|
| **DuckDuckGo** | Unlimited, no API key | Built-in, always available |
| **Brave Search** | 2,000 queries/month | `BRAVE_SEARCH_API_KEY=...` |
| **Serper.dev** | 2,500 free queries | `SERPER_API_KEY=...` |
| **Tavily** | 1,000 queries/month | `TAVILY_API_KEY=...` |
| **SearXNG** | Self-hosted, unlimited | `SEARXNG_BASE_URL=http://...` |

---

## 8. Zero-Config Quick Start

Run Nexus immediately without configuring any API keys:

```bash
# 1. Copy example environment
cp .env.example .env

# 2. Start services
docker compose up -d

# 3. Verify API
curl http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer nexus" \
  -d '{"model":"nexus","messages":[{"role":"user","content":"Hello!"}]}'
```

Kilo Gateway free tier is enabled by default so you can start right away.

---

## Tips & Best Practices

1. **Enable at least two free providers** for resilient failover:
   ```env
   KILO_GATEWAY_ENABLED=true
   POLLINATION_ENABLED=true
   G4F_ENABLED=true
   ```
2. **Kilo Gateway is the strongest free option** — reliable, with streaming and tool-calling support.
3. **Kilo rate limits (200 req/hr/IP)** are ideal for development and testing; configure a paid provider for production workloads.
4. **Pollinations** works well for lightweight chat tasks that do not require tool calls.
5. **Use `g4f` only as a last resort** due to upstream volatility.
6. **Run local Ollama** if you have a GPU for unlimited, private inference:
   ```env
   LOCAL_LLM_ENABLED=true
   LOCAL_LLM_BASE_URL=http://localhost:11434/v1
   LOCAL_LLM_MODEL=qwen2.5:32b
   ```
