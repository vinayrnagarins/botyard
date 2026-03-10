# Botyard Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a Slack bot that lets users create custom agentic workflows backed by MCPs, using Google ADK for agent orchestration and the raw MCP SDK for Runlayer-authenticated connections.

**Architecture:** Slack (slack-bolt) → Router (keyword extraction) → ADK Agents (Intent for building bots, Executor for running queries). MCP connections via raw MCP SDK with Runlayer OAuth, bridged into ADK as FunctionTools. Bot configs persisted in SQLite.

**Tech Stack:** Python 3.12, uv, slack-bolt, google-adk, mcp SDK, aiosqlite, pydantic, python-dotenv

**Reference files:**
- Design doc: `docs/plans/2026-03-10-botyard-design.md`
- Runlayer experiments: `/Users/vinaynagar/projects/runlayer-experiments/test_atlassian_mcp.py`
- Existing slack bot: `/Users/vinaynagar/projects/slack-bot/bot.py`

---

### Task 1: Project Scaffolding

**Files:**
- Create: `pyproject.toml`
- Create: `.gitignore`
- Create: `.env.example`
- Create: `config/__init__.py`
- Create: `config/settings.py`
- Create: `storage/__init__.py`
- Create: `mcp_client/__init__.py`
- Create: `agents/__init__.py`
- Create: `agents/intent/__init__.py`
- Create: `agents/executor/__init__.py`
- Create: `tests/__init__.py`

**Step 1: Create pyproject.toml**

```toml
[project]
name = "botyard"
version = "0.1.0"
description = "Slack bot that builds agentic workflows backed by MCPs"
readme = "README.md"
requires-python = ">=3.12"
dependencies = [
    "slack-bolt>=1.27.0",
    "google-adk>=1.0.0",
    "mcp>=1.6.0",
    "anthropic>=0.45.0",
    "litellm>=1.0.0",
    "pydantic>=2.0.0",
    "aiosqlite>=0.20.0",
    "python-dotenv>=1.0.0",
    "httpx>=0.28.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "pytest-asyncio>=0.23.0",
]

[[tool.uv.index]]
url = "https://pypi.org/simple/"
default = true
```

**Step 2: Create .gitignore**

```
.venv/
__pycache__/
*.pyc
.env
.mcp_tokens.json
*.db
.pytest_cache/
```

**Step 3: Create .env.example**

```env
# Slack tokens (from existing slack-bot setup)
SLACK_BOT_TOKEN=xoxb-...
SLACK_APP_TOKEN=xapp-...

# LLM configuration
DEFAULT_MODEL=gemini-2.0-flash
# ANTHROPIC_API_KEY=  # Optional: set if using Claude models

# Runlayer token (optional — falls back to Claude Code credentials or OAuth flow)
# RUNLAYER_TOKEN=

# Glean token (optional — falls back to Claude Code credentials or OAuth flow)
# GLEAN_TOKEN=
```

**Step 4: Create config/settings.py**

```python
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).parent.parent
DB_PATH = PROJECT_ROOT / "botyard.db"
MCP_CATALOG_PATH = PROJECT_ROOT / "config" / "mcp_catalog.json"
TOKEN_STORAGE_PATH = PROJECT_ROOT / ".mcp_tokens.json"

DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "gemini-2.0-flash")
SLACK_BOT_TOKEN = os.environ["SLACK_BOT_TOKEN"]
SLACK_APP_TOKEN = os.environ["SLACK_APP_TOKEN"]

OAUTH_CALLBACK_PORT = int(os.getenv("OAUTH_CALLBACK_PORT", "8765"))
```

**Step 5: Create all `__init__.py` files (empty)**

**Step 6: Run `uv sync` to install dependencies**

Run: `cd /Users/vinaynagar/projects/botyard && uv sync`
Expected: Dependencies install successfully.

**Step 7: Commit**

```bash
git add pyproject.toml .gitignore .env.example config/ storage/ mcp_client/ agents/ tests/
git commit -m "feat: project scaffolding with dependencies and config"
```

---

### Task 2: Pydantic Models

**Files:**
- Create: `storage/models.py`
- Create: `tests/test_models.py`

**Step 1: Write the failing test**

```python
# tests/test_models.py
from datetime import datetime, timezone

from storage.models import BotConfig, McpConfig


def test_mcp_config_http():
    mcp = McpConfig(
        name="atlassian",
        display_name="Atlassian",
        transport="http",
        url="https://mcp.instacart.tools/api/v1/proxy/abc/mcp",
        auth="runlayer_oauth",
        capabilities=["jira_search"],
    )
    assert mcp.name == "atlassian"
    assert mcp.transport == "http"
    assert mcp.url is not None


def test_mcp_config_stdio():
    mcp = McpConfig(
        name="filesystem",
        display_name="Filesystem",
        transport="stdio",
        command="npx",
        args=["-y", "@modelcontextprotocol/server-filesystem", "/tmp"],
        capabilities=["file_read"],
    )
    assert mcp.transport == "stdio"
    assert mcp.command == "npx"


def test_bot_config():
    mcp = McpConfig(
        name="atlassian",
        display_name="Atlassian",
        transport="http",
        url="https://example.com/mcp",
        auth="runlayer_oauth",
        capabilities=["jira_search"],
    )
    bot = BotConfig(
        name="cataloginterfaces",
        display_name="Catalog Interfaces Bot",
        description="Track work for the Catalog Interfaces team",
        mcps=[mcp],
        system_prompt="You help track work for the Catalog Interfaces team.",
        context={"jira_component": "Catalog Interfaces"},
        created_by="U12345",
        created_at=datetime.now(timezone.utc),
    )
    assert bot.name == "cataloginterfaces"
    assert len(bot.mcps) == 1
    assert bot.model is None  # defaults to None


def test_bot_config_serialization():
    mcp = McpConfig(
        name="atlassian",
        display_name="Atlassian",
        transport="http",
        url="https://example.com/mcp",
        auth="runlayer_oauth",
        capabilities=["jira_search"],
    )
    bot = BotConfig(
        name="test",
        display_name="Test Bot",
        description="A test bot",
        mcps=[mcp],
        system_prompt="You are a test bot.",
        context={},
        created_by="U12345",
        created_at=datetime.now(timezone.utc),
    )
    # Round-trip through JSON
    json_str = bot.model_dump_json()
    restored = BotConfig.model_validate_json(json_str)
    assert restored.name == bot.name
    assert restored.mcps[0].name == "atlassian"
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/vinaynagar/projects/botyard && uv run pytest tests/test_models.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'storage.models'`

**Step 3: Write minimal implementation**

```python
# storage/models.py
from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class McpConfig(BaseModel):
    name: str
    display_name: str
    transport: Literal["stdio", "http"]
    # stdio fields
    command: str | None = None
    args: list[str] | None = None
    # http fields
    url: str | None = None
    headers: dict[str, str] | None = None
    auth: str | None = None  # e.g., "runlayer_oauth", "glean_oauth", "bearer"
    # common
    env_vars: list[str] | None = None
    capabilities: list[str] | None = None


class BotConfig(BaseModel):
    name: str
    display_name: str
    description: str
    mcps: list[McpConfig]
    system_prompt: str
    context: dict[str, str]
    model: str | None = None
    created_by: str
    created_at: datetime
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/vinaynagar/projects/botyard && uv run pytest tests/test_models.py -v`
Expected: All 4 tests PASS.

