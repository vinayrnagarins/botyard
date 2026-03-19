"""Botyard Slack bot — main entry point."""
import asyncio
import logging
import os
import platform
import time

from slack_bolt.async_app import AsyncApp
from slack_bolt.adapter.socket_mode.async_handler import AsyncSocketModeHandler

from agents.router import route
from config import settings
from scheduler.loop import scheduler_loop
from storage.db import BotStore, ScheduleStore, get_engine

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = AsyncApp(token=settings.SLACK_BOT_TOKEN)

_engine = get_engine()
store = BotStore(_engine)
_schedule_store = ScheduleStore(_engine)

# Active build sessions: keyed by (channel, user) → {runner, session_id, ...}
_active_builds: dict[tuple[str, str], dict] = {}
BUILD_SESSION_TTL = 600  # 10 minutes

# Active query sessions: keyed by (channel, user) → {runner, session_id, executor_cm, ...}
_active_queries: dict[tuple[str, str], dict] = {}
QUERY_SESSION_TTL = 600  # 10 minutes


@app.event("message")
async def handle_message(event, say):
    """Handle DM messages — route them the same as @mentions."""
    # Skip bot's own messages to avoid loops
    if event.get("bot_id") or event.get("subtype"):
        return

    # Only handle DMs (channel_type "im"), ignore channel messages
    # (those are handled by app_mention)
    if event.get("channel_type") != "im":
        return

    await _route_message(event, say)


@app.event("app_mention")
async def handle_mention(event, say):
    """Handle @botyard mentions in channels."""
    await _route_message(event, say)


async def _route_message(event, say):
    """Shared routing logic for both DMs and @mentions."""
    text = event.get("text", "")
    user = event.get("user", "")
    channel = event.get("channel", "")
    thread_ts = event.get("thread_ts") or event.get("ts")
    session_key = (channel, user)

    # Check for an active build conversation first
    if session_key in _active_builds:
        session_data = _active_builds[session_key]
        if time.time() - session_data["timestamp"] > BUILD_SESSION_TTL:
            del _active_builds[session_key]
        else:
            await _continue_build(session_data, text, user, say, thread_ts)
            return

    # Check for an active query conversation
    if session_key in _active_queries:
        session_data = _active_queries[session_key]
        if time.time() - session_data["timestamp"] > QUERY_SESSION_TTL:
            await _cleanup_query_session(session_key)
        else:
            await _continue_query(session_key, text, say, thread_ts)
            return

    result = route(text)

    if result["type"] == "help":
        await _handle_help(say, thread_ts)
    elif result["type"] == "build":
        await _handle_build(result["text"], user, channel, say, thread_ts)
    elif result["type"] == "query":
        await _handle_query(result["keyword"], result["query"], channel, user, say, thread_ts)


async def _handle_help(say, thread_ts):
    """List available bots."""
    await store.initialize()
    bots = await store.list_bots()

    if not bots:
        await say(
            text=(
                "No bots created yet. Use `@botyard build me a bot called <name> "
                "using <MCPs>...` to create one."
            ),
            thread_ts=thread_ts,
        )
        return

    lines = ["*Available bots:*"]
    for bot in bots:
        mcp_names = ", ".join(m.name for m in bot.mcps)
        lines.append(f"  `{bot.name}` — {bot.description} (MCPs: {mcp_names})")
    lines.append("\nUsage: `@botyard <bot-name> <your question>`")
    await say(text="\n".join(lines), thread_ts=thread_ts)


async def _handle_build(text: str, user: str, channel: str, say, thread_ts):
    """Handle bot-building requests via the Intent Agent."""
    from agents.intent.agent import create_intent_agent
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.genai import types

    await say(text="Let me analyze your request...", thread_ts=thread_ts)

    # Ensure ANTHROPIC_API_KEY is set for litellm
    if not os.environ.get("ANTHROPIC_API_KEY"):
        os.environ["ANTHROPIC_API_KEY"] = settings.get_anthropic_api_key()

    agent = create_intent_agent()
    session_service = InMemorySessionService()
    runner = Runner(
        agent=agent,
        app_name="botyard",
        session_service=session_service,
    )

    session = await session_service.create_session(
        app_name="botyard",
        user_id=user,
    )

    # Store the session so follow-up messages continue the conversation
    session_key = (channel, user)
    _active_builds[session_key] = {
        "runner": runner,
        "session_id": session.id,
        "session_service": session_service,
        "timestamp": time.time(),
    }

    augmented_text = f"[User ID: {user}] {text}"
    content = types.Content(
        role="user",
        parts=[types.Part(text=augmented_text)],
    )

    final_response, bot_saved = await _run_build_turn(runner, user, session.id, content)

    if final_response:
        await say(text=final_response, thread_ts=thread_ts)
    else:
        await say(
            text="I couldn't process that request. Try again with more details.",
            thread_ts=thread_ts,
        )

    if bot_saved or not final_response:
        _active_builds.pop(session_key, None)
        if bot_saved:
            logger.info(f"Build session completed for {session_key}")


