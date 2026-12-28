"""Tests for PLE WebSocket Protocol v1 server, semaphore, 16 MiB guard, strict JSON, and 10 s cancel."""

from __future__ import annotations

import asyncio
import base64
import json
import math
import socket
import time

import pytest
import websockets

from harness.protocol import (
    Cancelled,
    MAX_FRAME_BYTES,
    MAX_IN_FLIGHT,
    ProtocolValidationError,
    Session,
    parse_incoming_frame,
    serialize_frame,
    serve_forever,
)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_strict_json_and_16mib_frame_guard() -> None:
    # Rejects NaN and Infinity
    with pytest.raises(ProtocolValidationError):
        serialize_frame({"type": "log", "text": math.nan})
    with pytest.raises(ProtocolValidationError):
        serialize_frame({"type": "log", "text": math.inf})
    with pytest.raises(ProtocolValidationError):
        parse_incoming_frame('{"type":"result","x":NaN}')

    # Rejects > 16 MiB frame
    huge = "A" * (MAX_FRAME_BYTES + 100)
    with pytest.raises(ProtocolValidationError, match="MAX_FRAME_BYTES"):
        serialize_frame({"type": "log", "text": huge})


@pytest.mark.asyncio
async def test_ws_v1_requests_and_max_8_in_flight_semaphore() -> None:
    port = _free_port()
    stop = asyncio.Event()
    observed_server_max = 0

    async def solve(session: Session) -> str:
        # Fire 20 concurrent exec requests; Session semaphore must cap wire concurrency at 8.
        coros = [session.exec(f"echo {i}", timeout_sec=30) for i in range(20)]
        results = await asyncio.gather(*coros)
        assert len(results) == 20
        assert session.max_observed_in_flight <= MAX_IN_FLIGHT

        # Test read_file, write_file, http, log, usage
        data = await session.read_file("/app/input.txt")
        assert data == b"hello-ple"
        written = await session.write_file("/app/out.txt", "verified-output")
        assert written == len("verified-output")
        http_res = await session.http("POST", "http://127.0.0.1:8000/mcp/", body='{"jsonrpc":"2.0"}')
        assert http_res["status"] == 200
        assert http_res["body_bytes"] == b'{"ok":true}'

        await session.log("all checks passed")
        await session.usage("gemini-4-neon", input_tokens=1200, output_tokens=300, cache_read_tokens=900)
        return "Delivered /app/out.txt"

    server_task = asyncio.create_task(serve_forever(solve, host="127.0.0.1", port=port, stop_event=stop))
    await asyncio.sleep(0.15)

    try:
        async with websockets.connect(f"ws://127.0.0.1:{port}", max_size=MAX_FRAME_BYTES) as ws:
            await ws.send(
                json.dumps(
                    {
                        "type": "task",
                        "protocol": 1,
                        "session": "test-sem",
                        "instruction": "Run parallel checks",
                        "workdir": "/app",
                        "limits": {"agent_timeout_sec": 300, "exec_timeout_sec": 600},
                        "mcp_servers": [{"name": "apps", "url": "http://127.0.0.1:8000/mcp/"}],
                    }
                )
            )

            in_flight = 0
            logs: list[str] = []
            usages: list[dict] = []
            done_msg: dict | None = None
            pending_tasks: set[asyncio.Task] = set()

            async def _reply_delayed(msg: dict) -> None:
                nonlocal in_flight
                await asyncio.sleep(0.02)
                mtype = msg["type"]
                rid = msg["id"]
                if mtype == "exec":
                    reply = {"type": "result", "id": rid, "ok": True, "exit_code": 0, "output": "ok", "truncated": False, "timed_out": False}
                elif mtype == "read_file":
                    reply = {"type": "result", "id": rid, "ok": True, "content_b64": base64.b64encode(b"hello-ple").decode(), "size": 9, "truncated": False}
                elif mtype == "write_file":
                    reply = {"type": "result", "id": rid, "ok": True, "size": len(base64.b64decode(msg["content_b64"]))}
                elif mtype == "http":
                    reply = {"type": "result", "id": rid, "ok": True, "status": 200, "headers": {}, "body_b64": base64.b64encode(b'{"ok":true}').decode(), "truncated": False}
                else:
                    reply = {"type": "result", "id": rid, "ok": False, "error": "unexpected"}
                in_flight -= 1
                await ws.send(json.dumps(reply))

            async for raw in ws:
                frame = json.loads(raw)
                ftype = frame["type"]
                if ftype in ("exec", "read_file", "write_file", "http"):
                    in_flight += 1
                    observed_server_max = max(observed_server_max, in_flight)
                    t = asyncio.create_task(_reply_delayed(frame))
                    pending_tasks.add(t)
                    t.add_done_callback(pending_tasks.discard)
                elif ftype == "log":
                    logs.append(frame["text"])
                elif ftype == "usage":
                    usages.append(frame)
                elif ftype == "done":
                    done_msg = frame
                    break

            if pending_tasks:
                await asyncio.gather(*pending_tasks)

            assert observed_server_max <= MAX_IN_FLIGHT
            assert done_msg is not None
            assert "Delivered /app/out.txt" in done_msg["final_message"]
            assert logs == ["all checks passed"]
            assert usages[0]["cache_read_tokens"] == 900
    finally:
        stop.set()
        await server_task


@pytest.mark.asyncio
async def test_ws_v1_graceful_cancel_within_10s() -> None:
    port = _free_port()
    stop = asyncio.Event()

    async def slow_solve(session: Session) -> str:
        session.final_message = "Partial feasible draft saved at /app/output/submission.zip"
        try:
            # Blocks waiting for an exec that never completes before cancel arrives
            await session.exec("sleep 300", timeout_sec=300)
        except Cancelled:
            return session.final_message
        return "done"

    server_task = asyncio.create_task(serve_forever(slow_solve, host="127.0.0.1", port=port, stop_event=stop))
    await asyncio.sleep(0.15)

    try:
        async with websockets.connect(f"ws://127.0.0.1:{port}", max_size=MAX_FRAME_BYTES) as ws:
            await ws.send(
                json.dumps(
                    {
                        "type": "task",
                        "protocol": 1,
                        "session": "test-cancel",
                        "instruction": "Long task",
                        "workdir": "/app",
                        "limits": {"agent_timeout_sec": 300},
                        "mcp_servers": [],
                    }
                )
            )
            first = json.loads(await ws.recv())
            assert first["type"] == "exec"

            t0 = time.monotonic()
            await ws.send(json.dumps({"type": "cancel", "reason": "timeout"}))
            done_frame = json.loads(await asyncio.wait_for(ws.recv(), timeout=5.0))
            elapsed = time.monotonic() - t0

            assert done_frame["type"] == "done"
            assert "Partial feasible draft" in done_frame["final_message"]
            assert elapsed < 3.0  # Well inside CANCEL_GRACE_SEC = 10 s
    finally:
        stop.set()
        await server_task
