"""Tests for Lazy MCP Discovery (`mcp_find`, `mcp_schema`, `mcp_call`) over WS `http`."""

from __future__ import annotations

import json
from typing import Any

import pytest

from harness.mcp_lazy import LazyMCPRegistry


class FakeSession:
    """Minimal Session stub simulating Streamable HTTP MCP servers (JSON + SSE)."""

    def __init__(self, mcp_servers: list[dict[str, Any]], tools_by_server: dict[str, list[dict[str, Any]]]):
        self.mcp_servers = mcp_servers
        self._tools_by_server = tools_by_server
        self.http_calls: list[dict[str, Any]] = []

    async def http(
        self,
        method: str,
        url: str,
        headers: dict[str, str] | None = None,
        body: bytes | str | None = None,
        timeout_sec: int = 120,
    ) -> dict[str, Any]:
        req = json.loads(body if isinstance(body, str) else (body or b"{}").decode("utf-8"))
        self.http_calls.append({"method": method, "url": url, "req": req})
        srv = next(s["name"] for s in self.mcp_servers if s["url"] == url)
        rpc_method = req.get("method")
        rpc_id = req.get("id")

        if rpc_method == "initialize":
            payload = {"jsonrpc": "2.0", "id": rpc_id, "result": {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}}}
        elif rpc_method == "notifications/initialized":
            return {"ok": True, "status": 202, "headers": {}, "body_bytes": b""}
        elif rpc_method == "tools/list":
            payload = {"jsonrpc": "2.0", "id": rpc_id, "result": {"tools": self._tools_by_server[srv]}}
        elif rpc_method == "tools/call":
            tname = req["params"]["name"]
            args = req["params"].get("arguments") or {}
            payload = {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "result": {
                    "content": [{"type": "text", "text": f"EXECUTED:{srv}.{tname}:{json.dumps(args, sort_keys=True)}"}],
                    "isError": False,
                },
            }
        else:
            payload = {"jsonrpc": "2.0", "id": rpc_id, "error": {"code": -32601, "message": "unknown"}}

        # Return SSE for `openproject` (like FastMCP / kit check stub) and JSON for `mail`
        if srv == "openproject":
            sse = f"event: message\ndata: {json.dumps(payload)}\n\n".encode("utf-8")
            return {
                "ok": True,
                "status": 200,
                "headers": {"Content-Type": "text/event-stream", "Mcp-Session-Id": "sess-op-1"},
                "body_bytes": sse,
            }
        return {
            "ok": True,
            "status": 200,
            "headers": {"Content-Type": "application/json", "Mcp-Session-Id": "sess-mail-1"},
            "body_bytes": json.dumps(payload).encode("utf-8"),
        }


@pytest.mark.asyncio
async def test_lazy_mcp_handles_large_500kb_catalog_without_context_bloat() -> None:
    # Build 260 tools (~500 KB of schemas) across 2 servers
    large_tools = [
        {
            "name": f"work_package_action_{i}",
            "description": f"Manage OpenProject work package action #{i} " + ("x" * 150),
            "inputSchema": {
                "type": "object",
                "properties": {f"param_{j}": {"type": "string", "description": "d" * 120} for j in range(10)},
                "required": ["param_0"],
            },
        }
        for i in range(250)
    ]
    large_tools.append(
        {
            "name": "close_tracking_case",
            "description": "Close an interconnection tracking case in OpenProject.",
            "inputSchema": {
                "type": "object",
                "properties": {"case_id": {"type": "string"}, "resolution": {"type": "string"}},
                "required": ["case_id"],
            },
        }
    )
    mail_tools = [
        {
            "name": "send_email",
            "description": "Send a reply email to an applicant or SOC.",
            "inputSchema": {"type": "object", "properties": {"to": {"type": "string"}, "body": {"type": "string"}}},
        }
    ]

    session = FakeSession(
        mcp_servers=[
            {"name": "openproject", "url": "http://127.0.0.1:8001/mcp/"},
            {"name": "mail", "url": "http://127.0.0.1:8002/mcp/"},
        ],
        tools_by_server={"openproject": large_tools, "mail": mail_tools},
    )

    registry = LazyMCPRegistry(session)  # type: ignore[arg-type]
    stats = await registry.discover_all()
    assert stats["servers"] == 2
    assert stats["tools"] == 252
    assert stats["errors"] == {}

    # Compact summary must stay tiny (< 4 KB) despite ~500 KB raw catalog!
    summary = registry.compact_catalog_summary()
    assert len(summary) < 4000
    assert "openproject (251 tools)" in summary
    assert "mail (1 tools)" in summary

    # mcp_find locates exact tool
    hits = registry.mcp_find("close tracking case")
    assert hits[0]["server"] == "openproject"
    assert hits[0]["tool"] == "close_tracking_case"

    # mcp_schema fetches only the single requested schema
    schema = registry.mcp_schema("openproject", "close_tracking_case")
    assert schema["ok"] is True
    assert "case_id" in schema["inputSchema"]["properties"]

    # mcp_call executes over SSE & JSON servers
    res = await registry.mcp_call("openproject", "close_tracking_case", {"case_id": "PXA-2024-0002"})
    assert res["ok"] is True
    assert "EXECUTED:openproject.close_tracking_case" in res["output"]
