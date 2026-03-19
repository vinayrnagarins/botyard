import pytest
from httpx import AsyncClient


async def _create_bot(client: AsyncClient, name: str = "sched-bot"):
    """Helper to create a bot (required for schedule FK)."""
    await client.post("/api/bots", json={
        "name": name,
        "display_name": "Schedule Bot",
        "description": "Bot for schedule tests",
        "created_by": "tester",
    })


@pytest.mark.asyncio
async def test_list_schedules_empty(client: AsyncClient):
    resp = await client.get("/api/schedules")
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_create_schedule(client: AsyncClient):
    await _create_bot(client)
    resp = await client.post("/api/schedules", json={
        "bot_name": "sched-bot",
        "cron_expr": "0 9 * * *",
        "query": "What's the weather?",
        "slack_channel": "#general",
        "created_by": "tester",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["bot_name"] == "sched-bot"
    assert data["cron_expr"] == "0 9 * * *"
    assert data["enabled"] is True
    assert data["next_run_at"] is not None
    assert data["id"] is not None


@pytest.mark.asyncio
async def test_create_schedule_invalid_cron(client: AsyncClient):
    await _create_bot(client)
    resp = await client.post("/api/schedules", json={
        "bot_name": "sched-bot",
        "cron_expr": "not a cron",
        "query": "test",
        "slack_channel": "#general",
        "created_by": "tester",
    })
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_get_schedule(client: AsyncClient):
    await _create_bot(client)
    create_resp = await client.post("/api/schedules", json={
        "bot_name": "sched-bot",
        "cron_expr": "*/5 * * * *",
        "query": "check status",
        "slack_channel": "#ops",
        "created_by": "tester",
    })
    schedule_id = create_resp.json()["id"]
    resp = await client.get(f"/api/schedules/{schedule_id}")
    assert resp.status_code == 200
    assert resp.json()["query"] == "check status"


@pytest.mark.asyncio
async def test_get_schedule_not_found(client: AsyncClient):
    resp = await client.get("/api/schedules/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_update_schedule(client: AsyncClient):
    await _create_bot(client)
    create_resp = await client.post("/api/schedules", json={
        "bot_name": "sched-bot",
        "cron_expr": "0 9 * * *",
        "query": "old query",
        "slack_channel": "#general",
        "created_by": "tester",
    })
    schedule_id = create_resp.json()["id"]

    resp = await client.put(f"/api/schedules/{schedule_id}", json={
        "query": "new query",
        "enabled": False,
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["query"] == "new query"
    assert data["enabled"] is False
    assert data["cron_expr"] == "0 9 * * *"  # unchanged


@pytest.mark.asyncio
async def test_update_schedule_cron(client: AsyncClient):
    await _create_bot(client)
    create_resp = await client.post("/api/schedules", json={
        "bot_name": "sched-bot",
        "cron_expr": "0 9 * * *",
        "query": "test",
        "slack_channel": "#general",
        "created_by": "tester",
    })
    schedule_id = create_resp.json()["id"]
    old_next_run = create_resp.json()["next_run_at"]

    resp = await client.put(f"/api/schedules/{schedule_id}", json={
        "cron_expr": "*/10 * * * *",
    })
    assert resp.status_code == 200
    assert resp.json()["cron_expr"] == "*/10 * * * *"
    assert resp.json()["next_run_at"] != old_next_run


@pytest.mark.asyncio
async def test_update_schedule_invalid_cron(client: AsyncClient):
    await _create_bot(client)
    create_resp = await client.post("/api/schedules", json={
        "bot_name": "sched-bot",
        "cron_expr": "0 9 * * *",
        "query": "test",
        "slack_channel": "#general",
        "created_by": "tester",
    })
    schedule_id = create_resp.json()["id"]
    resp = await client.put(f"/api/schedules/{schedule_id}", json={
        "cron_expr": "bad cron",
    })
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_delete_schedule(client: AsyncClient):
    await _create_bot(client)
    create_resp = await client.post("/api/schedules", json={
        "bot_name": "sched-bot",
        "cron_expr": "0 9 * * *",
        "query": "test",
        "slack_channel": "#general",
        "created_by": "tester",
    })
    schedule_id = create_resp.json()["id"]

    resp = await client.delete(f"/api/schedules/{schedule_id}")
    assert resp.status_code == 204

    resp2 = await client.get(f"/api/schedules/{schedule_id}")
    assert resp2.status_code == 404


@pytest.mark.asyncio
async def test_delete_schedule_not_found(client: AsyncClient):
    resp = await client.delete("/api/schedules/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_list_schedules_filter_by_bot(client: AsyncClient):
    await _create_bot(client, "bot-a")
    await _create_bot(client, "bot-b")
    await client.post("/api/schedules", json={
        "bot_name": "bot-a",
        "cron_expr": "0 9 * * *",
        "query": "q1",
        "slack_channel": "#a",
        "created_by": "tester",
    })
    await client.post("/api/schedules", json={
        "bot_name": "bot-b",
        "cron_expr": "0 10 * * *",
        "query": "q2",
        "slack_channel": "#b",
        "created_by": "tester",
    })
    resp = await client.get("/api/schedules", params={"bot_name": "bot-a"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["bot_name"] == "bot-a"