**Step 5: Commit**

```bash
git add storage/models.py tests/test_models.py
git commit -m "feat: add Pydantic models for BotConfig and McpConfig"
```

---

### Task 3: SQLite Storage Layer

**Files:**
- Create: `storage/db.py`
- Create: `tests/test_db.py`

**Step 1: Write the failing test**

```python
# tests/test_db.py
import asyncio
from datetime import datetime, timezone
from pathlib import Path

import pytest
import pytest_asyncio

from storage.db import BotStore
from storage.models import BotConfig, McpConfig


@pytest.fixture
def tmp_db(tmp_path):
    return tmp_path / "test.db"


@pytest.fixture
def sample_bot():
    return BotConfig(
        name="cataloginterfaces",
        display_name="Catalog Interfaces Bot",
        description="Track work for the Catalog Interfaces team",
        mcps=[
            McpConfig(
                name="atlassian",
                display_name="Atlassian",
                transport="http",
                url="https://example.com/mcp",
                auth="runlayer_oauth",
                capabilities=["jira_search"],
            )
        ],
        system_prompt="You help track work.",
        context={"jira_component": "Catalog Interfaces"},
        created_by="U12345",
        created_at=datetime.now(timezone.utc),
    )


@pytest.mark.asyncio
async def test_save_and_get(tmp_db, sample_bot):
    store = BotStore(tmp_db)
    await store.initialize()
    await store.save_bot(sample_bot)
    result = await store.get_bot("cataloginterfaces")
    assert result is not None
    assert result.name == "cataloginterfaces"
    assert result.mcps[0].name == "atlassian"


@pytest.mark.asyncio
async def test_get_nonexistent(tmp_db):
    store = BotStore(tmp_db)
    await store.initialize()
    result = await store.get_bot("nonexistent")
    assert result is None


@pytest.mark.asyncio
async def test_list_bots(tmp_db, sample_bot):
    store = BotStore(tmp_db)
    await store.initialize()
    await store.save_bot(sample_bot)
    bots = await store.list_bots()
    assert len(bots) == 1
    assert bots[0].name == "cataloginterfaces"


@pytest.mark.asyncio
async def test_delete_bot(tmp_db, sample_bot):
    store = BotStore(tmp_db)
    await store.initialize()
    await store.save_bot(sample_bot)
    deleted = await store.delete_bot("cataloginterfaces")
    assert deleted is True
    result = await store.get_bot("cataloginterfaces")
    assert result is None


@pytest.mark.asyncio
async def test_save_duplicate_raises(tmp_db, sample_bot):
    store = BotStore(tmp_db)
    await store.initialize()
    await store.save_bot(sample_bot)
    with pytest.raises(ValueError, match="already exists"):
        await store.save_bot(sample_bot)
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/vinaynagar/projects/botyard && uv run pytest tests/test_db.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'storage.db'`

**Step 3: Write minimal implementation**

```python
# storage/db.py
from pathlib import Path

import aiosqlite

from storage.models import BotConfig


class BotStore:
    def __init__(self, db_path: Path):
        self.db_path = db_path

    async def initialize(self):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS bots (
                    name TEXT PRIMARY KEY,
                    config JSON NOT NULL,
                    created_by TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            await db.commit()

    async def save_bot(self, config: BotConfig):
        async with aiosqlite.connect(self.db_path) as db:
            # Check for duplicates
            cursor = await db.execute(
                "SELECT 1 FROM bots WHERE name = ?", (config.name,)
            )
            if await cursor.fetchone():
                raise ValueError(f"Bot '{config.name}' already exists")
            await db.execute(
                "INSERT INTO bots (name, config, created_by, created_at) VALUES (?, ?, ?, ?)",
                (config.name, config.model_dump_json(), config.created_by, config.created_at.isoformat()),
            )
            await db.commit()

    async def get_bot(self, name: str) -> BotConfig | None:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("SELECT config FROM bots WHERE name = ?", (name,))
            row = await cursor.fetchone()
            if row is None:
                return None
            return BotConfig.model_validate_json(row[0])

    async def list_bots(self) -> list[BotConfig]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("SELECT config FROM bots ORDER BY created_at DESC")
            rows = await cursor.fetchall()
            return [BotConfig.model_validate_json(row[0]) for row in rows]

    async def delete_bot(self, name: str) -> bool:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("DELETE FROM bots WHERE name = ?", (name,))
            await db.commit()
            return cursor.rowcount > 0
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/vinaynagar/projects/botyard && uv run pytest tests/test_db.py -v`
Expected: All 5 tests PASS.

**Step 5: Commit**

```bash
git add storage/db.py tests/test_db.py
git commit -m "feat: add SQLite storage layer for bot configs"
```

---

### Task 4: MCP Catalog

**Files:**
- Create: `config/mcp_catalog.json`
- Create: `config/catalog.py`
- Create: `tests/test_catalog.py`

**Step 1: Write the failing test**

```python
# tests/test_catalog.py
import json
from pathlib import Path

import pytest

from config.catalog import McpCatalog


@pytest.fixture
def catalog_file(tmp_path):
    catalog = {
        "atlassian": {
            "display_name": "Atlassian (Jira + Confluence)",
            "description": "Query Jira tickets, search Confluence docs",
            "transport": "http",
            "url": "https://mcp.instacart.tools/api/v1/proxy/abc/mcp",
            "auth": "runlayer_oauth",
            "capabilities": ["jira_search", "confluence_search"],
        },
        "github": {
            "display_name": "GitHub",
            "description": "Query repos, PRs, issues",
            "transport": "http",
            "url": "https://mcp.instacart.tools/api/v1/proxy/def/mcp",
            "auth": "runlayer_oauth",
            "capabilities": ["pr_search", "issue_search"],
        },
    }
    path = tmp_path / "mcp_catalog.json"
    path.write_text(json.dumps(catalog))
    return path


def test_lookup_found(catalog_file):
    catalog = McpCatalog(catalog_file)
    results = catalog.lookup(["atlassian", "github"])
    assert len(results["found"]) == 2
    assert len(results["not_found"]) == 0
    assert results["found"][0].name == "atlassian"


def test_lookup_partial(catalog_file):
    catalog = McpCatalog(catalog_file)
    results = catalog.lookup(["atlassian", "unknown_mcp"])
    assert len(results["found"]) == 1
    assert results["not_found"] == ["unknown_mcp"]


def test_lookup_case_insensitive(catalog_file):
    catalog = McpCatalog(catalog_file)
    results = catalog.lookup(["Atlassian", "GITHUB"])
    assert len(results["found"]) == 2


def test_list_all(catalog_file):
    catalog = McpCatalog(catalog_file)
    all_mcps = catalog.list_all()
    assert len(all_mcps) == 2


def test_recommend(catalog_file):
    catalog = McpCatalog(catalog_file)
    recs = catalog.recommend("I want to track Jira tickets and search code")
    # Should match atlassian (jira_search) and github (code is in description)
    assert len(recs) > 0
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/vinaynagar/projects/botyard && uv run pytest tests/test_catalog.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'config.catalog'`

**Step 3: Write the catalog JSON and Python loader**

