"""MCP (Model Context Protocol) 对外配置与 SSE 端点。"""
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/api/v1/mcp", tags=["MCP"])


@router.get("/config")
async def get_mcp_config(request: Request):
    """返回 MCP 客户端（如 Cursor）所需的配置：sse_url 与 Cursor 配置片段。"""
    base = str(request.base_url).rstrip("/")
    # 若部署在子路径（如 /ontologyagent），request.base_url 通常已含该路径
    sse_url = f"{base}/api/v1/mcp/sse"
    cursor_config = {
        "mcpServers": {
            "ontology-agent": {
                "url": sse_url,
                "transport": "streamable-http",
            },
        },
    }
    return {
        "sse_url": sse_url,
        "cursor_config": cursor_config,
        "description": "Ontology Agent MCP: 列出本体、查询实体、语义检索、智能问答。",
    }


@router.get("/sse")
async def mcp_sse_placeholder(request: Request):
    """MCP Streamable HTTP 的 SSE 端点占位。正式实现需接入 MCP SDK（如 fastmcp）并实现 tools。"""
    return JSONResponse(
        status_code=501,
        content={
            "error": "not_implemented",
            "message": "MCP server is not yet implemented. Use REST API in the meantime. See /api/v1/mcp/config for integration info.",
        },
    )


@router.post("/sse")
async def mcp_sse_post_placeholder(request: Request):
    """MCP Streamable HTTP 初始化 POST 占位。"""
    return JSONResponse(
        status_code=501,
        content={
            "error": "not_implemented",
            "message": "MCP server is not yet implemented. Use REST API. See /api/v1/mcp/config.",
        },
    )
