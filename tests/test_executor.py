from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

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


def _make_mock_session():
    """Create a mock MCP session with empty tool list."""
    session = AsyncMock()
    tools_result = MagicMock()
    tools_result.tools = []
    session.list_tools = AsyncMock(return_value=tools_result)
    return session


@pytest.mark.asyncio
async def test_create_executor_returns_agent(sample_bot):
    mock_session = _make_mock_session()

    with patch("agents.executor.agent.connect_mcp") as mock_connect:
        mock_cm = AsyncMock()
        mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
        mock_cm.__aexit__ = AsyncMock(return_value=False)
        mock_connect.return_value = mock_cm

        agent, sessions = await create_executor(sample_bot)
        assert agent.name == "testbot"
        assert len(sessions) == 1


@pytest.mark.asyncio
async def test_create_executor_with_tools(sample_bot):
    """Test that MCP tools get bridged into the agent."""
    mock_session = AsyncMock()

    tool1 = MagicMock()
    tool1.name = "jira_search"
    tool1.description = "Search Jira"
    tool1.inputSchema = {"type": "object", "properties": {"jql": {"type": "string"}}}

    tools_result = MagicMock()
    tools_result.tools = [tool1]
    mock_session.list_tools = AsyncMock(return_value=tools_result)

    with patch("agents.executor.agent.connect_mcp") as mock_connect:
        mock_cm = AsyncMock()
        mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
        mock_cm.__aexit__ = AsyncMock(return_value=False)
        mock_connect.return_value = mock_cm

        agent, sessions = await create_executor(sample_bot)
        assert len(agent.tools) == 1
        assert agent.tools[0].name == "atlassian__jira_search"


@pytest.mark.asyncio
async def test_create_executor_connection_failure(sample_bot):
    """If MCP connection fails, agent should still be created (with no tools)."""
    with patch("agents.executor.agent.connect_mcp") as mock_connect:
        mock_cm = AsyncMock()
        mock_cm.__aenter__ = AsyncMock(side_effect=ConnectionError("Cannot connect"))
        mock_cm.__aexit__ = AsyncMock(return_value=False)
        mock_connect.return_value = mock_cm

        agent, sessions = await create_executor(sample_bot)
        assert agent.name == "testbot"
        assert len(agent.tools) == 0
        assert len(sessions) == 0