```json
// config/mcp_catalog.json
{
  "atlassian": {
    "display_name": "Atlassian (Jira + Confluence)",
    "description": "Query Jira tickets, search Confluence docs, manage tickets",
    "transport": "http",
    "url": "https://mcp.instacart.tools/api/v1/proxy/c5009ca1-5f9b-4252-be02-5c1953b21f8a/mcp",
    "auth": "runlayer_oauth",
    "capabilities": ["jira_search", "confluence_search", "ticket_management"]
  },
  "github": {
    "display_name": "GitHub",
    "description": "Query repos, PRs, issues, code search",
    "transport": "http",
    "url": "https://mcp.instacart.tools/api/v1/proxy/GITHUB_PROXY_ID/mcp",
    "auth": "runlayer_oauth",
    "capabilities": ["pr_search", "issue_search", "code_search"]
  },
  "blueberry": {
    "display_name": "Blueberry",
    "description": "Service investigation, deployment analysis, anomaly detection, sentry analysis",
    "transport": "http",
    "url": "https://mcp.instacart.tools/api/v1/proxy/BLUEBERRY_PROXY_ID/mcp",
    "auth": "runlayer_oauth",
    "capabilities": ["service_analysis", "deployment_investigation", "anomaly_detection"]
  },
  "glean": {
    "display_name": "Glean",
    "description": "Search internal docs, Slack threads, knowledge base, company information",
    "transport": "http",
    "url": "https://instacart-be.glean.com/mcp/default",
    "auth": "glean_oauth",
    "capabilities": ["document_search", "knowledge_search", "slack_search"]
  }
}
```

```python
# config/catalog.py
import json
from pathlib import Path

from storage.models import McpConfig


class McpCatalog:
    def __init__(self, catalog_path: Path):
        with open(catalog_path) as f:
            self._catalog: dict = json.load(f)

    def lookup(self, names: list[str]) -> dict:
        found = []
        not_found = []
        for name in names:
            key = name.lower().strip()
            if key in self._catalog:
                entry = self._catalog[key]
                found.append(McpConfig(name=key, **entry))
            else:
                not_found.append(name)
        return {"found": found, "not_found": not_found}

    def list_all(self) -> list[McpConfig]:
        return [McpConfig(name=k, **v) for k, v in self._catalog.items()]

    def recommend(self, goal: str) -> list[McpConfig]:
        """Simple keyword matching against MCP descriptions and capabilities."""
        goal_lower = goal.lower()
        matches = []
        for key, entry in self._catalog.items():
            searchable = f"{entry.get('description', '')} {' '.join(entry.get('capabilities', []))}".lower()
            # Score by number of goal words that appear in the MCP description
            score = sum(1 for word in goal_lower.split() if word in searchable)
            if score > 0:
                matches.append((score, McpConfig(name=key, **entry)))
        matches.sort(key=lambda x: x[0], reverse=True)
        return [m[1] for m in matches]
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/vinaynagar/projects/botyard && uv run pytest tests/test_catalog.py -v`
Expected: All 5 tests PASS.

**Step 5: Commit**

```bash
git add config/mcp_catalog.json config/catalog.py tests/test_catalog.py
git commit -m "feat: add MCP catalog with lookup and recommendation"
```

---

### Task 5: MCP Client — Auth and Connection

Ported from `runlayer-experiments/test_atlassian_mcp.py`. Extracted into reusable modules.

**Files:**
- Create: `mcp_client/auth.py`
- Create: `mcp_client/connection.py`
- Create: `tests/test_mcp_client.py`

**Step 1: Write the failing test**

```python
# tests/test_mcp_client.py
import json
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

from mcp_client.auth import FileTokenStorage, resolve_runlayer_token


@pytest.fixture
def token_file(tmp_path):
    return tmp_path / "tokens.json"


def test_token_storage_empty(token_file):
    storage = FileTokenStorage(token_file)
    assert storage.get_tokens() is None
    assert storage.get_client_info() is None


def test_token_storage_roundtrip(token_file):
    storage = FileTokenStorage(token_file)
    # Simulate storing and retrieving tokens
    storage._data["tokens"] = {
        "access_token": "test-token",
        "token_type": "bearer",
    }
    storage._save()

    # Reload
    storage2 = FileTokenStorage(token_file)
    assert storage2._data["tokens"]["access_token"] == "test-token"


def test_resolve_runlayer_token_from_env():
    with patch.dict("os.environ", {"RUNLAYER_TOKEN": "env-token"}):
        token = resolve_runlayer_token()
        assert token == "env-token"


def test_resolve_runlayer_token_from_credentials(tmp_path):
    creds = {
        "mcpOAuth": {
            "key1": {
                "serverUrl": "https://mcp.instacart.tools/something",
                "accessToken": "creds-token",
            }
        }
    }
    creds_path = tmp_path / ".credentials.json"
    creds_path.write_text(json.dumps(creds))

    with patch.dict("os.environ", {}, clear=True):
        token = resolve_runlayer_token(creds_path=creds_path)
        assert token == "creds-token"


def test_resolve_runlayer_token_none(tmp_path):
    creds_path = tmp_path / "nonexistent.json"
    with patch.dict("os.environ", {}, clear=True):
        token = resolve_runlayer_token(creds_path=creds_path)
        assert token is None
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/vinaynagar/projects/botyard && uv run pytest tests/test_mcp_client.py -v`
Expected: FAIL — `ModuleNotFoundError`

**Step 3: Write auth module**

