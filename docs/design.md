# Botyard — Project Overview & Design

## What is Botyard?

Botyard is a Slack bot that lets anyone on the team spin up custom AI-powered bots on demand, without writing code. Each bot is backed by one or more MCP servers (Atlassian, GitHub, Glean, etc.) and can answer questions across those data sources.

**Build a bot:**
```
@botyard build me a bot called cataloginterfaces using atlassian, github, glean
@botyard build me a bot called caperdemostatus using capermcp
```

**Use a bot:**
```
@botyard cataloginterfaces summarize JIRA updates from the last day
@botyard caperdemostatus show me the product and attribute coverage for UK demo store at IA: 370018
```

### Build flow
![Build flow](build-flow.png)

### Query flow
![Query flow](query-flow.png)

## Why?

Teams need quick information often spread across MCPs. Botyard lets you compose bots from existing MCP servers and query them conversationally.

## High-Level Design

```
                         Slack
                           │
                    ┌──────┴──────┐
                    │   Router    │  ← pure keyword matching, no LLM
                    └──┬──────┬──┘
                       │      │
              "build"  │      │  "<bot-name> <question>"
                       ▼      ▼
               ┌────────┐  ┌──────────┐
               │ Intent │  │ Executor │
               │ Agent  │  │  Agent   │
               └───┬────┘  └────┬─────┘
                   │            │
                   ▼            ▼
               ┌────────┐  ┌──────────────┐
               │ SQLite │  │ MCP Servers  │
               │ (configs)│ │ via Runlayer │
               └────────┘  └──────────────┘
```

### Components

| Component | What it does |
|-----------|-------------|
| **Router** | Keyword matching on the first word. Routes to build, query, or help. No LLM call. |
| **Intent Agent** | Handles bot creation. Validates requested MCPs against a catalog, generates a system prompt, saves the config. Supports multi-turn (asks clarifying questions). |
| **Executor Agent** | Handles queries. Loads bot config from DB, connects to its MCPs, wires tools into an ADK agent, runs the query. Supports follow-up questions within a session. |
| **MCP Bridge** | Wraps MCP tools as ADK tools. Passes JSON schemas directly to the LLM so it sees exact parameter names and types. |
| **MCP Catalog** | Registry of available MCP servers (`mcp_catalog.json`). Each entry defines URL, auth method, and an optional tool filter. |
| **SQLite Store** | Persists bot configs (name, MCPs, system prompt, tool filters). |

### Key Design Decisions

**No LLM for routing.** The router uses simple keyword matching (`build...` → build flow, first word → bot name lookup). This keeps routing instant and deterministic.

**Tool filtering.** MCP servers expose many tools (Atlassian has 28, GitHub has 66). Sending all of them bloats the prompt and slows inference. Each MCP in the catalog defines a `tool_filter` — a whitelist of the most useful tools. This keeps the total around ~20.

**MCP hints.** Some tools need setup steps the LLM wouldn't know about. For example, every Atlassian tool call requires a `cloudId` obtained from a discovery endpoint. These hints are injected into the system prompt when the relevant MCP is connected.

**Schema passthrough.** The MCP-to-ADK bridge passes each tool's JSON Schema directly to the LLM's function declaration. This means the LLM sees real parameter names, types, and descriptions — not just a `**kwargs` signature.

**Session persistence.** Both build and query flows keep sessions in memory (runner + MCP connections) with a 10-minute TTL, so follow-up messages reuse the same context.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| LLM | Claude Sonnet 4 via LiteLLM |
| Agent framework | Google ADK (Agent Development Kit) |
| MCP connections | MCP SDK (`streamablehttp_client`) + Runlayer OAuth |
| Slack integration | Bolt for Python (Socket Mode) |
| Storage | SQLite via aiosqlite |
| Auth | Runlayer OAuth tokens, resolved from Claude Code credentials |

## MCP Servers Available

| MCP | Tools exposed | What it provides |
|-----|--------------|-----------------|
| **Atlassian** | 8 (of 28) | Jira search/read, Confluence search/read |
| **GitHub** | 9 (of 66) | PR search/read, issue search/read, code search, file contents |
| **Glean** | 3 (of 3) | Enterprise search across all indexed sources |

## How to Try It

There's a running instance of `@botyard` in Slack. DM the bot or mention it in a channel:

```
@botyard help
@botyard cataloginterfaces what PRs were merged this week?
```

Contact **vinay.nagar@instacart.com** for access and MCP tokens.

## Future Plans

- **Scheduling** — e.g., "provide a summary of my team's work at 9am every day"
- **Auto-discovery of MCP tools** — automatically detect and register available tools from connected MCPs
- **Stretch: Auto MCP tool building** — dynamically build new MCP tools based on user intents

## Code

Source: [`pocs/botyard/`](https://github.com/instacart/catalog-team/tree/master/pocs/botyard) in the catalog-team repo.
