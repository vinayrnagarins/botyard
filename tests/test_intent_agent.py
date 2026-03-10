import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from agents.intent.tools import lookup_mcp_catalog, recommend_mcps, save_bot_config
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


def test_lookup_mcp_catalog_found(catalog_file):
    result = lookup_mcp_catalog(
        names=["atlassian", "github"],
        catalog_path=str(catalog_file),
    )
    assert len(result["found"]) == 2
    assert len(result["not_found"]) == 0


def test_lookup_mcp_catalog_partial(catalog_file):
    result = lookup_mcp_catalog(
        names=["atlassian", "unknown"],
        catalog_path=str(catalog_file),
    )
    assert len(result["found"]) == 1
    assert result["not_found"] == ["unknown"]


def test_recommend_mcps(catalog_file):
    result = recommend_mcps(
        goal="I want to search Jira tickets",
        catalog_path=str(catalog_file),
    )
    assert len(result) > 0
    assert any(r["name"] == "atlassian" for r in result)


@pytest.mark.asyncio
async def test_save_bot_config(tmp_db):
    store = BotStore(tmp_db)
    await store.initialize()

    mcp_configs = [
        {
            "name": "atlassian",
            "display_name": "Atlassian",
            "transport": "http",
            "url": "https://example.com",
            "auth": "runlayer_oauth",
        }
    ]

    result = await save_bot_config(
        name="testbot",
        display_name="Test Bot",
        description="A test bot",
        mcp_configs_json=json.dumps(mcp_configs),
        system_prompt="You are a test bot.",
        context_json='{"team": "test"}',
        created_by="U12345",
        db_path=str(tmp_db),
    )
    assert "success" in result.lower() or "created" in result.lower()

    bot = await store.get_bot("testbot")
    assert bot is not None
    assert bot.name == "testbot"


@pytest.mark.asyncio
async def test_save_bot_config_duplicate(tmp_db):
    store = BotStore(tmp_db)
    await store.initialize()

    mcp_configs = [
        {
            "name": "atlassian",
            "display_name": "Atlassian",
            "transport": "http",
            "url": "https://example.com",
            "auth": "runlayer_oauth",
        }
    ]
    kwargs = dict(
        name="testbot",
        display_name="Test Bot",
        description="A test bot",
        mcp_configs_json=json.dumps(mcp_configs),
        system_prompt="You are a test bot.",
        context_json="{}",
        created_by="U12345",
        db_path=str(tmp_db),
    )

    result1 = await save_bot_config(**kwargs)
    assert "success" in result1.lower() or "created" in result1.lower()

    result2 = await save_bot_config(**kwargs)
    assert "error" in result2.lower() or "already exists" in result2.lower()
