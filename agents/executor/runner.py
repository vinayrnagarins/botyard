"""ADK Runner wrapper — executes agents and streams results to Slack."""
import asyncio
import logging
import os
import time
from typing import Callable

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agents.executor.agent import executor_session
from storage.models import BotConfig

logger = logging.getLogger(__name__)

QUERY_TIMEOUT = 300  # 5 minutes


async def run_query(
    bot_config: BotConfig,
    query: str,
    say: Callable,
    thread_ts: str,
):
    """Execute a one-shot query against a bot's configured MCPs."""
    await say(text="Working on it...", thread_ts=thread_ts)

    if not os.environ.get("ANTHROPIC_API_KEY"):
        from config.settings import get_anthropic_api_key
        os.environ["ANTHROPIC_API_KEY"] = get_anthropic_api_key()

    try:
        async with executor_session(bot_config, query=query) as agent:
            if not agent.tools:
                await say(text="No MCP tools available. Check MCP connections.", thread_ts=thread_ts)
                return

            logger.info(f"Agent '{agent.name}' ready with {len(agent.tools)} tools")

            session_service = InMemorySessionService()
            runner = Runner(
                agent=agent,
                app_name="botyard",
                session_service=session_service,
            )

            adk_session = await session_service.create_session(
                app_name="botyard",
                user_id="slack-user",
            )

            response = await _run_query_turn(runner, adk_session.id, query)

            if response:
                await say(text=response, thread_ts=thread_ts)
            else:
                await say(text="No response generated. The query may need more context.", thread_ts=thread_ts)

    except Exception as e:
        logger.error(f"Error running query: {e}", exc_info=True)
        await say(text=f"Error: {e}", thread_ts=thread_ts)


async def _run_query_turn(runner: Runner, session_id: str, query: str) -> str:
    """Run a single query turn. Returns response text."""
    content = types.Content(
        role="user",
        parts=[types.Part(text=query)],
    )

    final_response = ""
    start = time.time()
    step = 0

    try:
        async with asyncio.timeout(QUERY_TIMEOUT):
            async for event in runner.run_async(
                user_id="slack-user",
                session_id=session_id,
                new_message=content,
            ):
                step += 1
                elapsed = time.time() - start
                author = getattr(event, "author", "?")
                is_final = event.is_final_response()
                logger.info(f"  Step {step} ({elapsed:.1f}s): author={author}, final={is_final}")

                if is_final and event.content and event.content.parts:
                    final_response = event.content.parts[0].text
    except TimeoutError:
        elapsed = time.time() - start
        logger.error(f"Query timed out after {elapsed:.0f}s")
        return f"Query timed out after {elapsed:.0f}s. Try a simpler question."

    elapsed = time.time() - start
    logger.info(f"Query completed in {elapsed:.1f}s ({step} steps)")
    return final_response
