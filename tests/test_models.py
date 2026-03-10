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
    assert bot.model is None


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
    json_str = bot.model_dump_json()
    restored = BotConfig.model_validate_json(json_str)
    assert restored.name == bot.name
    assert restored.mcps[0].name == "atlassian"
