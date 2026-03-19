"""Dynamic execution agent factory — builds ADK agents wired to MCP tools."""
import logging
from contextlib import asynccontextmanager

from google.adk.agents import LlmAgent

from agents.tool_selector.agent import select_tools
from config import settings
from mcp_client.bridge import mcp_session_to_adk_tools
from mcp_client.connection import connect_mcp
from storage.models import BotConfig

logger = logging.getLogger(__name__)

SLACK_FORMAT_HINT = (
    "\n\nFORMATTING: You are responding in Slack. Use Slack mrkdwn, NOT Markdown:"
    "\n- Bold: *bold* (single asterisk, NOT double)"
    "\n- Italic: _italic_"
    "\n- Bullet lists: use • or - with a space"
    "\n- NO ## headings — use *Bold Text* on its own line instead"
    "\n- Code: `inline code` or ```code blocks```"
    "\n- Links: <url|label>"
    "\nKeep responses concise and well-structured."
)

# MCP-specific instructions appended to the system prompt when those MCPs are present.
MCP_HINTS = {
    "atlassian": (
        "\n\nIMPORTANT — Atlassian tool usage: Before calling any Jira or Confluence "
        "tool, you MUST first call `atlassian__getAccessibleAtlassianResources` to "
        "obtain the `cloudId`. Pass that cloudId to every subsequent Atlassian tool call."
    ),
    "github": (
        "\n\nIMPORTANT — GitHub tool usage:"
        "\n- For search tools (`github__search_pull_requests`, `github__search_issues`, "
        "`github__search_code`): Always include `org:instacart` in the query string "
        "unless the user specifies a different organization. Example query: "
        "`org:instacart is:pr is:open <search terms>`."
        "\n- For list tools (`github__list_pull_requests`, `github__list_issues`, "
        "`github__list_commits`): Always pass `owner` as `instacart` unless the user "
        "specifies a different owner."
        "\n- For read tools (`github__pull_request_read`, `github__issue_read`, "
        "`github__get_file_contents`): Always pass `owner` as `instacart` unless "
        "specified otherwise."
        "\n- If a user mentions a repo name without an owner, assume `instacart` as the owner."
    ),
}


@asynccontextmanager
async def executor_session(bot_config: BotConfig, query: str = ""):
    """Context manager that builds an ADK agent and manages MCP session lifecycle.

    Usage:
        async with executor_session(bot_config, query) as agent:
            # agent is ready with MCP tools connected
            ...
        # MCP sessions are closed automatically
    """
    all_tools = []
    open_cms = []  # track context managers for cleanup

    try:
        for mcp_config in bot_config.mcps:
            try:
                cm = connect_mcp(mcp_config, settings.TOKEN_STORAGE_PATH)
                session = await cm.__aenter__()
                open_cms.append(cm)

                tools = await mcp_session_to_adk_tools(
                    session, prefix=mcp_config.name, tool_filter=mcp_config.tool_filter,
                )
                all_tools.extend(tools)
                logger.info(f"Connected {mcp_config.name}: {len(tools)} tools")
            except Exception as e:
                logger.error(f"Failed to connect MCP '{mcp_config.name}': {e}")

        # Apply intelligent tool filtering if enabled
        if bot_config.use_tool_filter and query and all_tools:
            tool_descriptors = [
                {"name": t.name, "description": t.description} for t in all_tools
            ]
            selected_names = await select_tools(query, tool_descriptors)
            selected_set = set(selected_names)
            filtered = [t for t in all_tools if t.name in selected_set]
            logger.info(f"Tool filter: {len(filtered)}/{len(all_tools)} tools selected")
            all_tools = filtered

        model = bot_config.model or settings.DEFAULT_MODEL

        # Build instruction with MCP-specific hints and Slack formatting
        instruction = bot_config.system_prompt + SLACK_FORMAT_HINT
        connected_mcps = {mcp.name for mcp in bot_config.mcps}
        for mcp_name, hint in MCP_HINTS.items():
            if mcp_name in connected_mcps:
                instruction += hint

        agent = LlmAgent(
            name=bot_config.name,
            model=model,
            instruction=instruction,
            tools=all_tools,
        )

        yield agent
    finally:
        # Close all MCP sessions
        for cm in open_cms:
            try:
                await cm.__aexit__(None, None, None)
            except Exception as e:
                logger.warning(f"Error closing MCP session: {e}")


async def create_executor(bot_config: BotConfig, query: str = "") -> tuple[LlmAgent, list]:
    """Build an ADK agent wired to the bot's MCPs.

    Note: This opens MCP sessions that are NOT automatically closed.
    Prefer executor_session() for proper lifecycle management.
    This function exists for testing compatibility.

    Returns:
        Tuple of (LlmAgent, list of open MCP sessions).
    """
    all_tools = []
    open_sessions = []

    for mcp_config in bot_config.mcps:
        try:
            cm = connect_mcp(mcp_config, settings.TOKEN_STORAGE_PATH)
            session = await cm.__aenter__()
            open_sessions.append((cm, session))

            tools = await mcp_session_to_adk_tools(
                session, prefix=mcp_config.name, tool_filter=mcp_config.tool_filter,
            )
            all_tools.extend(tools)
            logger.info(f"Connected {mcp_config.name}: {len(tools)} tools")
        except Exception as e:
            logger.error(f"Failed to connect MCP '{mcp_config.name}': {e}")

    # Apply intelligent tool filtering if enabled
    if bot_config.use_tool_filter and query and all_tools:
        tool_descriptors = [
            {"name": t.name, "description": t.description} for t in all_tools
        ]
        selected_names = await select_tools(query, tool_descriptors)
        selected_set = set(selected_names)
        all_tools = [t for t in all_tools if t.name in selected_set]

    model = bot_config.model or settings.DEFAULT_MODEL

    # Build instruction with MCP-specific hints and Slack formatting
    instruction = bot_config.system_prompt + SLACK_FORMAT_HINT
    connected_mcps = {mcp.name for mcp in bot_config.mcps}
    for mcp_name, hint in MCP_HINTS.items():
        if mcp_name in connected_mcps:
            instruction += hint

    agent = LlmAgent(
        name=bot_config.name,
        model=model,
        instruction=instruction,
        tools=all_tools,
    )

    return agent, [s for _, s in open_sessions]
