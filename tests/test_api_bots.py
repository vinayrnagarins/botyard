import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_list_bots_empty(client: AsyncClient):
    resp = await client.get("/api/bots")
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_create_bot(client: AsyncClient):
    resp = await client.post("/api/bots", json={
        "name": "test-bot",
        "display_name": "Test Bot",
        "description": "A test bot",
        "system_prompt": "You are a test bot.",
        "created_by": "tester",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "test-bot"
    assert data["display_name"] == "Test Bot"
    assert data["system_prompt"] == "You are a test bot."
    assert data["created_by"] == "tester"


@pytest.mark.asyncio
async def test_create_bot_duplicate(client: AsyncClient):
    body = {
        "name": "dup-bot",
        "display_name": "Dup",
        "description": "dup",
        "created_by": "tester",
    }
    resp = await client.post("/api/bots", json=body)
    assert resp.status_code == 201
    resp2 = await client.post("/api/bots", json=body)
    assert resp2.status_code == 409


@pytest.mark.asyncio
async def test_get_bot(client: AsyncClient):
    await client.post("/api/bots", json={
        "name": "get-bot",
        "display_name": "Get Bot",
        "description": "desc",
        "created_by": "tester",
    })
    resp = await client.get("/api/bots/get-bot")
    assert resp.status_code == 200
    assert resp.json()["name"] == "get-bot"


@pytest.mark.asyncio
async def test_get_bot_not_found(client: AsyncClient):
    resp = await client.get("/api/bots/nonexistent")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_update_bot(client: AsyncClient):
    await client.post("/api/bots", json={
        "name": "upd-bot",
        "display_name": "Old Name",
        "description": "old desc",
        "system_prompt": "old prompt",
        "created_by": "tester",
    })
    resp = await client.put("/api/bots/upd-bot", json={
        "display_name": "New Name",
        "system_prompt": "new prompt",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["display_name"] == "New Name"
    assert data["system_prompt"] == "new prompt"
    assert data["description"] == "old desc"  # unchanged
    assert data["updated_at"] is not None


@pytest.mark.asyncio
async def test_delete_bot(client: AsyncClient):
    await client.post("/api/bots", json={
        "name": "del-bot",
        "display_name": "Del Bot",
        "description": "desc",
        "created_by": "tester",
    })
    resp = await client.delete("/api/bots/del-bot")
    assert resp.status_code == 204
    resp2 = await client.get("/api/bots/del-bot")
    assert resp2.status_code == 404


@pytest.mark.asyncio
async def test_delete_bot_not_found(client: AsyncClient):
    resp = await client.delete("/api/bots/nonexistent")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_create_bot_with_mcps(client: AsyncClient):
    await client.post("/api/mcps", json={
        "name": "test-mcp",
        "display_name": "Test MCP",
        "transport": "http",
        "url": "http://localhost:8080",
    })
    resp = await client.post("/api/bots", json={
        "name": "mcp-bot",
        "display_name": "MCP Bot",
        "description": "bot with mcps",
        "mcps": ["test-mcp"],
        "created_by": "tester",
    })
    assert resp.status_code == 201
    assert resp.json()["mcps"] == ["test-mcp"]


@pytest.mark.asyncio
async def test_create_bot_with_invalid_mcp(client: AsyncClient):
    resp = await client.post("/api/bots", json={
        "name": "bad-bot",
        "display_name": "Bad Bot",
        "description": "desc",
        "mcps": ["nonexistent-mcp"],
        "created_by": "tester",
    })
    assert resp.status_code == 404