```python
# mcp_client/auth.py
"""OAuth token storage and credential resolution for Runlayer MCP connections.

Ported from runlayer-experiments/test_atlassian_mcp.py.
"""
import json
import os
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from threading import Thread
from urllib.parse import urlparse, parse_qs


class FileTokenStorage:
    """Store MCP OAuth tokens in a local JSON file."""

    def __init__(self, path: Path):
        self.path = path
        self._data = self._load()

    def _load(self) -> dict:
        if self.path.exists():
            try:
                return json.loads(self.path.read_text())
            except json.JSONDecodeError:
                return {}
        return {}

    def _save(self):
        self.path.write_text(json.dumps(self._data, indent=2, default=str))

    def get_tokens(self):
        from mcp.shared.auth import OAuthToken
        tokens_data = self._data.get("tokens")
        if tokens_data:
            return OAuthToken(**tokens_data)
        return None

    def set_tokens(self, tokens):
        self._data["tokens"] = tokens.model_dump()
        self._save()

    def get_client_info(self):
        from mcp.shared.auth import OAuthClientInformationFull
        client_data = self._data.get("client_info")
        if client_data:
            return OAuthClientInformationFull(**client_data)
        return None

    def set_client_info(self, client_info):
        self._data["client_info"] = client_info.model_dump()
        self._save()


def resolve_runlayer_token(creds_path: Path | None = None) -> str | None:
    """Resolve a Runlayer bearer token from env var or Claude Code credentials."""
    token = os.getenv("RUNLAYER_TOKEN")
    if token:
        return token

    if creds_path is None:
        creds_path = Path.home() / ".claude" / ".credentials.json"

    if creds_path.exists():
        try:
            creds = json.loads(creds_path.read_text())
            mcp_oauth = creds.get("mcpOAuth", {})
            for _key, value in mcp_oauth.items():
                server_url = value.get("serverUrl", "")
                if "mcp.instacart.tools" in server_url:
                    access_token = value.get("accessToken", "")
                    if access_token:
                        return access_token
        except (json.JSONDecodeError, KeyError):
            pass

    return None


def resolve_glean_token(creds_path: Path | None = None) -> str | None:
    """Resolve a Glean bearer token from env var or Claude Code credentials."""
    token = os.getenv("GLEAN_TOKEN")
    if token:
        return token

    if creds_path is None:
        creds_path = Path.home() / ".claude" / ".credentials.json"

    if creds_path.exists():
        try:
            creds = json.loads(creds_path.read_text())
            mcp_oauth = creds.get("mcpOAuth", {})
            for _key, value in mcp_oauth.items():
                server_url = value.get("serverUrl", "")
                if "glean.com" in server_url:
                    access_token = value.get("accessToken", "")
                    if access_token:
                        return access_token
        except (json.JSONDecodeError, KeyError):
            pass

    return None


class _OAuthCallbackHandler(BaseHTTPRequestHandler):
    """HTTP handler to receive OAuth callback with auth code."""
    auth_code = None
    state = None

    def do_GET(self):
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)
        _OAuthCallbackHandler.auth_code = params.get("code", [None])[0]
        _OAuthCallbackHandler.state = params.get("state", [None])[0]
        self.send_response(200)
        self.send_header("Content-type", "text/html")
        self.end_headers()
        self.wfile.write(b"<html><body><h2>Authentication successful!</h2>"
                         b"<p>You can close this tab.</p></body></html>")

    def log_message(self, format, *args):
        pass


def create_oauth_provider(server_url: str, token_storage_path: Path, callback_port: int = 8765):
    """Create an MCP OAuthClientProvider for browser-based OAuth flow."""
    from mcp.client.auth import OAuthClientProvider
    from mcp.shared.auth import OAuthClientMetadata

    storage = FileTokenStorage(token_storage_path)

    client_metadata = OAuthClientMetadata(
        redirect_uris=[f"http://localhost:{callback_port}/callback"],
        client_name="Botyard MCP Client",
        grant_types=["authorization_code", "refresh_token"],
        response_types=["code"],
        token_endpoint_auth_method="none",
    )

    async def redirect_handler(authorization_url: str) -> None:
        webbrowser.open(authorization_url)

    async def callback_handler() -> tuple[str, str | None]:
        server = HTTPServer(("localhost", callback_port), _OAuthCallbackHandler)
        thread = Thread(target=server.handle_request, daemon=True)
        thread.start()
        thread.join(timeout=300)
        server.server_close()
        code = _OAuthCallbackHandler.auth_code
        state = _OAuthCallbackHandler.state
        if not code:
            raise RuntimeError("No auth code received from OAuth callback")
        return code, state

    return OAuthClientProvider(
        server_url=server_url,
        client_metadata=client_metadata,
        storage=storage,
        redirect_handler=redirect_handler,
        callback_handler=callback_handler,
    )
```

**Step 4: Write connection module**

```python
# mcp_client/connection.py
"""MCP connection manager — connects to Runlayer HTTP or stdio MCP servers."""
import logging
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from mcp_client.auth import resolve_runlayer_token, resolve_glean_token, create_oauth_provider
from storage.models import McpConfig

logger = logging.getLogger(__name__)


@asynccontextmanager
async def connect_mcp(mcp_config: McpConfig, token_storage_path: Path):
    """Open an MCP session for the given config. Yields a ClientSession."""
    if mcp_config.transport == "http":
        yield_session = _connect_http(mcp_config, token_storage_path)
    elif mcp_config.transport == "stdio":
        yield_session = _connect_stdio(mcp_config)
    else:
        raise ValueError(f"Unknown transport: {mcp_config.transport}")

    async with yield_session as session:
        yield session


@asynccontextmanager
async def _connect_http(mcp_config: McpConfig, token_storage_path: Path):
    """Connect to an HTTP MCP server (Runlayer or Glean)."""
    url = mcp_config.url
    if not url:
        raise ValueError(f"MCP '{mcp_config.name}' has transport=http but no url")

    connect_kwargs = {
        "url": url,
        "timeout": timedelta(seconds=30),
        "sse_read_timeout": timedelta(seconds=120),
    }

    # Resolve auth
    token = None
    if mcp_config.auth == "runlayer_oauth":
        token = resolve_runlayer_token()
    elif mcp_config.auth == "glean_oauth":
        token = resolve_glean_token()

    if token:
        connect_kwargs["headers"] = {"Authorization": f"Bearer {token}"}
    else:
        # Fall back to OAuth browser flow
        connect_kwargs["auth"] = create_oauth_provider(
            server_url=url,
            token_storage_path=token_storage_path,
        )

    async with streamablehttp_client(**connect_kwargs) as (read_stream, write_stream, _):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            logger.info(f"Connected to MCP: {mcp_config.name} at {url}")
            yield session


@asynccontextmanager
async def _connect_stdio(mcp_config: McpConfig):
    """Connect to a stdio MCP server (local process)."""
    from mcp.client.stdio import stdio_client, StdioServerParameters

    if not mcp_config.command:
        raise ValueError(f"MCP '{mcp_config.name}' has transport=stdio but no command")

    server_params = StdioServerParameters(
        command=mcp_config.command,
        args=mcp_config.args or [],
    )

    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            logger.info(f"Connected to MCP: {mcp_config.name} via stdio")
            yield session
```

**Step 5: Run tests to verify they pass**

Run: `cd /Users/vinaynagar/projects/botyard && uv run pytest tests/test_mcp_client.py -v`
Expected: All 5 tests PASS.

**Step 6: Commit**

```bash
git add mcp_client/auth.py mcp_client/connection.py tests/test_mcp_client.py
git commit -m "feat: add MCP client with Runlayer OAuth and connection manager"
```

---

### Task 6: MCP-to-ADK Bridge

**Files:**
- Create: `mcp_client/bridge.py`
- Create: `tests/test_bridge.py`

**Step 1: Write the failing test**

```python
# tests/test_bridge.py
import pytest
from unittest.mock import AsyncMock, MagicMock

from mcp_client.bridge import mcp_session_to_adk_tools


@pytest.fixture
def mock_mcp_session():
    session = AsyncMock()
    # Simulate list_tools response
    tool1 = MagicMock()
    tool1.name = "jira_search"
    tool1.description = "Search Jira with JQL"
    tool1.inputSchema = {
        "type": "object",
        "properties": {
            "jql": {"type": "string", "description": "JQL query"},
        },
        "required": ["jql"],
    }

    tool2 = MagicMock()
    tool2.name = "get_issue"
    tool2.description = "Get a Jira issue by key"
    tool2.inputSchema = {
        "type": "object",
        "properties": {
            "issue_key": {"type": "string"},
        },
        "required": ["issue_key"],
    }

    list_result = MagicMock()
    list_result.tools = [tool1, tool2]
    session.list_tools = AsyncMock(return_value=list_result)

    # Simulate call_tool response
    call_result = MagicMock()
    text_content = MagicMock()
    text_content.text = '{"results": [{"key": "CAT-123"}]}'
    call_result.content = [text_content]
    session.call_tool = AsyncMock(return_value=call_result)

    return session


@pytest.mark.asyncio
async def test_bridge_discovers_tools(mock_mcp_session):
    tools = await mcp_session_to_adk_tools(mock_mcp_session, prefix="atlassian")
    assert len(tools) == 2
    # Tools should be ADK FunctionTools
    assert tools[0].name == "atlassian__jira_search"
    assert tools[1].name == "atlassian__get_issue"


@pytest.mark.asyncio
async def test_bridge_tool_execution(mock_mcp_session):
    tools = await mcp_session_to_adk_tools(mock_mcp_session, prefix="atlassian")
    # Call the first tool
    result = await tools[0].run_async(args={"jql": "project = CAT"}, tool_context=None)
    mock_mcp_session.call_tool.assert_called_once_with("jira_search", {"jql": "project = CAT"})
    assert "CAT-123" in str(result)
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/vinaynagar/projects/botyard && uv run pytest tests/test_bridge.py -v`
Expected: FAIL

