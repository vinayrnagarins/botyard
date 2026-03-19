from datetime import datetime, timezone
from uuid import UUID, uuid4

from croniter import croniter
from fastapi import APIRouter, Depends, HTTPException

from storage.db import ScheduleStore
from storage.models import Schedule
from web.api.deps import get_schedule_store
from web.api.schemas import ScheduleCreate, ScheduleResponse, ScheduleUpdate

router = APIRouter(prefix="/api/schedules", tags=["schedules"])


def _schedule_to_response(s: Schedule) -> ScheduleResponse:
    return ScheduleResponse(
        id=s.id,
        bot_name=s.bot_name,
        cron_expr=s.cron_expr,
        query=s.query,
        slack_channel=s.slack_channel,
        enabled=s.enabled,
        next_run_at=s.next_run_at,
        last_run_at=s.last_run_at,
        created_by=s.created_by,
        created_at=s.created_at,
    )


@router.get("", response_model=list[ScheduleResponse])
async def list_schedules(
    bot_name: str | None = None,
    store: ScheduleStore = Depends(get_schedule_store),
):
    schedules = await store.list_schedules(bot_name=bot_name)
    return [_schedule_to_response(s) for s in schedules]


@router.post("", response_model=ScheduleResponse, status_code=201)
async def create_schedule(
    body: ScheduleCreate,
    store: ScheduleStore = Depends(get_schedule_store),
):
    if not croniter.is_valid(body.cron_expr):
        raise HTTPException(400, f"Invalid cron expression: '{body.cron_expr}'")

    now = datetime.now(timezone.utc)
    next_run = croniter(body.cron_expr, now).get_next(datetime)

    schedule = Schedule(
        id=uuid4(),
        bot_name=body.bot_name,
        cron_expr=body.cron_expr,
        query=body.query,
        slack_channel=body.slack_channel,
        enabled=body.enabled,
        next_run_at=next_run,
        created_by=body.created_by,
        created_at=now,
    )
    await store.save_schedule(schedule)
    return _schedule_to_response(schedule)


@router.get("/{schedule_id}", response_model=ScheduleResponse)
async def get_schedule(
    schedule_id: UUID,
    store: ScheduleStore = Depends(get_schedule_store),
):
    schedule = await store.get_schedule(schedule_id)
    if schedule is None:
        raise HTTPException(404, f"Schedule '{schedule_id}' not found")
    return _schedule_to_response(schedule)


@router.put("/{schedule_id}", response_model=ScheduleResponse)
async def update_schedule(
    schedule_id: UUID,
    body: ScheduleUpdate,
    store: ScheduleStore = Depends(get_schedule_store),
):
    existing = await store.get_schedule(schedule_id)
    if existing is None:
        raise HTTPException(404, f"Schedule '{schedule_id}' not found")

    update_kwargs: dict = {}
    if body.cron_expr is not None:
        if not croniter.is_valid(body.cron_expr):
            raise HTTPException(400, f"Invalid cron expression: '{body.cron_expr}'")
        update_kwargs["cron_expr"] = body.cron_expr
        now = datetime.now(timezone.utc)
        update_kwargs["next_run_at"] = croniter(body.cron_expr, now).get_next(datetime)
    if body.query is not None:
        update_kwargs["query"] = body.query
    if body.slack_channel is not None:
        update_kwargs["slack_channel"] = body.slack_channel
    if body.enabled is not None:
        update_kwargs["enabled"] = body.enabled

    if update_kwargs:
        await store.update_schedule(schedule_id, **update_kwargs)

    updated = await store.get_schedule(schedule_id)
    return _schedule_to_response(updated)


@router.delete("/{schedule_id}", status_code=204)
async def delete_schedule(
    schedule_id: UUID,
    store: ScheduleStore = Depends(get_schedule_store),
):
    deleted = await store.delete_schedule(schedule_id)
    if not deleted:
        raise HTTPException(404, f"Schedule '{schedule_id}' not found")
