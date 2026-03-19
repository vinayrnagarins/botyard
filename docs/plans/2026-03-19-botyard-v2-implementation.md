# Botyard V2 Implementation Plan

**Design doc:** `docs/plans/2026-03-19-botyard-v2-design.md`

## Work Streams (Parallelizable)

### Stream A: PostgreSQL Migration + Storage Layer
**Goal:** Replace SQLite with PostgreSQL, migrate all storage code.

1. Add new dependencies to `pyproject.toml`: `asyncpg`, `sqlalchemy[asyncio]`, `alembic`, `croniter`
2. Create `storage/postgres.py` — new PostgreSQL-backed store implementing the same interface as `BotStore`
   - Use SQLAlchemy async engine + asyncpg driver
   - Tables: `bots` (name PK, config JSON, created_by, created_at, updated_at), `mcp_integrations` (name PK, config JSON, created_at, updated_at), `schedules` (id UUID PK, bot_name FK, cron_expr, query, slack_channel, enabled, next_run_at, last_run_at, locked_by, locked_at, created_by, created_at)
3. Create `storage/migrations/` with Alembic setup and initial migration
4. Update `storage/models.py` — add `Schedule` model, add `use_tool_filter` and `updated_at` to `BotConfig`
5. Create seed script that loads `config/mcp_catalog.json` into `mcp_integrations` table
6. Update `config/settings.py` — add `DATABASE_URL` env var (default: `postgresql://localhost:5432/botyard`)
7. Update `storage/db.py` — swap to PostgreSQL implementation, keep interface compatible
8. Write tests: `tests/test_postgres_store.py` — all existing db tests adapted for Postgres
9. Add `docker-compose.yml` with Postgres service for local dev

### Stream B: FastAPI Backend API
**Goal:** REST API for bots, MCPs, and schedules CRUD.

1. Create `web/__init__.py`, `web/api/__init__.py`, `web/api/main.py` — FastAPI app with CORS middleware
2. Create `web/api/schemas.py` — request/response Pydantic models (BotCreate, BotUpdate, BotResponse, McpCreate, McpUpdate, McpResponse, ScheduleCreate, ScheduleUpdate, ScheduleResponse)
3. Create `web/api/routes/__init__.py`
4. Create `web/api/routes/bots.py`:
   - `GET /api/bots` — list all bots
   - `POST /api/bots` — create bot
   - `GET /api/bots/{name}` — get bot
   - `PUT /api/bots/{name}` — update bot (includes prompt editing)
   - `DELETE /api/bots/{name}` — delete bot
5. Create `web/api/routes/mcps.py`:
   - `GET /api/mcps` — list all MCP integrations
   - `POST /api/mcps` — add MCP integration
   - `GET /api/mcps/{name}` — get MCP integration
   - `PUT /api/mcps/{name}` — update MCP integration
   - `DELETE /api/mcps/{name}` — delete MCP integration
   - `POST /api/mcps/{name}/test` — test MCP connection (calls list_tools)
6. Create `web/api/routes/schedules.py`:
   - `GET /api/schedules` — list all schedules
   - `POST /api/schedules` — create schedule
   - `GET /api/schedules/{id}` — get schedule
   - `PUT /api/schedules/{id}` — update schedule
   - `DELETE /api/schedules/{id}` — delete schedule
7. Create `web/api/deps.py` — dependency injection for DB store
8. Write tests: `tests/test_api_bots.py`, `tests/test_api_mcps.py`, `tests/test_api_schedules.py` using httpx.AsyncClient

### Stream C: React Frontend
**Goal:** Web UI for managing bots, MCPs, and schedules.

1. Initialize Vite + React + TypeScript project in `web/frontend/`
   - `npm create vite@latest . -- --template react-ts`
   - Add Tailwind CSS
2. Create `web/frontend/src/api/client.ts` — typed API client using fetch
3. Create pages:
   - `Dashboard.tsx` — lists bots with cards (name, description, MCPs, edit/delete buttons)
   - `BotDetail.tsx` — view/edit bot (prompt editor, MCP selection, toggle tool filter)
   - `McpIntegrations.tsx` — list/add/edit/delete MCP integrations + test connection
   - `Schedules.tsx` — list/add/edit/delete schedules with cron expression input
4. Create components:
   - `BotCard.tsx` — summary card for dashboard
   - `McpForm.tsx` — form for adding/editing MCP integration
   - `ScheduleForm.tsx` — form for adding/editing schedule
   - `CronInput.tsx` — cron expression input with human-readable preview
   - `Layout.tsx` — nav bar + page layout
5. Add routing with react-router-dom
6. Wire up API client to all pages
7. Add basic error handling and loading states

### Stream D: Scheduler
**Goal:** Postgres polling scheduler that triggers bot queries on cron schedules.

1. Create `scheduler/__init__.py`
2. Create `scheduler/loop.py`:
   - `scheduler_loop(instance_id, db_store, slack_app)` — async function
   - Polls every 60 seconds
   - Claims due jobs with `FOR UPDATE SKIP LOCKED`
   - Executes `run_query()` for each claimed job
   - Computes `next_run_at` using `croniter`
   - Releases lock and updates `last_run_at`
   - Stale lock recovery (5 min threshold)
3. Create `scheduler/utils.py`:
   - `compute_next_run(cron_expr, from_time)` — wrapper around croniter
   - `validate_cron_expr(cron_expr)` — validation helper
4. Integrate into `bot.py` — start scheduler loop as background task alongside Slack bot
5. Write tests: `tests/test_scheduler.py` — test claim logic, stale lock recovery, cron computation

### Stream E: Tool Selector Agent
**Goal:** ADK agent using Haiku that pre-filters tools before executor runs.

1. Create `agents/tool_selector/__init__.py`
2. Create `agents/tool_selector/agent.py`:
   - `select_tools(query, available_tools, model)` — async function
   - Builds a prompt with all tool names + descriptions
   - Calls Haiku to get a JSON list of relevant tool names
   - Returns filtered list
   - Falls back to all tools if Haiku call fails
3. Update `storage/models.py` — add `use_tool_filter: bool = False` to BotConfig
4. Update `agents/executor/agent.py`:
   - After bridging MCP tools, if `bot_config.use_tool_filter` is True, call Tool Selector Agent
   - Build executor with only the filtered tools
5. Write tests: `tests/test_tool_selector.py` — mock LLM responses, verify filtering logic

### Stream F: E2E Tests
**Goal:** Full end-to-end test coverage.

1. Create `tests/conftest.py` — shared fixtures (test Postgres, test FastAPI client, mock Slack)
2. Create `tests/test_e2e.py`:
   - Test: Create MCP integration via API → Create bot via API → Verify bot in DB
   - Test: Create schedule via API → Verify schedule in DB → Mock scheduler tick → Verify execution
   - Test: Edit bot prompt via API → Verify updated in DB
   - Test: Tool selector filters tools correctly in executor flow
3. Create `docker-compose.test.yml` — Postgres for test runs