**Step 3: Write the bridge**

```python
# mcp_client/bridge.py
"""Bridge MCP tools into ADK-compatible FunctionTools."""
import json
from typing import Any

from google.adk.tools import FunctionTool
from mcp import ClientSession


async def mcp_session_to_adk_tools(
    session: ClientSession,
    prefix: str = "",
) -> list[FunctionTool]:
    """Discover MCP tools and wrap each as an ADK FunctionTool.

    Args:
        session: An initialized MCP ClientSession.
        prefix: Optional prefix for tool names (e.g., "atlassian" -> "atlassian__jira_search").

    Returns:
        List of ADK FunctionTools that proxy calls to the MCP session.
    """
    tools_result = await session.list_tools()
    adk_tools = []

    for mcp_tool in tools_result.tools:
        tool_name = f"{prefix}__{mcp_tool.name}" if prefix else mcp_tool.name
        adk_tool = _create_bridge_tool(
            session=session,
            mcp_tool_name=mcp_tool.name,
            adk_tool_name=tool_name,
            description=mcp_tool.description or f"MCP tool: {mcp_tool.name}",
            input_schema=mcp_tool.inputSchema,
        )
        adk_tools.append(adk_tool)

    return adk_tools


def _create_bridge_tool(
    session: ClientSession,
    mcp_tool_name: str,
    adk_tool_name: str,
    description: str,
    input_schema: dict,
) -> FunctionTool:
    """Create a single ADK FunctionTool that proxies to an MCP tool."""

    async def call_mcp_tool(**kwargs) -> dict:
        result = await session.call_tool(mcp_tool_name, kwargs)
        # Extract text from MCP response
        parts = []
        for item in result.content:
            if hasattr(item, "text"):
                parts.append(item.text)
            else:
                parts.append(str(item))
        return {"result": "\n".join(parts)}

    # Set function metadata for ADK
    call_mcp_tool.__name__ = adk_tool_name
    call_mcp_tool.__doc__ = description

    return FunctionTool(call_mcp_tool)
```

**Note:** The exact ADK `FunctionTool` API may need adjustment based on the installed version. The key pattern is wrapping `session.call_tool()` in a callable that ADK can invoke. If `FunctionTool` doesn't accept an async function directly, we may need to use `google.adk.tools.function_tool.FunctionTool` with the appropriate wrapper. Verify during implementation.

**Step 4: Run test to verify it passes**

Run: `cd /Users/vinaynagar/projects/botyard && uv run pytest tests/test_bridge.py -v`
Expected: All 2 tests PASS.

**Step 5: Commit**

```bash
git add mcp_client/bridge.py tests/test_bridge.py
git commit -m "feat: add MCP-to-ADK bridge for wrapping MCP tools as FunctionTools"
```

---

### Task 7: Router

**Files:**
- Create: `agents/router.py`
- Create: `tests/test_router.py`

**Step 1: Write the failing test**

```python
# tests/test_router.py
from agents.router import route


def test_route_build():
    result = route("build me a bot called foo using Atlassian MCP")
    assert result["type"] == "build"
    assert "build me a bot" in result["text"]


def test_route_query():
    result = route("cataloginterfaces summarize the updates from last 2 days")
    assert result["type"] == "query"
    assert result["keyword"] == "cataloginterfaces"
    assert "summarize the updates" in result["query"]


def test_route_help():
    result = route("help")
    assert result["type"] == "help"


def test_route_empty():
    result = route("")
    assert result["type"] == "help"


def test_route_strips_bot_mention():
    result = route("<@U12345> cataloginterfaces what's new")
    assert result["type"] == "query"
    assert result["keyword"] == "cataloginterfaces"


def test_route_build_variations():
    for text in ["build a bot", "Build me a bot", "BUILD a new bot"]:
        result = route(text)
        assert result["type"] == "build", f"Failed for: {text}"
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/vinaynagar/projects/botyard && uv run pytest tests/test_router.py -v`
Expected: FAIL

**Step 3: Write implementation**

```python
# agents/router.py
"""Keyword-based message router. No LLM — pure Python string matching."""
import re


def route(text: str) -> dict:
    """Route a Slack message to the appropriate handler.

    Returns a dict with:
      {"type": "build", "text": str} — for bot creation requests
      {"type": "query", "keyword": str, "query": str} — for bot queries
      {"type": "help"} — for help or empty messages
    """
    # Strip bot mention (e.g., <@U12345>)
    cleaned = re.sub(r"<@\w+>\s*", "", text).strip()

    if not cleaned:
        return {"type": "help"}

    # Check for build command
    if cleaned.lower().startswith("build"):
        return {"type": "build", "text": cleaned}

    # Check for help
    if cleaned.lower() in ("help", "list", "list bots"):
        return {"type": "help"}

    # Extract keyword (first word) and query (rest)
    parts = cleaned.split(None, 1)
    keyword = parts[0].lower()
    query = parts[1] if len(parts) > 1 else ""

    return {"type": "query", "keyword": keyword, "query": query}
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/vinaynagar/projects/botyard && uv run pytest tests/test_router.py -v`
Expected: All 6 tests PASS.

**Step 5: Commit**

```bash
git add agents/router.py tests/test_router.py
git commit -m "feat: add keyword-based message router"
```

---

### Task 8: Intent Agent (Bot Builder)

**Files:**
- Create: `agents/intent/tools.py`
- Create: `agents/intent/agent.py`
- Create: `tests/test_intent_agent.py`

**Step 1: Write the failing test**

