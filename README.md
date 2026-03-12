# Botyard

A Slack bot that lets users create custom agentic workflows ("bots") on demand via natural language. Each bot is backed by configurable MCP (Model Context Protocol) servers and powered by Claude via Google Agent Development Kit (ADK).

## Quick start — try the existing bot

There is already a bot called **`botyard`** running in Slack that you can experiment with right away. No setup required.

Try these in any channel where `@botyard` is invited, or DM the bot directly:

```
@botyard help
@botyard cataloginterfaces summarize JIRA updates from the last day
```

Contact **vinay.nagar@instacart.com** for MCP tokens and access.

## How it works

1. **Build a bot**: `@botyard build me a bot called cataloginterfaces using atlassian, github, glean`
   - An Intent Agent understands the request, validates MCPs against a catalog, and saves the bot config to SQLite.
   - Supports multi-turn conversation — the Intent Agent can ask clarifying questions before saving.

2. **Query a bot**: `@botyard cataloginterfaces summarize updates from last 2 days`
   - Keyword routing loads the bot config, dynamically constructs an execution agent wired to the configured MCPs, runs the query, and replies in a Slack thread.
   - Supports follow-up questions within the same session (10-minute TTL).

3. **List bots**: `@botyard help`

4. **DMs**: You can also DM the bot directly — no `@botyard` prefix needed.

## System design

```
┌─────────────────────────────────────────────────────────────────────┐
│                          Slack (Socket Mode)                        │
│                                                                     │
│   @botyard build me a bot       @botyard mybot <question>           │
│   called mybot using X, Y       mybot <follow-up>                   │
└──────────┬──────────────────────────────┬───────────────────────────┘
           │                              │
           ▼                              ▼
┌─────────────────────┐     ┌──────────────────────────────┐
│    Message Router    │     │       Message Router          │
│  (keyword matching)  │     │    (keyword matching)         │
│                      │     │                               │
│  "build..." → BUILD  │     │  "<keyword>..." → QUERY       │
│  "help"     → HELP   │     │  (active session) → CONTINUE  │
└──────────┬──────────┘     └──────────────┬───────────────┘
           │                               │
           ▼                               ▼
┌─────────────────────┐     ┌──────────────────────────────┐
│    Intent Agent      │     │      Executor Agent           │
│    (Claude LLM)      │     │      (Claude LLM)             │
│                      │     │                               │
│  Tools:              │     │  Dynamic tools from MCPs:     │
│  • lookup_mcps()     │     │  • atlassian__searchJira...   │
│  • suggest_mcps()    │     │  • github__search_issues...   │
│  • save_bot()        │     │  • glean__search...           │
│                      │     │                               │
│  Multi-turn: asks    │     │  Multi-turn: maintains        │
│  clarifying Qs       │     │  session for follow-ups       │
└──────────┬──────────┘     └──────────────┬───────────────┘
           │                               │
           ▼                               ▼
┌─────────────────────┐     ┌──────────────────────────────┐
│   MCP Catalog        │     │     MCP Connections           │
│   (mcp_catalog.json) │     │     (Runlayer OAuth)          │
│                      │     │                               │
│  atlassian: 8 tools  │     │  ┌─────────┐ ┌────────┐     │
│  github: 9 tools     │     │  │Atlassian│ │ GitHub │     │
│  glean: 3 tools      │     │  └────┬────┘ └───┬────┘     │
│                      │     │       │           │          │
└──────────┬──────────┘     │  ┌────┴────┐      │          │
           │                │  │  Glean  │      │          │
           ▼                │  └─────────┘      │          │
┌─────────────────────┐     └──────────────────────────────┘
│   SQLite Storage     │                │
│   (bot configs)      │                ▼
│                      │     ┌──────────────────────────────┐
│  name: "mybot"       │     │    McpBridgeTool              │
│  mcps: [atl, gh, gl] │     │    (BaseTool subclass)        │
│  system_prompt: ...  │     │                               │
│  tool_filter: [...]  │     │  Passes MCP JSON Schema       │
└─────────────────────┘     │  directly to ADK               │
                             │  FunctionDeclaration           │
                             │  → LLM sees exact params       │
                             └──────────────────────────────┘
```

**Key data flows:**
- **Build flow**: Slack → Router → Intent Agent → MCP Catalog (validate) → SQLite (save config)
- **Query flow**: Slack → Router → SQLite (load config) → MCP Connections → Executor Agent → Slack thread
- **Follow-up**: Slack → Active Session check → Reuse existing Runner + MCP connections → Slack thread

## Setting up a new bot instance

If you want to run your own instance of Botyard (e.g., for a different team or with custom MCPs), follow these steps.

### Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) package manager
- [Claude Code](https://docs.anthropic.com/en/docs/claude-code) installed and authenticated (for LLM credentials)
- A Slack workspace where you can create apps

### 1. Install dependencies

```bash
cd pocs/botyard
uv sync
```

### 2. Create a Slack app

Go to [api.slack.com/apps](https://api.slack.com/apps) and create a new app:

**Socket Mode:**
- Enable Socket Mode under **Settings > Socket Mode**
- Generate an **App-Level Token** with `connections:write` scope — this is your `SLACK_APP_TOKEN` (starts with `xapp-`)

**Bot Token Scopes** (under **OAuth & Permissions**):
- `app_mentions:read`
- `chat:write`
- `im:history` (for DM support)

**Event Subscriptions** (under **Event Subscriptions > Subscribe to bot events**):
- `app_mention`
- `message.im` (for DM support)

**Install the app** to your workspace. Copy the **Bot User OAuth Token** — this is your `SLACK_BOT_TOKEN` (starts with `xoxb-`).

### 3. Configure environment

```bash
cp .env.example .env
```

Edit `.env` with your Slack tokens:

```
SLACK_BOT_TOKEN=xoxb-your-bot-token
SLACK_APP_TOKEN=xapp-your-app-token
```

The Anthropic API key is automatically resolved from your Claude Code credentials (`~/.claude/.credentials.json`). You can also set `ANTHROPIC_API_KEY` explicitly in `.env`.

### 4. Authenticate MCP servers

Botyard connects to MCP servers via Runlayer. On first connection to each MCP, a browser window opens for OAuth authentication. Tokens are cached locally in `.mcp_tokens_*.json` files (one per MCP to avoid OAuth state conflicts).

You can pre-authenticate by running the local test (see below).

## Running locally

### Option A: Test without Slack (recommended first)

The local test script exercises the full flow without needing Slack:

```bash
# Step 1: Create a test bot (saves config to SQLite, no LLM call)
uv run python test_local.py build

# Step 2: List bots in the DB
uv run python test_local.py list

# Step 3: Query the bot (connects to MCPs, calls Claude)
# First run will open browser tabs for OAuth — authenticate each one.
uv run python test_local.py query
```

### Option B: Run the Slack bot

```bash
uv run python bot.py
```

The bot connects to Slack via Socket Mode. Mention `@botyard` in any channel where the bot is invited, or DM the bot directly:

```
@botyard help
@botyard build me a bot called myteam using atlassian, github, glean
@botyard myteam what tickets were updated today?
```

In DMs, skip the `@botyard` prefix:
```
build me a bot called myteam using atlassian, github, glean
myteam what tickets were updated today?
```

## Running tests

```bash
uv run python -m pytest tests/ -v
```

## MCP catalog

The `config/mcp_catalog.json` file defines available MCP servers. Each entry has:

| Field | Description |
|-------|-------------|
| `display_name` | Human-readable name shown to users |
| `description` | What the MCP provides |
| `transport` | Connection type: `http` or `stdio` |
| `url` | MCP server URL (for HTTP transport) |
| `auth` | Auth method: `runlayer_oauth`, `bearer`, or `none` |
| `capabilities` | List of capability tags (informational) |
| `tool_filter` | Optional list of tool names to expose (reduces prompt bloat) |

To add a new MCP, add an entry to `mcp_catalog.json`. The key becomes the MCP name used in bot configs.

## Project structure

```
botyard/
  bot.py                    # Slack bot entry point (DMs + @mentions, session management)
  test_local.py             # Local E2E test (no Slack)
  config/
    settings.py             # App configuration
    catalog.py              # MCP catalog lookup/recommend
    mcp_catalog.json        # Pre-registered MCP servers (with tool_filter)
  agents/
    router.py               # Keyword-based message routing
    intent/
      agent.py              # Intent Agent (bot builder, multi-turn)
      tools.py              # Intent Agent tools (lookup, recommend, save)
    executor/
      agent.py              # Dynamic execution agent factory (MCP_HINTS, Slack formatting)
      runner.py             # ADK Runner wrapper (timeout, step logging)
  mcp_client/
    auth.py                 # OAuth token storage and credential resolution
    connection.py           # MCP connection manager (HTTP/stdio, per-MCP token files)
    bridge.py               # McpBridgeTool — MCP-to-ADK bridge with JSON Schema passthrough
  storage/
    models.py               # Pydantic models (BotConfig, McpConfig with tool_filter)
    db.py                   # SQLite storage
  tests/                    # Unit and integration tests
```

## Troubleshooting

**"No Anthropic API key found"**: Make sure Claude Code is authenticated (`claude` in terminal), or set `ANTHROPIC_API_KEY` in `.env`.

**MCP connection fails with "unhandled errors in a TaskGroup"**: The OAuth token may have expired. Delete the corresponding `.mcp_tokens_*.json` file and re-run — a browser window will open to re-authenticate.

**"Model not found"**: Make sure `google-adk[extensions]` is installed (`uv sync` should handle this). The default model string is `anthropic/claude-sonnet-4-20250514`.

**Bot not responding to DMs**: Ensure the Slack app has `im:history` scope and subscribes to `message.im` events.

**Query takes too long**: Check that `tool_filter` is configured in `mcp_catalog.json` for the relevant MCPs. Without filtering, all tools are exposed (potentially 90+), which bloats the prompt and slows the LLM.

## Contact

For MCP tokens, access, or questions: **vinay.nagar@instacart.com**
