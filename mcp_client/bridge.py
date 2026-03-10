"""Bridge MCP tools into ADK-compatible FunctionTools."""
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
        description = mcp_tool.description or f"MCP tool: {mcp_tool.name}"

        adk_tool = _create_bridge_tool(
            session=session,
            mcp_tool_name=mcp_tool.name,
            adk_tool_name=tool_name,
            description=description,
        )
        adk_tools.append(adk_tool)

    return adk_tools


def _create_bridge_tool(
    session: ClientSession,
    mcp_tool_name: str,
    adk_tool_name: str,
    description: str,
) -> FunctionTool:
    """Create a single ADK FunctionTool that proxies to an MCP tool."""

    async def call_mcp_tool(**kwargs: Any) -> str:
        result = await session.call_tool(mcp_tool_name, kwargs)
        parts = []
        for item in result.content:
            if hasattr(item, "text"):
                parts.append(item.text)
            else:
                parts.append(str(item))
        return "\n".join(parts)

    # Set function metadata so ADK picks up the right name and description
    call_mcp_tool.__name__ = adk_tool_name
    call_mcp_tool.__doc__ = description

    return FunctionTool(call_mcp_tool)
