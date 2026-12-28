"""Lazy MCP Discovery (`mcp_find`, `mcp_schema`, `mcp_call`) over WebSocket `http` proxy.

Prevents 500 KB / 500-tool enterprise MCP catalogs from bloating LLM context
or tripping OpenAI's 128-tool cap. Supports Streamable HTTP JSON-RPC with both
`application/json` and `text/event-stream` (FastMCP / kit check stub) responses.
"""

from __future__ import annotations

import asyncio
import dataclasses
import itertools
import json
import re
from typing import Any

from .protocol import Session

MCP_PROTOCOL_VERSION = "2025-06-18"
DEFAULT_HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream",
    "MCP-Protocol-Version": MCP_PROTOCOL_VERSION,
}


@dataclasses.dataclass
class MCPToolEntry:
    server: str
    name: str
    description: str
    input_schema: dict[str, Any]


def _parse_mcp_http_body(body_bytes: bytes, content_type: str = "") -> list[dict[str, Any]]:
    """Parses JSON or SSE (`text/event-stream`) JSON-RPC responses from an MCP server."""
    text = body_bytes.decode("utf-8", errors="replace").strip()
    if not text:
        return []

    if "event-stream" in content_type.lower() or text.startswith("event:") or text.startswith("data:"):
        messages: list[dict[str, Any]] = []
        data_lines: list[str] = []
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                if data_lines:
                    payload = "\n".join(data_lines)
                    data_lines.clear()
                    _append_jsonrpc(messages, payload)
                continue
            if line.startswith("data:"):
                data_lines.append(line[5:].strip())
        if data_lines:
            _append_jsonrpc(messages, "\n".join(data_lines))
        return messages

    messages = []
    _append_jsonrpc(messages, text)
    return messages


def _append_jsonrpc(out: list[dict[str, Any]], payload: str) -> None:
    if not payload or payload == "[DONE]":
        return
    try:
        parsed = json.loads(payload)
    except ValueError:
        return
    if isinstance(parsed, dict):
        out.append(parsed)
    elif isinstance(parsed, list):
        out.extend(item for item in parsed if isinstance(item, dict))


def _header_get(headers: dict[str, Any] | None, name: str) -> str:
    if not isinstance(headers, dict):
        return ""
    target = name.lower()
    for k, v in headers.items():
        if str(k).lower() == target:
            return str(v)
    return ""


class MCPHTTPError(RuntimeError):
    """Raised when an MCP server returns an HTTP >= 400 status."""

    def __init__(self, server: str, status: int, snippet: str):
        super().__init__(f"MCP server '{server}' HTTP {status}: {snippet}")
        self.server = server
        self.status = status
        self.snippet = snippet


