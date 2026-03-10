"""Botyard Slack bot — main entry point."""
import asyncio
import logging
import os

from slack_bolt.async_app import AsyncApp
from slack_bolt.adapter.socket_mode.async_handler import AsyncSocketModeHandler

from agents.router import route
from config import settings
from storage.db import BotStore

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = AsyncApp(token=settings.SLACK_BOT_TOKEN)
store = BotStore(settings.DB_PATH)


@app.event("app_mention")
async def handle_mention(event, say):
    """Handle @botyard mentions — the main entry point."""
    text = event.get("text", "")
    user = event.get("user", "")
    thread_ts = event.get("thread_ts") or event.get("ts")

    result = route(text)

    if result["type"] == "help":
        await _handle_help(say, thread_ts)
    elif result["type"] == "build":
        await _handle_build(result["text"], user, say, thread_ts)
    elif result["type"] == "query":
        await _handle_query(result["keyword"], result["query"], say, thread_ts)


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


async def _handle_build(text: str, user: str, say, thread_ts):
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

    augmented_text = f"[User ID: {user}] {text}"
    content = types.Content(
        role="user",
        parts=[types.Part(text=augmented_text)],
    )

    final_response = ""
    try:
        async for event in runner.run_async(
            user_id=user,
            session_id=session.id,
            new_message=content,
        ):
            if event.is_final_response() and event.content and event.content.parts:
                final_response = event.content.parts[0].text
    except Exception as e:
        logger.error(f"Intent agent error: {e}", exc_info=True)
        await say(text=f"Error: {e}", thread_ts=thread_ts)
        return

    if final_response:
        await say(text=final_response, thread_ts=thread_ts)
    else:
        await say(
            text="I couldn't process that request. Try again with more details.",
            thread_ts=thread_ts,
        )


async def _handle_query(keyword: str, query: str, say, thread_ts):
    """Handle queries to a specific bot."""
    from agents.executor.runner import run_query

    await store.initialize()
    bot_config = await store.get_bot(keyword)

    if bot_config is None:
        await say(
            text=f"Unknown bot `{keyword}`. Use `@botyard help` to list available bots.",
            thread_ts=thread_ts,
        )
        return

    await run_query(bot_config, query, say, thread_ts)


async def main():
    await store.initialize()
    handler = AsyncSocketModeHandler(app, settings.SLACK_APP_TOKEN)
    logger.info("Botyard is starting...")
    await handler.start_async()


if __name__ == "__main__":
    asyncio.run(main())