```python
# tests/test_intent_agent.py
import json
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from agents.intent.tools import lookup_mcp_catalog, save_bot_config
from storage.db import BotStore


@pytest.fixture
def catalog_file(tmp_path):
    catalog = {
        "atlassian": {
            "display_name": "Atlassian",
            "description": "Jira and Confluence",
            "transport": "http",
            "url": "https://example.com/mcp",
            "auth": "runlayer_oauth",
            "capabilities": ["jira_search"],
        },
        "github": {
            "display_name": "GitHub",
            "description": "Repos and PRs",
            "transport": "http",
            "url": "https://example.com/mcp2",
            "auth": "runlayer_oauth",
            "capabilities": ["pr_search"],
        },
    }
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(catalog))
    return path


@pytest.fixture
def tmp_db(tmp_path):
    return tmp_path / "test.db"


def test_lookup_mcp_catalog(catalog_file):
    result = lookup_mcp_catalog(
        names=["atlassian", "github", "unknown"],
        catalog_path=str(catalog_file),
    )
    assert len(result["found"]) == 2
    assert result["not_found"] == ["unknown"]


@pytest.mark.asyncio
async def test_save_bot_config(tmp_db):
    store = BotStore(tmp_db)
    await store.initialize()

    result = await save_bot_config(
        name="testbot",
        display_name="Test Bot",
        description="A test bot",
        mcp_names=["atlassian"],
        mcp_configs_json='[{"name":"atlassian","display_name":"Atlassian","transport":"http","url":"https://example.com","auth":"runlayer_oauth"}]',
        system_prompt="You are a test bot.",
        context_json='{"team": "test"}',
        created_by="U12345",
        db_path=str(tmp_db),
    )
    assert "success" in result.lower() or "created" in result.lower()

    # Verify it was saved
    bot = await store.get_bot("testbot")
    assert bot is not None
    assert bot.name == "testbot"
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/vinaynagar/projects/botyard && uv run pytest tests/test_intent_agent.py -v`
Expected: FAIL

**Step 3: Write intent tools**

```python
# agents/intent/tools.py
"""Tools available to the Intent Agent for building bots."""
import json
from datetime import datetime, timezone
from pathlib import Path

from config.catalog import McpCatalog
from storage.db import BotStore
from storage.models import BotConfig, McpConfig


def lookup_mcp_catalog(names: list[str], catalog_path: str) -> dict:
    """Look up MCP servers by name in the catalog.

    Args:
        names: List of MCP names to look up (e.g., ["atlassian", "github"]).
        catalog_path: Path to the MCP catalog JSON file.

    Returns:
        Dict with "found" (list of MCP details) and "not_found" (list of names).
    """
    catalog = McpCatalog(Path(catalog_path))
    result = catalog.lookup(names)
    return {
        "found": [
            {"name": m.name, "display_name": m.display_name, "description": m.transport}
            for m in result["found"]
        ],
        "not_found": result["not_found"],
    }


def recommend_mcps(goal: str, catalog_path: str) -> list[dict]:
    """Recommend MCPs based on the user's goal description.

    Args:
        goal: Description of what the user wants to accomplish.
        catalog_path: Path to the MCP catalog JSON file.

    Returns:
        List of recommended MCPs with their details.
    """
    catalog = McpCatalog(Path(catalog_path))
    recs = catalog.recommend(goal)
    return [
        {"name": m.name, "display_name": m.display_name, "description": m.transport}
        for m in recs
    ]


async def save_bot_config(
    name: str,
    display_name: str,
    description: str,
    mcp_names: list[str],
    mcp_configs_json: str,
    system_prompt: str,
    context_json: str,
    created_by: str,
    db_path: str,
) -> str:
    """Save a new bot configuration to the database.

    Args:
        name: Bot keyword name (lowercase, no spaces).
        display_name: Human-readable name.
        description: What the bot does.
        mcp_names: List of MCP names this bot uses.
        mcp_configs_json: JSON string of McpConfig list.
        system_prompt: The system instruction for the execution agent.
        context_json: JSON string of context dict (e.g., {"jira_component": "..."}).
        created_by: Slack user ID.
        db_path: Path to the SQLite database.

    Returns:
        Success or error message.
    """
    try:
        mcps = [McpConfig(**m) for m in json.loads(mcp_configs_json)]
        context = json.loads(context_json)

        config = BotConfig(
            name=name.lower().strip(),
            display_name=display_name,
            description=description,
            mcps=mcps,
            system_prompt=system_prompt,
            context=context,
            created_by=created_by,
            created_at=datetime.now(timezone.utc),
        )

        store = BotStore(Path(db_path))
        await store.initialize()
        await store.save_bot(config)
        return f"Successfully created bot '{name}'."
    except ValueError as e:
        return f"Error: {e}"
    except Exception as e:
        return f"Error saving bot: {e}"
```

**Step 4: Write intent agent**

```python
# agents/intent/agent.py
"""Intent Agent — understands bot-building requests and creates bot configs."""
import json
from pathlib import Path

from google.adk.agents import LlmAgent
from google.adk.tools import FunctionTool

from agents.intent.tools import lookup_mcp_catalog, recommend_mcps, save_bot_config
from config import settings


def create_intent_agent() -> LlmAgent:
    """Create the Intent Agent that handles 'build me a bot' requests."""

    # Bind catalog and db paths into the tool functions
    catalog_path = str(settings.MCP_CATALOG_PATH)
    db_path = str(settings.DB_PATH)

    def _lookup_mcps(names: list[str]) -> dict:
        """Look up MCP servers by name. Call this to check if requested MCPs exist in our catalog."""
        return lookup_mcp_catalog(names, catalog_path)

    def _recommend_mcps(goal: str) -> list[dict]:
        """Recommend additional MCPs based on user's goal. Call this to suggest MCPs the user might find useful."""
        return recommend_mcps(goal, catalog_path)

    async def _save_bot(
        name: str,
        display_name: str,
        description: str,
        mcp_configs_json: str,
        system_prompt: str,
        context_json: str,
        created_by: str,
    ) -> str:
        """Save a bot configuration. Call this ONLY after the user confirms the bot setup."""
        return await save_bot_config(
            name=name,
            display_name=display_name,
            description=description,
            mcp_names=[],
            mcp_configs_json=mcp_configs_json,
            system_prompt=system_prompt,
            context_json=context_json,
            created_by=created_by,
            db_path=db_path,
        )

    instruction = """You are the Botyard Intent Agent. Your job is to understand requests to build new bots and create their configurations.

When a user asks to build a bot:
1. Extract the bot name, requested MCPs, and the user's goal from their message.
2. Call _lookup_mcps to check which MCPs are available in the catalog.
3. Call _recommend_mcps with the user's goal to suggest additional useful MCPs.
4. Compose a clear summary for the user showing:
   - Bot name (confirm it's a valid keyword — lowercase, no spaces)
   - Found MCPs and their capabilities
   - Any MCPs that weren't found (ask for details or suggest alternatives)
   - Recommended additional MCPs with reasons
   - The system prompt you'll generate for the execution agent
   - Any context extracted (e.g., JIRA component, team name)
5. Ask the user to confirm with "yes" or request modifications.
6. When confirmed, call _save_bot with the full configuration.

Always generate a helpful, specific system prompt for the execution agent that includes the user's context (team name, JIRA component, etc.)."""

    return LlmAgent(
        name="intent_agent",
        model=settings.DEFAULT_MODEL,
        instruction=instruction,
        tools=[
            FunctionTool(_lookup_mcps),
            FunctionTool(_recommend_mcps),
            FunctionTool(_save_bot),
        ],
    )
```

**Step 5: Run test to verify it passes**

Run: `cd /Users/vinaynagar/projects/botyard && uv run pytest tests/test_intent_agent.py -v`
Expected: All tests PASS.

**Step 6: Commit**

```bash
git add agents/intent/tools.py agents/intent/agent.py tests/test_intent_agent.py
git commit -m "feat: add Intent Agent for understanding bot-building requests"
```

---

### Task 9: Execution Agent (Dynamic Agent Factory)

**Files:**
- Create: `agents/executor/agent.py`
- Create: `agents/executor/runner.py`
- Create: `tests/test_executor.py`

**Step 1: Write the failing test**

