from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from storage.db import BotStore, McpStore
from storage.models import BotConfig, McpConfig
from web.api.deps import get_bot_store, get_mcp_store
from web.api.schemas import BotCreate, BotResponse, BotUpdate

router = APIRouter(prefix="/api/bots", tags=["bots"])


def _bot_to_response(bot: BotConfig) -> BotResponse:
    return BotResponse(
        name=bot.name,
        display_name=bot.display_name,
        description=bot.description,
        mcps=[m.name for m in bot.mcps],
        system_prompt=bot.system_prompt,
        context=bot.context,
        model=bot.model,
        use_tool_filter=bot.use_tool_filter,
        created_by=bot.created_by,
        created_at=bot.created_at,
        updated_at=bot.updated_at,
    )


@router.get("", response_model=list[BotResponse])
async def list_bots(store: BotStore = Depends(get_bot_store)):
    bots = await store.list_bots()
    return [_bot_to_response(b) for b in bots]


@router.post("", response_model=BotResponse, status_code=201)
async def create_bot(
    body: BotCreate,
    bot_store: BotStore = Depends(get_bot_store),
    mcp_store: McpStore = Depends(get_mcp_store),
):
    mcp_configs: list[McpConfig] = []
    for mcp_name in body.mcps:
        mcp = await mcp_store.get_mcp(mcp_name)
        if mcp is None:
            raise HTTPException(404, f"MCP '{mcp_name}' not found")
        mcp_configs.append(mcp)

    now = datetime.now(timezone.utc)
    config = BotConfig(
        name=body.name,
        display_name=body.display_name,
        description=body.description,
        mcps=mcp_configs,
        system_prompt=body.system_prompt,
        context=body.context,
        model=body.model,
        use_tool_filter=body.use_tool_filter,
        created_by=body.created_by,
        created_at=now,
    )
    try:
        await bot_store.save_bot(config)
    except ValueError as e:
        raise HTTPException(409, str(e))
    return _bot_to_response(config)


@router.get("/{name}", response_model=BotResponse)
async def get_bot(name: str, store: BotStore = Depends(get_bot_store)):
    bot = await store.get_bot(name)
    if bot is None:
        raise HTTPException(404, f"Bot '{name}' not found")
    return _bot_to_response(bot)


@router.put("/{name}", response_model=BotResponse)
async def update_bot(
    name: str,
    body: BotUpdate,
    bot_store: BotStore = Depends(get_bot_store),
    mcp_store: McpStore = Depends(get_mcp_store),
):
    existing = await bot_store.get_bot(name)
    if existing is None:
        raise HTTPException(404, f"Bot '{name}' not found")

    if body.display_name is not None:
        existing.display_name = body.display_name
    if body.description is not None:
        existing.description = body.description
    if body.system_prompt is not None:
        existing.system_prompt = body.system_prompt
    if body.context is not None:
        existing.context = body.context
    if body.model is not None:
        existing.model = body.model
    if body.use_tool_filter is not None:
        existing.use_tool_filter = body.use_tool_filter
    if body.mcps is not None:
        mcp_configs: list[McpConfig] = []
        for mcp_name in body.mcps:
            mcp = await mcp_store.get_mcp(mcp_name)
            if mcp is None:
                raise HTTPException(404, f"MCP '{mcp_name}' not found")
            mcp_configs.append(mcp)
        existing.mcps = mcp_configs

    await bot_store.update_bot(name, existing)
    return _bot_to_response(existing)


@router.delete("/{name}", status_code=204)
async def delete_bot(name: str, store: BotStore = Depends(get_bot_store)):
    deleted = await store.delete_bot(name)
    if not deleted:
        raise HTTPException(404, f"Bot '{name}' not found")
