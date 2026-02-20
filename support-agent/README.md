# Enterprise Support Agent (MVP)

Autonomous support agent with RAG over company docs, Jira integration, memory management, guardrails, and observability.

## Architecture

```
User -> FastAPI /chat -> Agent Graph (LangGraph-style pipeline)
                            |
                  +---------+---------+
                  |         |         |
            Classify    Retrieve    Tools
            Intent     (pgvector)  (Jira)
                  |         |         |
                  +---------+---------+
                            |
                      Draft Answer
                     (with citations)
```

## Quick Start

### 1. Prerequisites

- Python 3.11+
- Docker & Docker Compose
- OpenAI API key

### 2. Setup

```bash
cd support-agent

# Copy env file and fill in your keys
cp .env.example .env
# Edit .env: set OPENAI_API_KEY (required), JIRA_* (optional)

# Option A: Docker Compose (recommended)
docker compose up -d

# Option B: Local development
python -m venv .venv
source .venv/bin/activate   # Linux/Mac
# .venv\Scripts\activate    # Windows

pip install -r requirements.txt
```

### 3. Start Postgres (if running locally)

```bash
docker compose up -d postgres
```

### 4. Ingest Documents

Place `.md` or `.txt` files in `./docs/`, then:

```bash
python -m app.rag.ingest
```

### 5. Run the Server

```bash
uvicorn app.main:app --reload --port 8000
```

### 6. Test with curl

**Chat (RAG question):**
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What is the refund policy?"}'
```

**Chat (Jira lookup):**
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "s1", "message": "What is the status of PROJ-123?"}'
```

**Chat (with session):**
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "user-42", "message": "How do I get laptop access?"}'
```

**Health check:**
```bash
curl http://localhost:8000/health
```

**Metrics (Prometheus format):**
```bash
curl http://localhost:8000/metrics
```

**Metrics (JSON):**
```bash
curl http://localhost:8000/metrics/json
```

## Running Tests

```bash
pytest -v
```

Tests cover:
- **test_policies.py**: Secret redaction, prompt injection detection, disallowed content
- **test_retrieval.py**: Tool executor validation (allowlist, arg types, patterns)
- **test_agent_smoke.py**: Agent guardrails (system prompt protection, blocked content)

## Project Structure

```
support-agent/
  app/
    main.py              # FastAPI app with /chat, /health, /metrics
    config.py            # Centralised settings from .env
    agent/
      graph.py           # Agent pipeline: classify -> retrieve -> tools -> answer
      prompts.py         # System prompt and templates
      memory.py          # Sliding window + summary memory (Postgres)
      policies.py        # Guardrails: redaction, injection detection, content rules
    rag/
      ingest.py          # Doc ingestion: read -> chunk -> embed -> store
      retriever.py       # pgvector cosine similarity search
      schema.py          # SQLAlchemy models (document_chunks, session_memory)
    tools/
      jira.py            # Read-only Jira API client
      executor.py        # Tool gateway: allowlist, validation, redaction
    observability/
      tracing.py         # OpenTelemetry setup
      metrics.py         # Prometheus + JSON metrics
  tests/
  docs/                  # Company docs to ingest (md, txt)
  docker-compose.yml
  requirements.txt
  .env.example
```

## Key Design Decisions

- **Tool gateway pattern**: All tool calls go through `executor.py` which enforces an allowlist, validates argument types/patterns, blocks URLs, and redacts secrets from results.
- **Prompt injection defence**: Retrieved chunks are scanned for injection patterns and wrapped with explicit "evidence only" framing.
- **Memory**: Sliding window (last 10 messages) + LLM-generated summary refreshed every 6 turns, stored per session in Postgres.
- **Observability**: OpenTelemetry spans on every node, Prometheus-format metrics endpoint.
