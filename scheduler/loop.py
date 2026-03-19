"""Postgres polling scheduler — runs due bot queries on a cron schedule."""
import asyncio
import logging
import os
from datetime import datetime, timezone

from scheduler.utils import compute_next_run
from storage.db import BotStore, ScheduleStore

logger = logging.getLogger(__name__)

POLL_INTERVAL = 60  # seconds


async def scheduler_loop(
    instance_id: str,
    schedule_store: ScheduleStore,
    bot_store: BotStore,
    slack_app,
):
    """Poll Postgres for due schedules and execute them.

    Runs forever, polling every POLL_INTERVAL seconds.
    """
    logger.info(f"Scheduler started (instance={instance_id})")

    while True:
        try:
            schedule = await schedule_store.claim_due_schedule(instance_id)
            if schedule is None:
                await asyncio.sleep(POLL_INTERVAL)
                continue

            logger.info(
                f"Claimed schedule {schedule.id} "
                f"(bot={schedule.bot_name}, channel={schedule.slack_channel})"
            )

            try:
                await _execute_schedule(schedule, bot_store, slack_app)
            except Exception:
                logger.exception(f"Error executing schedule {schedule.id}")
            finally:
                next_run = compute_next_run(
                    schedule.cron_expr, datetime.now(timezone.utc)
                )
                await schedule_store.release_schedule(schedule.id, next_run)
                logger.info(
                    f"Released schedule {schedule.id}, next_run_at={next_run}"
                )

        except Exception:
            logger.exception("Scheduler loop error")

        await asyncio.sleep(POLL_INTERVAL)


async def _execute_schedule(schedule, bot_store: BotStore, slack_app):
    """Load bot config and run the scheduled query, posting results to Slack."""
    bot_config = await bot_store.get_bot(schedule.bot_name)
    if bot_config is None:
        logger.error(f"Bot '{schedule.bot_name}' not found for schedule {schedule.id}")
        return

    if not os.environ.get("ANTHROPIC_API_KEY"):
        from config.settings import get_anthropic_api_key
        os.environ["ANTHROPIC_API_KEY"] = get_anthropic_api_key()

    from agents.executor.agent import executor_session
    from agents.executor.runner import _run_query_turn
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService

    async with executor_session(bot_config, query=schedule.query) as agent:
        if not agent.tools:
            logger.warning(
                f"No tools available for bot '{schedule.bot_name}', skipping"
            )
            return

        session_service = InMemorySessionService()
        runner = Runner(
            agent=agent, app_name="botyard", session_service=session_service
        )
        adk_session = await session_service.create_session(
            app_name="botyard", user_id="scheduler"
        )

        response = await _run_query_turn(runner, adk_session.id, schedule.query)

    if response:
        await slack_app.client.chat_postMessage(
            channel=schedule.slack_channel,
            text=response,
        )
        logger.info(f"Posted scheduled result to {schedule.slack_channel}")
    else:
        logger.warning(f"No response from scheduled query for {schedule.id}")
