"""Tests for the Tool Selector Agent."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from agents.tool_selector.agent import select_tools


SAMPLE_TOOLS = [
    {"name": "jira__search_issues", "description": "Search Jira issues"},
    {"name": "jira__create_issue", "description": "Create a Jira issue"},
    {"name": "github__search_code", "description": "Search code on GitHub"},
    {"name": "slack__send_message", "description": "Send a Slack message"},
    {"name": "confluence__get_page", "description": "Get a Confluence page"},
]


def _mock_response(text: str):
    """Create a mock Anthropic response."""
    content_block = MagicMock()
    content_block.text = text
    response = MagicMock()
    response.content = [content_block]
    return response


@pytest.mark.asyncio
async def test_select_tools_filters_correctly():
    """Tool selector returns only relevant tools."""
    selected = '["jira__search_issues", "jira__create_issue"]'

    with patch("agents.tool_selector.agent.anthropic") as mock_anthropic:
        mock_client = AsyncMock()
        mock_client.messages.create = AsyncMock(return_value=_mock_response(selected))
        mock_anthropic.AsyncAnthropic.return_value = mock_client

        result = await select_tools("Find my open Jira tickets", SAMPLE_TOOLS)

    assert result == ["jira__search_issues", "jira__create_issue"]


@pytest.mark.asyncio
async def test_select_tools_api_failure_returns_all():
    """On API failure, all tool names are returned."""
    with patch("agents.tool_selector.agent.anthropic") as mock_anthropic:
        mock_client = AsyncMock()
        mock_client.messages.create = AsyncMock(side_effect=Exception("API error"))
        mock_anthropic.AsyncAnthropic.return_value = mock_client

        result = await select_tools("anything", SAMPLE_TOOLS)

    assert result == [t["name"] for t in SAMPLE_TOOLS]


@pytest.mark.asyncio
async def test_select_tools_invalid_json_returns_all():
    """On invalid JSON response, all tool names are returned."""
    with patch("agents.tool_selector.agent.anthropic") as mock_anthropic:
        mock_client = AsyncMock()
        mock_client.messages.create = AsyncMock(
            return_value=_mock_response("not valid json [")
        )
        mock_anthropic.AsyncAnthropic.return_value = mock_client

        result = await select_tools("anything", SAMPLE_TOOLS)

    assert result == [t["name"] for t in SAMPLE_TOOLS]


@pytest.mark.asyncio
async def test_select_tools_non_list_returns_all():
    """If response is valid JSON but not a list, return all tools."""
    with patch("agents.tool_selector.agent.anthropic") as mock_anthropic:
        mock_client = AsyncMock()
        mock_client.messages.create = AsyncMock(
            return_value=_mock_response('{"tool": "jira__search_issues"}')
        )
        mock_anthropic.AsyncAnthropic.return_value = mock_client

        result = await select_tools("anything", SAMPLE_TOOLS)

    assert result == [t["name"] for t in SAMPLE_TOOLS]


@pytest.mark.asyncio
async def test_select_tools_filters_invalid_names():
    """Tool names not in the available list are filtered out."""
    selected = '["jira__search_issues", "nonexistent_tool"]'

    with patch("agents.tool_selector.agent.anthropic") as mock_anthropic:
        mock_client = AsyncMock()
        mock_client.messages.create = AsyncMock(return_value=_mock_response(selected))
        mock_anthropic.AsyncAnthropic.return_value = mock_client

        result = await select_tools("search jira", SAMPLE_TOOLS)

    assert result == ["jira__search_issues"]


@pytest.mark.asyncio
async def test_select_tools_empty_tools():
    """Empty tool list returns empty."""
    result = await select_tools("anything", [])
    assert result == []


@pytest.mark.asyncio
async def test_select_tools_all_invalid_names_returns_all():
    """If all returned names are invalid, fall back to all tools."""
    selected = '["nonexistent_1", "nonexistent_2"]'

    with patch("agents.tool_selector.agent.anthropic") as mock_anthropic:
        mock_client = AsyncMock()
        mock_client.messages.create = AsyncMock(return_value=_mock_response(selected))
        mock_anthropic.AsyncAnthropic.return_value = mock_client

        result = await select_tools("anything", SAMPLE_TOOLS)

    assert result == [t["name"] for t in SAMPLE_TOOLS]
