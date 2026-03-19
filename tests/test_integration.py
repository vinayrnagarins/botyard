"""Integration tests for the full Botyard flow (mocked MCP connections)."""
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from agents.router import route
from config.catalog import McpCatalog
from config.settings import DATABASE_URL
from storage.db import BotStore, metadata
from storage.models import BotConfig, McpConfig


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    engine = create_async_engine(DATABASE_URL, echo=False, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(metadata.drop_all)
        await conn.run_sync(metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(metadata.drop_all)
    await engine.dispose()


@pytest.fixture
def catalog_file(tmp_path):
    catalog = {
        "atlassian": {
            "display_name": "Atlassian",
            "description": "Jira and Confluence",
            "transport": "http",
            "url": "https://mcp.instacart.tools/api/v1/proxy/abc/mcp",
            "auth": "runlayer_oauth",
            "capabilities": ["jira_search", "confluence_search"],
        },
        "github": {
            "display_name": "GitHub",
            "description": "Repos, PRs, issues",
            "transport": "http",
            "url": "https://mcp.instacart.tools/api/v1/proxy/def/mcp",
            "auth": "runlayer_oauth",
            "capabilities": ["pr_search"],
        },
        "glean": {
            "display_name": "Glean",
            "description": "Search internal docs, knowledge base",
            "transport": "http",
            "url": "https://mcp.instacart.tools/api/v1/proxy/ghi/mcp",
            "auth": "runlayer_oauth",
            "capabilities": ["document_search", "knowledge_search"],
        },
    }
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(catalog))
    return path


@pytest.mark.asyncio
async def test_full_build_flow(setup_db, catalog_file):
    """Test: route build -> lookup catalog -> save bot -> route query -> load bot."""
    # 1. Route the build request
    result = route(
        "<@U999> build me a bot called cataloginterfaces using atlassian, github"
    )
    assert result["type"] == "build"

    # 2. Lookup MCPs from catalog
    catalog = McpCatalog(catalog_file)
    lookup = catalog.lookup(["atlassian", "github"])
    assert len(lookup["found"]) == 2
    assert len(lookup["not_found"]) == 0

    # 3. Save the bot config
    store = BotStore(setup_db)
    await store.initialize()

    bot = BotConfig(
        name="cataloginterfaces",
        display_name="Catalog Interfaces Bot",
        description="Track work for the Catalog Interfaces team",
        mcps=lookup["found"],
        system_prompt=(
            "You help track work for the Catalog Interfaces team. "
            "When searching Jira, filter by component = 'Catalog Interfaces'."
        ),
        context={"jira_component": "Catalog Interfaces"},
        created_by="U12345",
        created_at=datetime.now(timezone.utc),
    )
    await store.save_bot(bot)

    # 4. Route a query to the bot
    query_result = route(
        "<@U999> cataloginterfaces summarize updates from last 2 days"
    )
    assert query_result["type"] == "query"
    assert query_result["keyword"] == "cataloginterfaces"
    assert "summarize updates" in query_result["query"]

    # 5. Load the bot config
    loaded = await store.get_bot("cataloginterfaces")
    assert loaded is not None
    assert loaded.name == "cataloginterfaces"
    assert len(loaded.mcps) == 2
    assert loaded.system_prompt.startswith("You help track work")

    # 6. Verify the bot appears in list
    all_bots = await store.list_bots()
    assert len(all_bots) == 1


@pytest.mark.asyncio
async def test_unknown_bot_query(setup_db):
    """Routing to an unknown bot keyword should return query type (caller checks DB)."""
    result = route("<@U999> unknownbot do something")
    assert result["type"] == "query"
    assert result["keyword"] == "unknownbot"

    store = BotStore(setup_db)
    await store.initialize()
    bot = await store.get_bot("unknownbot")
    assert bot is None


@pytest.mark.asyncio
async def test_catalog_recommend_for_goal(catalog_file):
    """Recommendations should include relevant MCPs for a goal."""
    catalog = McpCatalog(catalog_file)
    recs = catalog.recommend("search Jira tickets and internal docs")
    names = [r.name for r in recs]
    assert "atlassian" in names  # matches "Jira"
    assert "glean" in names  # matches "docs"


@pytest.mark.asyncio
async def test_bot_config_roundtrip_with_multiple_mcps(setup_db, catalog_file):
    """Test saving and loading a bot with 3 MCPs."""
    catalog = McpCatalog(catalog_file)
    lookup = catalog.lookup(["atlassian", "github", "glean"])
    assert len(lookup["found"]) == 3

    store = BotStore(setup_db)
    await store.initialize()

    bot = BotConfig(
        name="mybot",
        display_name="My Bot",
        description="Multi-MCP bot",
        mcps=lookup["found"],
        system_prompt="You are a helpful bot.",
        context={},
        created_by="U12345",
        created_at=datetime.now(timezone.utc),
    )
    await store.save_bot(bot)

    loaded = await store.get_bot("mybot")
    assert len(loaded.mcps) == 3
    mcp_names = [m.name for m in loaded.mcps]
    assert "atlassian" in mcp_names
    assert "github" in mcp_names
    assert "glean" in mcp_names
