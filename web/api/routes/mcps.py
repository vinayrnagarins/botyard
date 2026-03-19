from fastapi import APIRouter, Depends, HTTPException

from storage.db import McpStore
from storage.models import McpConfig
from web.api.deps import get_mcp_store
from web.api.schemas import McpCreate, McpResponse, McpTestResponse, McpUpdate

router = APIRouter(prefix="/api/mcps", tags=["mcps"])


def _mcp_to_response(mcp: McpConfig) -> McpResponse:
    return McpResponse(**mcp.model_dump())


@router.get("", response_model=list[McpResponse])
async def list_mcps(store: McpStore = Depends(get_mcp_store)):
    mcps = await store.list_mcps()
    return [_mcp_to_response(m) for m in mcps]


@router.post("", response_model=McpResponse, status_code=201)
async def create_mcp(body: McpCreate, store: McpStore = Depends(get_mcp_store)):
    config = McpConfig(**body.model_dump())
    try:
        await store.save_mcp(config)
    except ValueError as e:
        raise HTTPException(409, str(e))
    return _mcp_to_response(config)


@router.get("/{name}", response_model=McpResponse)
async def get_mcp(name: str, store: McpStore = Depends(get_mcp_store)):
    mcp = await store.get_mcp(name)
    if mcp is None:
        raise HTTPException(404, f"MCP '{name}' not found")
    return _mcp_to_response(mcp)


@router.put("/{name}", response_model=McpResponse)
async def update_mcp(
    name: str, body: McpUpdate, store: McpStore = Depends(get_mcp_store)
):
    existing = await store.get_mcp(name)
    if existing is None:
        raise HTTPException(404, f"MCP '{name}' not found")

    update_data = body.model_dump(exclude_unset=True)
    updated = existing.model_copy(update=update_data)
    await store.update_mcp(name, updated)
    return _mcp_to_response(updated)


@router.delete("/{name}", status_code=204)
async def delete_mcp(name: str, store: McpStore = Depends(get_mcp_store)):
    deleted = await store.delete_mcp(name)
    if not deleted:
        raise HTTPException(404, f"MCP '{name}' not found")


@router.post("/{name}/test", response_model=McpTestResponse)
async def test_mcp(name: str, store: McpStore = Depends(get_mcp_store)):
    mcp = await store.get_mcp(name)
    if mcp is None:
        raise HTTPException(404, f"MCP '{name}' not found")

    try:
        from mcp_client.connection import connect_mcp

        async with connect_mcp(mcp) as session:
            result = await session.list_tools()
            tool_names = [t.name for t in result.tools]
            return McpTestResponse(success=True, tools=tool_names)
    except Exception as e:
        return McpTestResponse(success=False, error=str(e))
