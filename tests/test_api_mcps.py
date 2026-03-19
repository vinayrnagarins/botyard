import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_list_mcps_empty(client: AsyncClient):
    resp = await client.get("/api/mcps")
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_create_mcp(client: AsyncClient):
    resp = await client.post("/api/mcps", json={
        "name": "github",
        "display_name": "GitHub MCP",
        "description": "GitHub integration",
        "transport": "http",
        "url": "http://localhost:9090",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "github"
    assert data["transport"] == "http"
    assert data["url"] == "http://localhost:9090"


@pytest.mark.asyncio
async def test_create_mcp_duplicate(client: AsyncClient):
    body = {
        "name": "dup-mcp",
        "display_name": "Dup",
        "transport": "http",
        "url": "http://localhost:9090",
    }
    resp = await client.post("/api/mcps", json=body)
    assert resp.status_code == 201
    resp2 = await client.post("/api/mcps", json=body)
    assert resp2.status_code == 409


@pytest.mark.asyncio
async def test_create_mcp_stdio(client: AsyncClient):
    resp = await client.post("/api/mcps", json={
        "name": "local-mcp",
        "display_name": "Local MCP",
        "transport": "stdio",
        "command": "python",
        "args": ["-m", "my_mcp"],
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["transport"] == "stdio"
    assert data["command"] == "python"


@pytest.mark.asyncio
async def test_get_mcp(client: AsyncClient):
    await client.post("/api/mcps", json={
        "name": "get-mcp",
        "display_name": "Get MCP",
        "transport": "http",
        "url": "http://localhost:9090",
    })
    resp = await client.get("/api/mcps/get-mcp")
    assert resp.status_code == 200
    assert resp.json()["name"] == "get-mcp"


@pytest.mark.asyncio
async def test_get_mcp_not_found(client: AsyncClient):
    resp = await client.get("/api/mcps/nonexistent")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_update_mcp(client: AsyncClient):
    await client.post("/api/mcps", json={
        "name": "upd-mcp",
        "display_name": "Old Name",
        "transport": "http",
        "url": "http://old-url",
    })
    resp = await client.put("/api/mcps/upd-mcp", json={
        "display_name": "New Name",
        "url": "http://new-url",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["display_name"] == "New Name"
    assert data["url"] == "http://new-url"


@pytest.mark.asyncio
async def test_delete_mcp(client: AsyncClient):
    await client.post("/api/mcps", json={
        "name": "del-mcp",
        "display_name": "Del MCP",
        "transport": "http",
        "url": "http://localhost:9090",
    })
    resp = await client.delete("/api/mcps/del-mcp")
    assert resp.status_code == 204
    resp2 = await client.get("/api/mcps/del-mcp")
    assert resp2.status_code == 404


@pytest.mark.asyncio
async def test_delete_mcp_not_found(client: AsyncClient):
    resp = await client.delete("/api/mcps/nonexistent")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_test_mcp_not_found(client: AsyncClient):
    resp = await client.post("/api/mcps/nonexistent/test")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_test_mcp_connection_error(client: AsyncClient):
    await client.post("/api/mcps", json={
        "name": "bad-mcp",
        "display_name": "Bad MCP",
        "transport": "http",
        "url": "http://localhost:99999",
    })
    resp = await client.post("/api/mcps/bad-mcp/test")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is False
    assert data["error"] is not None