async def _continue_build(session_data: dict, text: str, user: str, say, thread_ts):
    """Continue an active build conversation with the Intent Agent."""
    from google.genai import types

    session_data["timestamp"] = time.time()  # refresh TTL

    content = types.Content(
        role="user",
        parts=[types.Part(text=text)],
    )

    runner = session_data["runner"]
    session_id = session_data["session_id"]

    final_response, bot_saved = await _run_build_turn(runner, user, session_id, content)

    if final_response:
        await say(text=final_response, thread_ts=thread_ts)

    # If save_bot was called, clear the session so future messages route normally
    if bot_saved:
        channel_user_key = next(
            (k for k, v in _active_builds.items() if v is session_data), None
        )
        if channel_user_key:
            del _active_builds[channel_user_key]
            logger.info(f"Build session completed for {channel_user_key}")


async def _run_build_turn(runner, user, session_id, content) -> tuple[str, bool]:
    """Run one turn of the build conversation. Returns (response_text, bot_was_saved)."""
    # Snapshot bot count before the turn
    await store.initialize()
    bots_before = await store.list_bots()
    count_before = len(bots_before)

    final_response = ""
    try:
        async for event in runner.run_async(
            user_id=user,
            session_id=session_id,
            new_message=content,
        ):
            if event.is_final_response() and event.content and event.content.parts:
                final_response = event.content.parts[0].text
    except Exception as e:
        logger.error(f"Intent agent error: {e}", exc_info=True)
        return f"Error: {e}", False

    # Check if a new bot was saved during this turn
    bots_after = await store.list_bots()
    bot_saved = len(bots_after) > count_before

    return final_response, bot_saved


async def _handle_query(keyword: str, query: str, channel: str, user: str, say, thread_ts):
    """Handle queries to a specific bot — starts a persistent session."""
    from agents.executor.agent import executor_session
    from agents.executor.runner import _run_query_turn
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService

    if not os.environ.get("ANTHROPIC_API_KEY"):
        os.environ["ANTHROPIC_API_KEY"] = settings.get_anthropic_api_key()

    await store.initialize()
    bot_config = await store.get_bot(keyword)

    if bot_config is None:
        await say(
            text=f"Unknown bot `{keyword}`. Use `@botyard help` to list available bots.",
            thread_ts=thread_ts,
        )
        return

    await say(text="Working on it...", thread_ts=thread_ts)

    session_key = (channel, user)

    try:
        # Open executor session and keep it alive
        cm = executor_session(bot_config)
        agent = await cm.__aenter__()

        if not agent.tools:
            await cm.__aexit__(None, None, None)
            await say(text="No MCP tools available. Check MCP connections.", thread_ts=thread_ts)
            return

        logger.info(f"Agent '{agent.name}' ready with {len(agent.tools)} tools")

        session_service = InMemorySessionService()
        runner = Runner(agent=agent, app_name="botyard", session_service=session_service)
        adk_session = await session_service.create_session(app_name="botyard", user_id="slack-user")

        # Store for follow-ups
        _active_queries[session_key] = {
            "runner": runner,
            "session_id": adk_session.id,
            "executor_cm": cm,
            "bot_name": keyword,
            "timestamp": time.time(),
        }

        response = await _run_query_turn(runner, adk_session.id, query)
        _active_queries[session_key]["timestamp"] = time.time()

        if response:
            await say(text=response, thread_ts=thread_ts)
        else:
            await say(text="No response generated. The query may need more context.", thread_ts=thread_ts)

    except Exception as e:
        logger.error(f"Error running query: {e}", exc_info=True)
        await say(text=f"Error: {e}", thread_ts=thread_ts)
        await _cleanup_query_session(session_key)


async def _continue_query(session_key: tuple, text: str, say, thread_ts):
    """Continue an active query conversation."""
    from agents.executor.runner import _run_query_turn

    session_data = _active_queries[session_key]
    session_data["timestamp"] = time.time()

    await say(text="Working on it...", thread_ts=thread_ts)

    try:
        response = await _run_query_turn(
            session_data["runner"], session_data["session_id"], text,
        )
        session_data["timestamp"] = time.time()

        if response:
            await say(text=response, thread_ts=thread_ts)
        else:
            await say(text="No response generated.", thread_ts=thread_ts)
    except Exception as e:
        logger.error(f"Error continuing query: {e}", exc_info=True)
        await say(text=f"Error: {e}", thread_ts=thread_ts)
        await _cleanup_query_session(session_key)


async def _cleanup_query_session(session_key: tuple):
    """Close MCP connections for an active query session."""
    session_data = _active_queries.pop(session_key, None)
    if session_data and "executor_cm" in session_data:
        try:
            await session_data["executor_cm"].__aexit__(None, None, None)
        except Exception as e:
            logger.warning(f"Error closing query session: {e}")
    logger.info(f"Query session cleaned up for {session_key}")


async def main():
    await store.initialize()

    instance_id = platform.node() or "botyard-default"
    asyncio.create_task(
        scheduler_loop(instance_id, _schedule_store, store, app)
    )

    handler = AsyncSocketModeHandler(app, settings.SLACK_APP_TOKEN)
    logger.info("Botyard is starting...")
    await handler.start_async()


if __name__ == "__main__":
    asyncio.run(main())
