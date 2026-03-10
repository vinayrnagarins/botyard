# Botyard Design Document

**Date**: 2026-03-10
**Status**: Approved

## Overview

Botyard is a Slack bot that enables users to create custom agentic workflows ("bots") on demand via natural language. Users describe what MCPs and capabilities they need, and Botyard builds the backend routing and agent configuration. Created bots are invoked via keyword routing in Slack.

## Architecture

**Framework**: Google Agent Development Kit (ADK) with multi-agent coordinator pattern.
**Slack**: slack-bolt with Socket Mode (reusing existing slack-bot setup).
**Storage**: SQLite for bot configs.
**LLM**: Configurable — supports Gemini (native ADK) and Claude (via LiteLlm). Default set via env var, overridable per bot.

### Core Components

1. **Slack Layer** (`bot.py`) — slack-bolt app handling `app_mention` events. Parses messages and delegates to the router.

2. **Router** (`agents/router.py`) — Pure Python keyword extraction. Routes "build" commands to the Intent Agent and keyword queries to the Execution Agent.

3. **Intent Agent** (`agents/intent/agent.py`) — ADK LlmAgent that understands bot-building requests. Parses MCP requirements, validates against the catalog, recommends additional MCPs, generates a system prompt, and saves the bot config after user confirmation.

4. **Execution Agent** (`agents/executor/agent.py`) — Dynamically constructed ADK LlmAgent per request. Wired to the bot's configured MCPs via McpToolset. Ephemeral — created per query, torn down after.

5. **MCP Catalog** (`config/mcp_catalog.json`) — Pre-registered MCP servers with connection params. Fallback: ask user for details if MCP name not found.

6. **Storage** (`storage/`) — SQLite with a single `bots` table. Pydantic models for validation.

### Data Flow

```
Slack @mention
    -> bot.py (slack-bolt)
    -> router.route(text)
    |-- "build" -> IntentAgent.run()
    |       -> lookup_mcp_catalog()
    |       -> recommend_mcps()
    |       -> [user confirms in thread]
    |       -> save_bot_config()
    |       -> reply: "Bot created!"
    |-- "keyword" -> load BotConfig from SQLite
            -> create_executor(config)
            -> Runner.run_async(query)
            -> stream progress to Slack thread
            -> post final response
```

## Project Structure

```
botyard/
  pyproject.toml
  bot.py                    # Slack bot entry point
  config/
    mcp_catalog.json        # Pre-registered MCP servers
    settings.py             # App settings
  storage/
    db.py                   # SQLite wrapper
    models.py               # Pydantic models (BotConfig, McpConfig)
  agents/
    router.py               # Keyword routing (no LLM)
    intent/
      agent.py              # Intent understanding agent
      tools.py              # Tools: lookup_mcp_catalog, recommend_mcps, save_bot_config
    executor/
      agent.py              # Dynamic agent factory
      runner.py             # ADK Runner wrapper, Slack progress streaming
  tests/
```

## Key Design Decisions

### Keyword Routing (Not LLM Routing)
The router uses simple first-word extraction, not LLM classification. This is fast, deterministic, and sufficient for the MVP. The "build" keyword is reserved.

### Ephemeral Execution Agents
Agents are created per-request and destroyed after. No session persistence. MCP connections are established and torn down each time. This matches the MVP's "no conversation context" requirement and avoids connection management complexity.

### Intent Agent Confirmation Flow
The Intent Agent proposes a bot config and asks the user to confirm. For MVP, this is a two-message flow: the user's build request triggers a proposal, and the user's reply (in-thread) triggers the save. The agent is stateless — the confirmation context is passed in the system prompt.

### MCP Catalog with Fallback
Known MCPs are pre-registered. Unknown MCP names trigger a prompt asking the user for connection details. This balances convenience with flexibility.

### Slack UX
- All responses in threads (reduces channel noise)
- Progress updates while agent is working
- Error messages are user-friendly, not stack traces

## Bot Config Model

```python
class McpConfig(BaseModel):
    name: str
    display_name: str
    transport: Literal["stdio", "http"]
    command: str | None = None
    args: list[str] | None = None
    url: str | None = None
    headers: dict[str, str] | None = None
    env_vars: list[str] | None = None

class BotConfig(BaseModel):
    name: str                       # keyword for routing
    display_name: str
    description: str
    mcps: list[McpConfig]
    system_prompt: str              # generated instruction for executor
    context: dict[str, str]         # e.g., {"jira_component": "Catalog Interfaces"}
    model: str | None = None        # override default model
    created_by: str                 # Slack user ID
    created_at: datetime
```

## MCP Catalog Example

```json
{
  "atlassian": {
    "display_name": "Atlassian (Jira + Confluence)",
    "description": "Query Jira tickets, search Confluence docs",
    "transport": "stdio",
    "command": "npx",
    "args": ["-y", "@anthropic/atlassian-mcp-server"],
    "env_vars": ["ATLASSIAN_API_TOKEN", "ATLASSIAN_EMAIL", "ATLASSIAN_URL"],
    "capabilities": ["jira_search", "confluence_search", "ticket_management"]
  },
  "github": {
    "display_name": "GitHub",
    "description": "Query repos, PRs, issues, code search",
    "transport": "stdio",
    "command": "npx",
    "args": ["-y", "@anthropic/github-mcp-server"],
    "env_vars": ["GITHUB_TOKEN"],
    "capabilities": ["pr_search", "issue_search", "code_search"]
  },
  "blueberry": {
    "display_name": "Blueberry",
    "description": "Service investigation, deployment analysis, anomaly detection",
    "transport": "http",
    "url": "https://mcp.instacart.tools/api/v1/proxy/.../mcp",
    "capabilities": ["service_analysis", "deployment_investigation"]
  },
  "glean": {
    "display_name": "Glean",
    "description": "Search internal docs, Slack, knowledge base",
    "transport": "stdio",
    "command": "npx",
    "args": ["-y", "@anthropic/glean-mcp-server"],
    "env_vars": ["GLEAN_API_TOKEN"],
    "capabilities": ["document_search", "knowledge_search"]
  }
}
```

## Storage Schema

```sql
CREATE TABLE IF NOT EXISTS bots (
    name TEXT PRIMARY KEY,
    config JSON NOT NULL,
    created_by TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

## Error Handling

- MCP connection failure: Post user-friendly error to Slack thread
- Unknown bot keyword: Suggest `@botyard help` to list available bots
- LLM timeout/error: Post error to thread, don't crash the process
- Build validation: Validate bot name uniqueness and MCP name validity before saving

## Dependencies

- slack-bolt (Slack integration)
- google-adk (Agent framework)
- google-genai (Gemini models)
- litellm (Multi-model support)
- pydantic (Data validation)
- aiosqlite (Async SQLite)

## Future Considerations (Not MVP)

- Conversation context / session persistence
- Bot editing and deletion via Slack
- Per-user MCP credentials
- Rate limiting
- Admin controls (who can build bots)
- Proactive bot triggers (scheduled queries)
