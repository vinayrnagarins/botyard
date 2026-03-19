# Botyard V2 Design Document

**Date**: 2026-03-19
**Status**: Approved

## Overview

Extend Botyard with a CRUD web UI, PostgreSQL storage, scheduling, and intelligent tool filtering. All features must be testable end-to-end.

## New Features

### 1. PostgreSQL Migration
- Replace SQLite (`aiosqlite`) with PostgreSQL (`asyncpg` + `SQLAlchemy` async)
- Tables: `bots`, `mcp_integrations`, `schedules`
- MCP catalog moves from `config/mcp_catalog.json` to `mcp_integrations` table
- Seed Postgres from existing JSON catalog on first run
- Keep `BotStore` interface, swap implementation

### 2. Web UI — FastAPI + React
**Backend** (`web/api/`):
- FastAPI REST API
- `GET/POST/PUT/DELETE /api/bots` — bot CRUD
- `GET/POST/PUT/DELETE /api/mcps` — MCP integration CRUD
- `PUT /api/bots/{name}/prompt` — edit bot system prompt
- `GET/POST/PUT/DELETE /api/schedules` — scheduling CRUD
- `POST /api/mcps/{name}/test` — test MCP connection
- `GET /api/health`

**Frontend** (`web/frontend/`):
- Vite + React + TypeScript
- Tailwind CSS
- Pages: Dashboard (bot list), Bot Detail/Edit, MCP Integrations, Schedules

### 3. MCP Integrations via UI
- CRUD for MCP server entries stored in Postgres
- Fields: name, display_name, description, transport, url, command, args, auth, capabilities, tool_filter
- Test connection button (backend calls `list_tools()` on the MCP)
- Bot create/edit selects MCPs from available integrations

### 4. Scheduling — Postgres Polling Scheduler
No APScheduler. Pure Postgres + asyncio polling.

**Table:**
```sql
CREATE TABLE schedules (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    bot_name TEXT NOT NULL REFERENCES bots(name),
    cron_expr TEXT NOT NULL,
    query TEXT NOT NULL,
    slack_channel TEXT NOT NULL,
    enabled BOOLEAN DEFAULT true,
    next_run_at TIMESTAMPTZ NOT NULL,
    last_run_at TIMESTAMPTZ,
    locked_by TEXT,
    locked_at TIMESTAMPTZ,
    created_by TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now()
);
```

**Mechanism:**
- Background asyncio task polls every 60 seconds
- `SELECT ... WHERE next_run_at <= now() FOR UPDATE SKIP LOCKED` to claim jobs
- After execution, compute `next_run_at` from cron expression via `croniter`
- Stale lock recovery: locks older than 5 minutes are reclaimed
- Works with single or multiple replicas
- No extra infra beyond Postgres

### 5. Intelligent Tool Filtering — Tool Selector Agent
Separate ADK agent using a cheap model (Haiku) that pre-filters tools.

**Flow:**
1. User query arrives at executor
2. Tool Selector Agent receives: user query + all available tool names/descriptions
3. Haiku reasons about which tools are relevant, returns filtered list
4. Executor Agent is built with only the filtered tools
5. Full model (Sonnet/Opus) runs with reduced tool set

**Module:** `agents/tool_selector/agent.py`
- Configurable per bot: `use_tool_filter: bool` on BotConfig
- Testable with mock LLM responses

## Updated Data Models

```python
class McpConfig(BaseModel):
    name: str
    display_name: str
    description: str
    transport: Literal["stdio", "http"]
    command: str | None = None
    args: list[str] | None = None
    url: str | None = None
    headers: dict[str, str] | None = None
    auth: str | None = None
    env_vars: list[str] | None = None
    capabilities: list[str] | None = None
    tool_filter: list[str] | None = None

class BotConfig(BaseModel):
    name: str
    display_name: str
    description: str
    mcps: list[McpConfig]
    system_prompt: str
    context: dict[str, str]
    model: str | None = None
    use_tool_filter: bool = False
    created_by: str
    created_at: datetime
    updated_at: datetime | None = None

class Schedule(BaseModel):
    id: UUID
    bot_name: str
    cron_expr: str
    query: str
    slack_channel: str
    enabled: bool = True
    next_run_at: datetime
    last_run_at: datetime | None = None
    created_by: str
    created_at: datetime
```

## Project Structure (New/Modified)

```
botyard/
  web/
    api/
      __init__.py
      main.py              # FastAPI app
      routes/
        bots.py            # Bot CRUD endpoints
        mcps.py            # MCP integration endpoints
        schedules.py       # Schedule endpoints
      schemas.py           # Request/response Pydantic models
    frontend/
      package.json
      vite.config.ts
      src/
        App.tsx
        pages/
          Dashboard.tsx
          BotDetail.tsx
          McpIntegrations.tsx
          Schedules.tsx
        components/
          BotCard.tsx
          McpForm.tsx
          ScheduleForm.tsx
          CronInput.tsx
        api/
          client.ts         # API client
  storage/
    models.py              # Updated models (add Schedule, updated_at, use_tool_filter)
    db.py                  # PostgreSQL implementation (replaces SQLite)
    migrations/            # DB migration scripts
  agents/
    tool_selector/
      __init__.py
      agent.py             # Tool Selector Agent (Haiku)
  scheduler/
    __init__.py
    loop.py                # Postgres polling scheduler
  tests/
    test_api_bots.py
    test_api_mcps.py
    test_api_schedules.py
    test_scheduler.py
    test_tool_selector.py
    test_e2e.py
```

## Dependencies (New)

- `asyncpg` — async PostgreSQL driver
- `sqlalchemy[asyncio]` — async ORM
- `fastapi` — web framework
- `uvicorn` — ASGI server
- `croniter` — cron expression parsing
- `alembic` — database migrations

## E2E Testability

- API: `httpx.AsyncClient` with test Postgres (docker-compose or testcontainers)
- Frontend: Playwright
- Scheduler: Mock time + verify DB state transitions
- Tool Selector: Mock Haiku responses, verify filtered tool lists
- Integration: Full API → DB → Executor flows with mocked MCP sessions
