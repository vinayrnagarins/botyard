import pytest
from unittest.mock import AsyncMock, MagicMock

from mcp_client.bridge import mcp_session_to_adk_tools


@pytest.fixture
def mock_mcp_session():
    session = AsyncMock()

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
    assert tools[0].name == "atlassian__jira_search"
    assert tools[1].name == "atlassian__get_issue"


@pytest.mark.asyncio
async def test_bridge_tool_has_description(mock_mcp_session):
    tools = await mcp_session_to_adk_tools(mock_mcp_session, prefix="atlassian")
    assert tools[0].description == "Search Jira with JQL"


@pytest.mark.asyncio
async def test_bridge_tool_execution(mock_mcp_session):
    tools = await mcp_session_to_adk_tools(mock_mcp_session, prefix="atlassian")
    # Call via run_async (BaseTool API)
    result = await tools[0].run_async(args={"jql": "project = CAT"}, tool_context=None)
    mock_mcp_session.call_tool.assert_called_once_with("jira_search", {"jql": "project = CAT"})
    assert "CAT-123" in result


@pytest.mark.asyncio
async def test_bridge_no_prefix(mock_mcp_session):
    tools = await mcp_session_to_adk_tools(mock_mcp_session)
    assert tools[0].name == "jira_search"
    assert tools[1].name == "get_issue"


@pytest.mark.asyncio
async def test_bridge_tool_has_schema(mock_mcp_session):
    """Verify the tool's FunctionDeclaration includes parameter schema."""
    tools = await mcp_session_to_adk_tools(mock_mcp_session, prefix="atlassian")
    decl = tools[0]._get_declaration()
    assert decl.name == "atlassian__jira_search"
    # The schema should have the 'jql' parameter
    assert decl.parameters is not None