```python
# tests/test_executor.py
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone

from agents.executor.agent import create_executor
from storage.models import BotConfig, McpConfig


@pytest.fixture
def sample_bot():
    return BotConfig(
        name="testbot",
        display_name="Test Bot",
        description="A test bot",
        mcps=[
            McpConfig(
                name="atlassian",
                display_name="Atlassian",
                transport="http",
                url="https://example.com/mcp",
                auth="runlayer_oauth",
                capabilities=["jira_search"],
            ),
        ],
        system_prompt="You are a test bot that helps with Jira.",
        context={"jira_component": "Test"},
        created_by="U12345",
        created_at=datetime.now(timezone.utc),
    )


@pytest.mark.asyncio
async def test_create_executor_returns_agent(sample_bot):
    """Test that create_executor builds an ADK agent with the right config."""
    mock_session = AsyncMock()
    mock_tools_result = MagicMock()
    mock_tools_result.tools = []
    mock_session.list_tools = AsyncMock(return_value=mock_tools_result)

    with patch("agents.executor.agent.connect_mcp") as mock_connect:
        # Make connect_mcp return an async context manager yielding mock_session
        mock_cm = AsyncMock()
        mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
        mock_cm.__aexit__ = AsyncMock(return_value=False)
        mock_connect.return_value = mock_cm

        agent, sessions = await create_executor(sample_bot)
        assert agent.name == "testbot"
        assert len(sessions) == 1  # one MCP session
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/vinaynagar/projects/botyard && uv run pytest tests/test_executor.py -v`
Expected: FAIL

**Step 3: Write executor agent factory**

```python
# agents/executor/agent.py
"""Dynamic execution agent factory — builds ADK agents wired to MCP tools."""
import logging
from pathlib import Path

from google.adk.agents import LlmAgent
from mcp import ClientSession

from config import settings
from mcp_client.bridge import mcp_session_to_adk_tools
from mcp_client.connection import connect_mcp
from storage.models import BotConfig

logger = logging.getLogger(__name__)


async def create_executor(bot_config: BotConfig) -> tuple[LlmAgent, list[ClientSession]]:
    """Build an ADK agent wired to the bot's MCPs.

    Returns:
        Tuple of (LlmAgent, list of open MCP ClientSessions).
        Caller is responsible for closing sessions after the agent run.
    """
    all_tools = []
    sessions = []

    for mcp_config in bot_config.mcps:
        try:
            cm = connect_mcp(mcp_config, settings.TOKEN_STORAGE_PATH)
            session = await cm.__aenter__()
            sessions.append((cm, session))

            tools = await mcp_session_to_adk_tools(session, prefix=mcp_config.name)
            all_tools.extend(tools)
            logger.info(f"Connected {mcp_config.name}: {len(tools)} tools")
        except Exception as e:
            logger.error(f"Failed to connect MCP '{mcp_config.name}': {e}")

    model = bot_config.model or settings.DEFAULT_MODEL

    agent = LlmAgent(
        name=bot_config.name,
        model=model,
        instruction=bot_config.system_prompt,
        tools=all_tools,
    )

    return agent, [s for _, s in sessions]
```

**Step 4: Write runner**

```python
# agents/executor/runner.py
"""ADK Runner wrapper — executes agents and streams results to Slack."""
import logging
from typing import Callable

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agents.executor.agent import create_executor
from storage.models import BotConfig

logger = logging.getLogger(__name__)


async def run_query(
    bot_config: BotConfig,
    query: str,
    say: Callable,
    thread_ts: str,
):
    """Execute a query against a bot's configured MCPs.

    Args:
        bot_config: The bot configuration to use.
        query: The user's query text.
        say: Slack's say() function for posting messages.
        thread_ts: Slack thread timestamp for replies.
    """
    say(text=f"Working on it...", thread_ts=thread_ts)

    agent = None
    sessions = []
    try:
        agent, sessions = await create_executor(bot_config)

        if not agent.tools:
            say(text="No MCP tools available. Check MCP connections.", thread_ts=thread_ts)
            return

        session_service = InMemorySessionService()
        runner = Runner(
            agent=agent,
            app_name="botyard",
            session_service=session_service,
        )

        session = await session_service.create_session(
            app_name="botyard",
            user_id="slack-user",
        )

        content = types.Content(
            role="user",
            parts=[types.Part(text=query)],
        )

        final_response = ""
        async for event in runner.run_async(
            user_id="slack-user",
            session_id=session.id,
            new_message=content,
        ):
            if event.is_final_response() and event.content and event.content.parts:
                final_response = event.content.parts[0].text

        if final_response:
            say(text=final_response, thread_ts=thread_ts)
        else:
            say(text="No response generated. The query may need more context.", thread_ts=thread_ts)

    except Exception as e:
        logger.error(f"Error running query: {e}", exc_info=True)
        say(text=f"Error: {e}", thread_ts=thread_ts)
    finally:
        # Close MCP sessions
        for cm, session in sessions if sessions else []:
            try:
                await cm.__aexit__(None, None, None)
            except Exception:
                pass
```

**Step 5: Run test to verify it passes**

Run: `cd /Users/vinaynagar/projects/botyard && uv run pytest tests/test_executor.py -v`
Expected: PASS.

**Step 6: Commit**

```bash
git add agents/executor/agent.py agents/executor/runner.py tests/test_executor.py
git commit -m "feat: add dynamic execution agent factory and runner"
```

---

### Task 10: Slack Bot Integration

**Files:**
- Create: `bot.py`
- Modify: `agents/intent/agent.py` (add Slack integration helpers)

**Step 1: Write bot.py**

