"""Bridge MCP tools into ADK-compatible tools with proper schema support."""
import logging
from typing import Any

from google.adk.tools.base_tool import BaseTool
from google.adk.tools._gemini_schema_util import _to_gemini_schema
from google.genai.types import FunctionDeclaration
from mcp import ClientSession

logger = logging.getLogger(__name__)


class McpBridgeTool(BaseTool):
    """ADK tool that wraps an MCP tool, passing its inputSchema directly.

    Unlike FunctionTool (which infers schema from Python function signatures),
    this class passes the MCP tool's JSON Schema directly to ADK's
    FunctionDeclaration. This ensures the LLM sees exact parameter names,
    types, descriptions, and required/optional status.
    """

    def __init__(
        self,
        *,
        name: str,
        description: str,
        mcp_tool_name: str,
        input_schema: dict | None,
        session: ClientSession,
    ):
        super().__init__(name=name, description=description)
        self._mcp_tool_name = mcp_tool_name
        self._input_schema = input_schema
        self._session = session

    def _get_declaration(self) -> FunctionDeclaration:
        """Build a FunctionDeclaration from the MCP tool's inputSchema."""
        parameters = _to_gemini_schema(self._input_schema) if self._input_schema else None
        return FunctionDeclaration(
            name=self.name,
            description=self.description,
            parameters=parameters,
        )

    async def run_async(self, *, args: dict[str, Any], tool_context) -> Any:
        """Call the MCP tool and return its text output."""
        result = await self._session.call_tool(self._mcp_tool_name, args)
        parts = []
        for item in result.content:
            if hasattr(item, "text"):
                parts.append(item.text)
            else:
                parts.append(str(item))
        return "\n".join(parts)


async def mcp_session_to_adk_tools(
    session: ClientSession,
    prefix: str = "",
    tool_filter: list[str] | None = None,
) -> list[McpBridgeTool]:
    """Discover MCP tools and wrap each as an ADK McpBridgeTool.

    Args:
        session: An initialized MCP ClientSession.
        prefix: Optional prefix for tool names (e.g., "atlassian" -> "atlassian__jira_search").
        tool_filter: If set, only include tools whose names are in this list.

    Returns:
        List of McpBridgeTools that proxy calls to the MCP session.
    """
    tools_result = await session.list_tools()
    filter_set = set(tool_filter) if tool_filter else None
    adk_tools = []

    for mcp_tool in tools_result.tools:
        if filter_set and mcp_tool.name not in filter_set:
            continue

        tool_name = f"{prefix}__{mcp_tool.name}" if prefix else mcp_tool.name
        description = mcp_tool.description or f"MCP tool: {mcp_tool.name}"
        input_schema = getattr(mcp_tool, "inputSchema", None)

        adk_tool = McpBridgeTool(
            name=tool_name,
            description=description,
            mcp_tool_name=mcp_tool.name,
            input_schema=input_schema,
            session=session,
        )
        adk_tools.append(adk_tool)
        logger.debug(f"Bridged tool: {tool_name} (params: {list(input_schema.get('properties', {}).keys()) if input_schema else 'none'})")

    return adk_tools
