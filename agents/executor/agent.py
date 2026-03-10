"""Dynamic execution agent factory — builds ADK agents wired to MCP tools."""
import logging
from contextlib import asynccontextmanager

from google.adk.agents import LlmAgent

from config import settings
from mcp_client.bridge import mcp_session_to_adk_tools
from mcp_client.connection import connect_mcp
from storage.models import BotConfig

logger = logging.getLogger(__name__)


@asynccontextmanager
async def executor_session(bot_config: BotConfig):
    """Context manager that builds an ADK agent and manages MCP session lifecycle.

    Usage:
        async with executor_session(bot_config) as agent:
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

        yield agent
    finally:
        # Close all MCP sessions
        for cm in open_cms:
            try:
                await cm.__aexit__(None, None, None)
            except Exception as e:
                logger.warning(f"Error closing MCP session: {e}")


async def create_executor(bot_config: BotConfig) -> tuple[LlmAgent, list]:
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

    return agent, [s for _, s in open_sessions]
