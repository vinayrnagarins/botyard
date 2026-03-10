"""ADK Runner wrapper — executes agents and streams results to Slack."""
import logging
import os
from typing import Callable

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agents.executor.agent import create_executor
from storage.models import BotConfig

logger = logging.getLogger(__name__)


async def run_query(
    bot_config: BotConfig,
    query: str,
    say: Callable,
    thread_ts: str,
):
    """Execute a query against a bot's configured MCPs.

    Args:
        bot_config: The bot configuration to use.
        query: The user's query text.
        say: Slack's say() function for posting messages.
        thread_ts: Slack thread timestamp for replies.
    """
    say(text="Working on it...", thread_ts=thread_ts)

    # Set ANTHROPIC_API_KEY for litellm if not already set
    if not os.environ.get("ANTHROPIC_API_KEY"):
        from config.settings import get_anthropic_api_key
        os.environ["ANTHROPIC_API_KEY"] = get_anthropic_api_key()

    open_sessions = []
    try:
        agent, open_sessions = await create_executor(bot_config)

        if not agent.tools:
            say(text="No MCP tools available. Check MCP connections.", thread_ts=thread_ts)
            return

        session_service = InMemorySessionService()
        runner = Runner(
            agent=agent,
            app_name="botyard",
            session_service=session_service,
        )

        session = await session_service.create_session(
            app_name="botyard",
            user_id="slack-user",
        )

        content = types.Content(
            role="user",
            parts=[types.Part(text=query)],
        )

        final_response = ""
        async for event in runner.run_async(
            user_id="slack-user",
            session_id=session.id,
            new_message=content,
        ):
            if event.is_final_response() and event.content and event.content.parts:
                final_response = event.content.parts[0].text

        if final_response:
            say(text=final_response, thread_ts=thread_ts)
        else:
            say(text="No response generated. The query may need more context.", thread_ts=thread_ts)

    except Exception as e:
        logger.error(f"Error running query: {e}", exc_info=True)
        say(text=f"Error: {e}", thread_ts=thread_ts)
    finally:
        # Close MCP sessions
        for session in open_sessions:
            try:
                # Sessions were opened via connect_mcp context manager
                # but we manually entered them, so we don't have the CM here.
                # The sessions will be garbage collected.
                pass
            except Exception:
                pass