```python
# bot.py
"""Botyard Slack bot — main entry point."""
import asyncio
import logging

from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

from agents.router import route
from config import settings
from storage.db import BotStore

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = App(token=settings.SLACK_BOT_TOKEN)
store = BotStore(settings.DB_PATH)


@app.event("app_mention")
def handle_mention(event, say):
    """Handle @botyard mentions — the main entry point."""
    text = event.get("text", "")
    user = event.get("user", "")
    thread_ts = event.get("thread_ts") or event.get("ts")

    result = route(text)

    if result["type"] == "help":
        asyncio.get_event_loop().run_until_complete(
            _handle_help(say, thread_ts)
        )
    elif result["type"] == "build":
        asyncio.get_event_loop().run_until_complete(
            _handle_build(result["text"], user, say, thread_ts)
        )
    elif result["type"] == "query":
        asyncio.get_event_loop().run_until_complete(
            _handle_query(result["keyword"], result["query"], say, thread_ts)
        )


async def _handle_help(say, thread_ts):
    """List available bots."""
    await store.initialize()
    bots = await store.list_bots()

    if not bots:
        say(
            text="No bots created yet. Use `@botyard build me a bot called <name> using <MCPs>...` to create one.",
            thread_ts=thread_ts,
        )
        return

    lines = ["*Available bots:*"]
    for bot in bots:
        mcp_names = ", ".join(m.name for m in bot.mcps)
        lines.append(f"  `{bot.name}` — {bot.description} (MCPs: {mcp_names})")
    lines.append("\nUsage: `@botyard <bot-name> <your question>`")
    say(text="\n".join(lines), thread_ts=thread_ts)


async def _handle_build(text: str, user: str, say, thread_ts):
    """Handle bot-building requests via the Intent Agent."""
    from agents.intent.agent import create_intent_agent
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.genai import types

    say(text="Let me analyze your request...", thread_ts=thread_ts)

    agent = create_intent_agent()
    session_service = InMemorySessionService()
    runner = Runner(
        agent=agent,
        app_name="botyard",
        session_service=session_service,
    )

    session = await session_service.create_session(
        app_name="botyard",
        user_id=user,
    )

    # Include user ID in the message so the agent knows who's building
    augmented_text = f"[User: {user}] {text}"
    content = types.Content(
        role="user",
        parts=[types.Part(text=augmented_text)],
    )

    final_response = ""
    async for event in runner.run_async(
        user_id=user,
        session_id=session.id,
        new_message=content,
    ):
        if event.is_final_response() and event.content and event.content.parts:
            final_response = event.content.parts[0].text

    if final_response:
        say(text=final_response, thread_ts=thread_ts)
    else:
        say(text="I couldn't process that request. Try again with more details.", thread_ts=thread_ts)


async def _handle_query(keyword: str, query: str, say, thread_ts):
    """Handle queries to a specific bot."""
    from agents.executor.runner import run_query

    await store.initialize()
    bot_config = await store.get_bot(keyword)

    if bot_config is None:
        say(
            text=f"Unknown bot `{keyword}`. Use `@botyard help` to list available bots.",
            thread_ts=thread_ts,
        )
        return

    await run_query(bot_config, query, say, thread_ts)


if __name__ == "__main__":
    logger.info("Botyard is starting...")
    asyncio.run(store.initialize())
    handler = SocketModeHandler(app, settings.SLACK_APP_TOKEN)
    handler.start()
```

**Step 2: Manual test — run the bot locally**

Run: `cd /Users/vinaynagar/projects/botyard && uv run python bot.py`
Expected: Bot starts and connects to Slack. Test with `@botyard help` in Slack.

**Step 3: Commit**

```bash
git add bot.py
git commit -m "feat: add Slack bot entry point with routing integration"
```

---

### Task 11: Integration Test — End-to-End

**Files:**
- Create: `tests/test_integration.py`

**Step 1: Write integration test**

```python
# tests/test_integration.py
"""Integration tests for the full Botyard flow (mocked MCP connections)."""
import json
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from agents.router import route
from config.catalog import McpCatalog
from storage.db import BotStore
from storage.models import BotConfig, McpConfig


@pytest.fixture
def tmp_db(tmp_path):
    return tmp_path / "test.db"


@pytest.fixture
def catalog_file(tmp_path):
    catalog = {
        "atlassian": {
            "display_name": "Atlassian",
            "description": "Jira and Confluence",
            "transport": "http",
            "url": "https://example.com/mcp",
            "auth": "runlayer_oauth",
            "capabilities": ["jira_search", "confluence_search"],
        },
        "github": {
            "display_name": "GitHub",
            "description": "Repos, PRs, issues",
            "transport": "http",
            "url": "https://example.com/mcp2",
            "auth": "runlayer_oauth",
            "capabilities": ["pr_search"],
        },
    }
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(catalog))
    return path


@pytest.mark.asyncio
async def test_full_build_flow(tmp_db, catalog_file):
    """Test: route build request → lookup catalog → save bot → route query → load bot."""
    # 1. Route the build request
    result = route("build me a bot called testbot using atlassian, github")
    assert result["type"] == "build"

    # 2. Lookup MCPs from catalog
    catalog = McpCatalog(catalog_file)
    lookup = catalog.lookup(["atlassian", "github"])
    assert len(lookup["found"]) == 2
    assert len(lookup["not_found"]) == 0

    # 3. Save the bot config
    store = BotStore(tmp_db)
    await store.initialize()

    bot = BotConfig(
        name="testbot",
        display_name="Test Bot",
        description="A test bot for tracking work",
        mcps=lookup["found"],
        system_prompt="You help track work using Jira and GitHub.",
        context={"team": "test"},
        created_by="U12345",
        created_at=datetime.now(timezone.utc),
    )
    await store.save_bot(bot)

    # 4. Route a query to the bot
    query_result = route("testbot summarize updates from last 2 days")
    assert query_result["type"] == "query"
    assert query_result["keyword"] == "testbot"

    # 5. Load the bot config
    loaded = await store.get_bot("testbot")
    assert loaded is not None
    assert loaded.name == "testbot"
    assert len(loaded.mcps) == 2

    # 6. Verify the bot appears in list
    all_bots = await store.list_bots()
    assert len(all_bots) == 1
```

**Step 2: Run all tests**

Run: `cd /Users/vinaynagar/projects/botyard && uv run pytest tests/ -v`
Expected: All tests PASS.

**Step 3: Commit**

```bash
git add tests/test_integration.py
git commit -m "feat: add end-to-end integration test"
```

---

### Task 12: Final Wiring and Manual Test

**Step 1: Create a `.env` file from `.env.example` with your actual Slack tokens**

Copy `.env.example` to `.env` and fill in `SLACK_BOT_TOKEN` and `SLACK_APP_TOKEN` from the existing slack-bot setup.

**Step 2: Add a conftest.py for test path resolution**

```python
# tests/conftest.py
import sys
from pathlib import Path

# Add project root to Python path so imports work
sys.path.insert(0, str(Path(__file__).parent.parent))
```

**Step 3: Run the full test suite**

Run: `cd /Users/vinaynagar/projects/botyard && uv run pytest tests/ -v`
Expected: All tests PASS.

**Step 4: Start the bot and test in Slack**

Run: `cd /Users/vinaynagar/projects/botyard && uv run python bot.py`

Test in Slack:
1. `@botyard help` → should list no bots
2. `@botyard build me a bot called cataloginterfaces using atlassian, github, blueberry MCPs that I will use to query the status of my team's work. My team is identified with the JIRA component "Catalog Interfaces".`
3. Review the agent's response, confirm
4. `@botyard cataloginterfaces summarize the updates over the last 2 days from my team's tickets`

**Step 5: Final commit**

```bash
git add tests/conftest.py
git commit -m "feat: add test conftest and finalize project wiring"
```

---

## Summary of Tasks

| Task | What | Files |
|------|------|-------|
| 1 | Project scaffolding | pyproject.toml, .gitignore, .env.example, settings.py, __init__.py files |
| 2 | Pydantic models | storage/models.py, tests/test_models.py |
| 3 | SQLite storage | storage/db.py, tests/test_db.py |
| 4 | MCP catalog | config/mcp_catalog.json, config/catalog.py, tests/test_catalog.py |
| 5 | MCP client auth + connection | mcp_client/auth.py, mcp_client/connection.py, tests/test_mcp_client.py |
| 6 | MCP-to-ADK bridge | mcp_client/bridge.py, tests/test_bridge.py |
| 7 | Router | agents/router.py, tests/test_router.py |
| 8 | Intent Agent | agents/intent/tools.py, agents/intent/agent.py, tests/test_intent_agent.py |
| 9 | Execution Agent | agents/executor/agent.py, agents/executor/runner.py, tests/test_executor.py |
| 10 | Slack bot entry point | bot.py |
| 11 | Integration test | tests/test_integration.py |
| 12 | Final wiring + manual test | tests/conftest.py, .env |