class LazyMCPRegistry:
    """Discovers, indexes, and invokes MCP tools lazily over `Session.http`."""

    def __init__(self, session: Session, startup_retry_delay_sec: float = 0.5):
        self.session = session
        self.startup_retry_delay_sec = max(0.0, float(startup_retry_delay_sec))
        self._servers: dict[str, str] = {}
        for srv in session.mcp_servers:
            name = str(srv.get("name") or "").strip()
            url = str(srv.get("url") or "").strip()
            if name and url:
                self._servers[name] = url
        self._session_ids: dict[str, str] = {}
        self._rpc_ids = itertools.count(1)
        self._tools: dict[tuple[str, str], MCPToolEntry] = {}
        self._server_errors: dict[str, str] = {}
        self.discovered = False

    @property
    def server_names(self) -> list[str]:
        return sorted(self._servers.keys())

    @property
    def tool_count(self) -> int:
        return len(self._tools)

    async def _rpc(
        self,
        server: str,
        method: str,
        params: dict[str, Any] | None = None,
        is_notification: bool = False,
        timeout_sec: int = 60,
    ) -> dict[str, Any]:
        url = self._servers[server]
        headers = dict(DEFAULT_HEADERS)
        if server in self._session_ids:
            headers["Mcp-Session-Id"] = self._session_ids[server]

        rpc_id = None if is_notification else next(self._rpc_ids)
        body: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if rpc_id is not None:
            body["id"] = rpc_id
        if params is not None:
            body["params"] = params

        resp = await self.session.http(
            "POST",
            url,
            headers=headers,
            body=json.dumps(body, separators=(",", ":")),
            timeout_sec=timeout_sec,
        )
        resp_headers = resp.get("headers") or {}
        sid = _header_get(resp_headers, "Mcp-Session-Id")
        if sid:
            self._session_ids[server] = sid

        status = int(resp.get("status") or 0)
        if status >= 400:
            snippet = (resp.get("body_bytes") or b"").decode("utf-8", errors="replace")[:300]
            raise MCPHTTPError(server, status, snippet)

        if is_notification:
            return {}

        ctype = _header_get(resp_headers, "Content-Type")
        msgs = _parse_mcp_http_body(resp.get("body_bytes") or b"", ctype)
        truncated = bool(resp.get("truncated", False))
        for m in msgs:
            if rpc_id is None or m.get("id") == rpc_id:
                if "error" in m and m["error"] is not None:
                    raise RuntimeError(f"MCP error from '{server}.{method}': {m['error']}")
                res_obj = m.get("result") if isinstance(m.get("result"), dict) else {"value": m.get("result")}
                if truncated:
                    res_obj = dict(res_obj)
                    res_obj["_http_truncated"] = True
                return res_obj
        if msgs:
            first = msgs[0]
            if "error" in first and first["error"] is not None:
                raise RuntimeError(f"MCP error from '{server}.{method}': {first['error']}")
            res_obj = first.get("result") if isinstance(first.get("result"), dict) else {"value": first.get("result")}
            if truncated:
                res_obj = dict(res_obj)
                res_obj["_http_truncated"] = True
            return res_obj
        if truncated:
            return {"_http_truncated": True}
        return {}

    async def _initialize_server(self, server: str) -> None:
        """Runs MCP 2025-06-18 `initialize` + `notifications/initialized` handshake."""
        await self._rpc(
            server,
            "initialize",
            {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "ple-pe-harness", "version": "1.0.0"},
            },
        )
        try:
            await self._rpc(server, "notifications/initialized", {}, is_notification=True)
        except Exception:  # noqa: BLE001
            pass

    async def _discover_server(self, server: str) -> None:
        last_exc: Exception | None = None
        for attempt in range(2):
            try:
                await self._initialize_server(server)
                cursor: str | None = None
                for _ in range(25):  # Guard against infinite pagination
                    params: dict[str, Any] = {"cursor": cursor} if cursor else {}
                    res = await self._rpc(server, "tools/list", params)
                    tools = res.get("tools")
                    if isinstance(tools, list):
                        for t in tools:
                            if not isinstance(t, dict) or not t.get("name"):
                                continue
                            tname = str(t["name"])
                            self._tools[(server, tname)] = MCPToolEntry(
                                server=server,
                                name=tname,
                                description=str(t.get("description") or "").strip(),
                                input_schema=t.get("inputSchema") if isinstance(t.get("inputSchema"), dict) else {},
                            )
                    next_cursor = res.get("nextCursor")
                    if not next_cursor or next_cursor == cursor:
                        break
                    cursor = str(next_cursor)
                self._server_errors.pop(server, None)
                return
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                self._session_ids.pop(server, None)
                if attempt == 0 and self.startup_retry_delay_sec > 0:
                    await asyncio.sleep(self.startup_retry_delay_sec)
        if last_exc is not None:
            self._server_errors[server] = f"{type(last_exc).__name__}: {last_exc}"

    async def discover_all(self) -> dict[str, Any]:
        """Concurrently discovers all configured MCP servers and builds the lazy index."""
        if not self._servers:
            self.discovered = True
            return {"servers": 0, "tools": 0, "errors": {}}

        await asyncio.gather(*(self._discover_server(s) for s in self.server_names))
        self.discovered = True
        return {
            "servers": len(self._servers),
            "tools": len(self._tools),
            "errors": dict(self._server_errors),
        }

    def compact_catalog_summary(self, max_chars: int = 4000) -> str:
        """Returns a compact server-grouped summary suitable for the system/triage prompt."""
        if not self._servers:
            return "No MCP servers configured for this task."

        by_server: dict[str, list[str]] = {s: [] for s in self.server_names}
        for (srv, tname) in sorted(self._tools):
            by_server.setdefault(srv, []).append(tname)

        lines = [
            f"MCP Catalog ({len(self._servers)} servers, {len(self._tools)} tools total; use `mcp_find`, `mcp_schema`, `mcp_call`):"
        ]
        for srv in self.server_names:
            names = by_server.get(srv, [])
            if srv in self._server_errors and not names:
                lines.append(f"- {srv}: [discovery warning: {self._server_errors[srv][:120]}]")
                continue
            preview = ", ".join(names[:12])
            more = f" (+{len(names) - 12} more)" if len(names) > 12 else ""
            lines.append(f"- {srv} ({len(names)} tools): {preview}{more}")

        text = "\n".join(lines)
        if len(text) > max_chars:
            text = text[: max_chars - 30] + "\n...[use mcp_find to search]"
        return text

    def mcp_find(self, query: str = "", server: str | None = None, limit: int = 15) -> list[dict[str, str]]:
        """Searches the in-memory MCP index by keyword/regex without touching context."""
        cap = max(1, min(int(limit or 15), 50))
        tokens = [tok.lower() for tok in re.split(r"\s+", (query or "").strip()) if tok]

        scored: list[tuple[int, MCPToolEntry]] = []
        for entry in self._tools.values():
            if server and entry.server != server:
                continue
            hay_name = entry.name.lower()
            hay_desc = entry.description.lower()
            if not tokens:
                scored.append((1, entry))
                continue
            score = 0
            for tok in tokens:
                if tok in hay_name:
                    score += 3
                if tok in hay_desc:
                    score += 1
            if score > 0:
                scored.append((score, entry))

        scored.sort(key=lambda pair: (-pair[0], pair[1].server, pair[1].name))
        return [
            {
                "server": e.server,
                "tool": e.name,
                "description": e.description[:220],
            }
            for _, e in scored[:cap]
        ]

    def mcp_schema(self, server: str, tool_name: str) -> dict[str, Any]:
        """Returns the full JSON inputSchema for a single MCP tool on demand."""
        entry = self._tools.get((server, tool_name))
        if entry is None:
            # Fallback: allow unique tool_name match across servers if server was omitted/mistyped.
            matches = [e for e in self._tools.values() if e.name == tool_name]
            if len(matches) == 1:
                entry = matches[0]
            else:
                return {
                    "ok": False,
                    "error": f"Tool '{tool_name}' not found on server '{server}'. Use mcp_find first.",
                }
        return {
            "ok": True,
            "server": entry.server,
            "tool": entry.name,
            "description": entry.description,
            "inputSchema": entry.input_schema,
        }

    async def mcp_call(
        self,
        server: str,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
        timeout_sec: int = 120,
    ) -> dict[str, Any]:
        """Invokes an MCP tool via WebSocket `http` proxy and returns normalized output."""
        if server not in self._servers:
            matches = [e for e in self._tools.values() if e.name == tool_name]
            if len(matches) == 1:
                server = matches[0].server
            else:
                return {"ok": False, "error": f"Unknown MCP server '{server}'. Available: {self.server_names}"}

        if server not in self._session_ids:
            # Lazily initialize with full `initialize` + `notifications/initialized` handshake
            try:
                await self._initialize_server(server)
            except Exception:  # noqa: BLE001
                pass

        try:
            res = await self._rpc(
                server,
                "tools/call",
                {"name": tool_name, "arguments": arguments or {}},
                timeout_sec=timeout_sec,
            )
        except MCPHTTPError as exc:
            # Auto-recover from expired/stale `Mcp-Session-Id` (HTTP 400/404)
            if exc.status in (400, 404):
                self._session_ids.pop(server, None)
                try:
                    await self._initialize_server(server)
                    res = await self._rpc(
                        server,
                        "tools/call",
                        {"name": tool_name, "arguments": arguments or {}},
                        timeout_sec=timeout_sec,
                    )
                except Exception as retry_exc:  # noqa: BLE001
                    return {"ok": False, "server": server, "tool": tool_name, "error": str(retry_exc)}
            else:
                return {"ok": False, "server": server, "tool": tool_name, "error": str(exc)}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "server": server, "tool": tool_name, "error": str(exc)}

        http_truncated = bool(res.pop("_http_truncated", False))
        is_err = bool(res.get("isError", False))
        content = res.get("content")
        texts: list[str] = []
        if isinstance(content, list):
            for block in content:
                if isinstance(block, dict):
                    if block.get("type") == "text" and isinstance(block.get("text"), str):
                        texts.append(block["text"])
                    else:
                        texts.append(json.dumps(block, ensure_ascii=False))
                else:
                    texts.append(str(block))
        elif content is not None:
            texts.append(json.dumps(content, ensure_ascii=False))
        else:
            texts.append(json.dumps(res, ensure_ascii=False))

        out_payload: dict[str, Any] = {
            "ok": not is_err,
            "server": server,
            "tool": tool_name,
            "output": "\n".join(texts),
        }
        if http_truncated:
            out_payload["truncated"] = True
            out_payload["warning"] = "HTTP response was truncated at 10 MB protocol limit."
        return out_payload
