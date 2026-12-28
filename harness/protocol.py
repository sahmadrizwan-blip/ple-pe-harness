"""Exact PLE Serve WebSocket Protocol v1 server and Session client.

Implements `docs/protocol.md` and `kit/protocol.py` limits strictly:
- Max 8 in-flight requests enforced via `asyncio.Semaphore(MAX_IN_FLIGHT)`
- 16 MiB frame guard (`MAX_FRAME_BYTES`) on both send and receive
- Strict JSON serialization (`allow_nan=False`, no NUL bytes or lone surrogates)
- Chunked `write_file` (> 4 MiB split via `append=True`, each <= 10 MB)
- 10 s graceful `cancel` handling (aborts pending requests, lets solver flush
  best feasible state, and guarantees a `done` frame within the grace window)
"""

from __future__ import annotations

import asyncio
import base64
import itertools
import json
import math
import os
import signal
import sys
import time
from typing import Any, Awaitable, Callable

from websockets.asyncio.server import serve as ws_serve
from websockets.exceptions import ConnectionClosed

PROTOCOL_VERSION = 1
DEFAULT_PORT = 8765
MAX_FRAME_BYTES = 16 << 20        # 16 MiB
MAX_IN_FLIGHT = 8                 # protocol.MAX_IN_FLIGHT
CANCEL_GRACE_SEC = 10             # protocol.CANCEL_GRACE_SEC
DEFAULT_EXEC_TIMEOUT_SEC = 120
MAX_EXEC_TIMEOUT_SEC = 600
MAX_OUTPUT_BYTES = 100_000
MAX_READ_BYTES = 10_000_000
MAX_HTTP_BYTES = 10_000_000
MAX_WRITE_BYTES = 10_000_000
WRITE_CHUNK_BYTES = 4 << 20       # 4 MiB chunks for safe base64 framing (< 16 MiB)
MAX_ID_CHARS = 128
MAX_LOG_CHARS = 20_000
MAX_FINAL_CHARS = 950_000         # Safely under 1 MiB final_message cap
MAX_COUNT = 2**53 - 1
HTTP_METHODS = frozenset({"GET", "POST", "DELETE", "PUT", "PATCH", "HEAD", "OPTIONS"})


class Cancelled(Exception):
    """Raised when the evaluator cancels the task or closes the WebSocket."""


class ProtocolValidationError(ValueError):
    """Raised when an outgoing or incoming frame violates protocol v1 rules."""


class TaskError(Exception):
    """Raised when the evaluator returns `ok: false` for a protocol request."""


def _validate_clean_text(name: str, value: str, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise ProtocolValidationError(f"{name} must be a string")
    if not allow_empty and not value:
        raise ProtocolValidationError(f"{name} must be non-empty")
    if "\x00" in value:
        raise ProtocolValidationError(f"{name} contains a NUL byte")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ProtocolValidationError(f"{name} contains an unpaired surrogate") from exc
    return value


def _sanitize_text(value: str) -> str:
    """Strips NUL bytes and replaces unpaired UTF-16 surrogates so strict UTF-8 framing never crashes."""
    cleaned = str(value).replace("\x00", "")
    try:
        cleaned.encode("utf-8")
        return cleaned
    except UnicodeEncodeError:
        return cleaned.encode("utf-8", errors="replace").decode("utf-8")


def _clamp_timeout(timeout_sec: int | float | None, limit: int = MAX_EXEC_TIMEOUT_SEC) -> int:
    if timeout_sec is None:
        return min(DEFAULT_EXEC_TIMEOUT_SEC, limit)
    if isinstance(timeout_sec, bool) or not isinstance(timeout_sec, (int, float)) or not math.isfinite(timeout_sec):
        raise ProtocolValidationError("timeout_sec must be a finite number")
    return max(1, min(int(timeout_sec), limit))


def _clamp_count(value: int | float | None) -> int:
    if value is None:
        return 0
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ProtocolValidationError("usage count must be a finite whole number")
    iv = int(value)
    return max(0, min(iv, MAX_COUNT))


def serialize_frame(message: dict[str, Any]) -> str:
    """Strictly serializes a protocol frame and enforces the 16 MiB byte limit."""
    if not isinstance(message, dict):
        raise ProtocolValidationError("frame must be a JSON object")
    try:
        frame = json.dumps(message, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    except (TypeError, ValueError) as exc:
        raise ProtocolValidationError(f"frame is not strict JSON: {exc}") from exc
    encoded = frame.encode("utf-8", errors="strict")
    if len(encoded) > MAX_FRAME_BYTES:
        raise ProtocolValidationError(
            f"frame size {len(encoded)} bytes exceeds MAX_FRAME_BYTES ({MAX_FRAME_BYTES})"
        )
    return frame


def parse_incoming_frame(raw: Any) -> dict[str, Any]:
    """Strictly parses an incoming WebSocket frame from the evaluator."""
    if not isinstance(raw, str):
        raise ProtocolValidationError("incoming frame must be UTF-8 text")
    if len(raw.encode("utf-8", errors="surrogatepass")) > MAX_FRAME_BYTES:
        raise ProtocolValidationError("incoming frame exceeds MAX_FRAME_BYTES")

    def _reject_constant(token: str) -> None:
        raise ProtocolValidationError(f"non-standard JSON constant: {token}")

    try:
        data = json.loads(raw, parse_constant=_reject_constant)
    except ValueError as exc:
        raise ProtocolValidationError(f"invalid JSON frame: {exc}") from exc
    if not isinstance(data, dict):
        raise ProtocolValidationError("incoming frame must be a JSON object")
    return data


class Session:
    """One PLE task session over WebSocket Protocol v1.

    Supports up to `MAX_IN_FLIGHT` (8) concurrent requests via an internal
    semaphore so a 9th request never stalls the evaluator's frame reader.
    """

    def __init__(self, ws: Any, task: dict[str, Any]):
        self.ws = ws
        self.task = task
        self.session_id: str = str(task.get("session") or "")
        self.instruction: str = str(task.get("instruction") or "")
        self.workdir: str = str(task.get("workdir") or "/app")
        limits = task.get("limits")
        self.limits: dict[str, Any] = limits if isinstance(limits, dict) else {}
        servers = task.get("mcp_servers")
        self.mcp_servers: list[dict[str, Any]] = (
            [s for s in servers if isinstance(s, dict)] if isinstance(servers, list) else []
        )

        budget = self.limits.get("agent_timeout_sec")
        self.start_time = time.monotonic()
        self.deadline: float | None = (
            self.start_time + float(budget)
            if isinstance(budget, (int, float)) and not isinstance(budget, bool) and budget > 0
            else None
        )
        self.exec_timeout_limit: int = _clamp_timeout(
            self.limits.get("exec_timeout_sec", MAX_EXEC_TIMEOUT_SEC),
            MAX_EXEC_TIMEOUT_SEC,
        )

        self.final_message: str = ""
        self.cancelled = asyncio.Event()
        self.cancel_reason: str = ""
        self._ended = False
        self._ids = itertools.count(1)
        self._waiting: dict[str, asyncio.Future[dict[str, Any]]] = {}
        self._send_lock = asyncio.Lock()
        self._inflight_sem = asyncio.Semaphore(MAX_IN_FLIGHT)
        self._in_flight_count = 0
        self.max_observed_in_flight = 0

    def time_left(self) -> float | None:
        """Returns remaining seconds before `agent_timeout_sec`, or None."""
        if self.deadline is None:
            return None
        return self.deadline - time.monotonic()

    def elapsed_sec(self) -> float:
        return time.monotonic() - self.start_time

    async def _send_raw(self, frame: str) -> None:
        async with self._send_lock:
            await self.ws.send(frame)

    async def send_note(self, message: dict[str, Any]) -> None:
        """Sends a one-way frame (`log`, `usage`, `done`, `error`) without taking a slot."""
        frame = serialize_frame(message)
        try:
            await self._send_raw(frame)
        except ConnectionClosed:
            self.cancelled.set()

    async def _read_loop(self) -> None:
        """Reads evaluator frames (`result` and `cancel`) until closed."""
        try:
            async for raw in self.ws:
                try:
                    msg = parse_incoming_frame(raw)
                except ProtocolValidationError as exc:
                    print(f"[ple-protocol] skipped invalid incoming frame: {exc}", file=sys.stderr, flush=True)
                    continue

                mtype = msg.get("type")
                if mtype == "result":
                    rid = msg.get("id")
                    if isinstance(rid, str) and rid in self._waiting:
                        fut = self._waiting.pop(rid)
                        if not fut.done():
                            fut.set_result(msg)
                elif mtype == "cancel":
                    self.cancel_reason = str(msg.get("reason") or "cancel")
                    break
        except ConnectionClosed:
            pass
        except Exception as exc:  # noqa: BLE001
            print(f"[ple-protocol] reader error: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        finally:
            self.cancelled.set()
            for fut in list(self._waiting.values()):
                if not fut.done():
                    fut.set_exception(Cancelled(self.cancel_reason or "connection closed"))
            self._waiting.clear()

    async def request(self, kind: str, **fields: Any) -> dict[str, Any]:
        """Sends one protocol request under the `MAX_IN_FLIGHT` semaphore."""
        if self.cancelled.is_set():
            raise Cancelled(self.cancel_reason or "cancelled")

        async with self._inflight_sem:
            if self.cancelled.is_set():
                raise Cancelled(self.cancel_reason or "cancelled")

            rid = f"r{next(self._ids)}"
            if len(rid) > MAX_ID_CHARS:
                raise ProtocolValidationError("request id exceeds MAX_ID_CHARS")

            payload: dict[str, Any] = {"type": kind, "id": rid}
            for k, v in fields.items():
                if v is not None:
                    payload[k] = v

            frame = serialize_frame(payload)
            fut: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
            self._waiting[rid] = fut
            self._in_flight_count += 1
            if self._in_flight_count > self.max_observed_in_flight:
                self.max_observed_in_flight = self._in_flight_count

            try:
                try:
                    await self._send_raw(frame)
                except ConnectionClosed:
                    self.cancelled.set()
                    if fut.done() and not fut.cancelled():
                        fut.exception()
                    raise Cancelled("connection closed") from None
                return await fut
            finally:
                self._in_flight_count -= 1
                self._waiting.pop(rid, None)

    async def exec(self, command: str, timeout_sec: int = DEFAULT_EXEC_TIMEOUT_SEC) -> dict[str, Any]:
        """Runs `bash -c <command>` inside the task container in `workdir`."""
        cmd = _validate_clean_text("command", command)
        t_sec = _clamp_timeout(timeout_sec, self.exec_timeout_limit)
        res = await self.request("exec", command=cmd, timeout_sec=t_sec)
        if not res.get("ok", True):
            raise TaskError(str(res.get("error") or "exec failed"))
        return res

    async def read_file_info(self, path: str) -> tuple[bytes, bool, int]:
        """Reads a file from the task container, returning `(data, truncated, reported_size)`."""
        p = _validate_clean_text("path", path)
        res = await self.request("read_file", path=p)
        if not res.get("ok", True):
            raise TaskError(str(res.get("error") or f"read_file failed: {p}"))
        b64 = res.get("content_b64") or ""
        data = base64.b64decode(b64)
        truncated = bool(res.get("truncated", False))
        size = int(res.get("size") if isinstance(res.get("size"), int) else len(data))
        return data, truncated, size

    async def read_file(self, path: str) -> bytes:
        """Reads a file from the task container (up to 10 MB)."""
        data, _, _ = await self.read_file_info(path)
        return data

    async def write_file(self, path: str, content: bytes | str, append: bool = False) -> int:
        """Writes bytes or UTF-8 text to the task container, auto-chunking > 4 MiB."""
        p = _validate_clean_text("path", path)
        data = content.encode("utf-8") if isinstance(content, str) else bytes(content)
        if not data:
            res = await self.request(
                "write_file",
                path=p,
                content_b64="",
                append=bool(append),
            )
            if not res.get("ok", True):
                raise TaskError(str(res.get("error") or f"write_file failed: {p}"))
            return 0

        written = 0
        offset = 0
        first = True
        while offset < len(data):
            chunk = data[offset : offset + WRITE_CHUNK_BYTES]
            res = await self.request(
                "write_file",
                path=p,
                content_b64=base64.b64encode(chunk).decode("ascii"),
                append=bool(append) if first else True,
            )
            if not res.get("ok", True):
                raise TaskError(str(res.get("error") or f"write_file failed: {p}"))
            written += len(chunk)
            offset += len(chunk)
            first = False
        return written

    async def http(
        self,
        method: str,
        url: str,
        headers: dict[str, str] | None = None,
        body: bytes | str | None = None,
        timeout_sec: int = DEFAULT_EXEC_TIMEOUT_SEC,
    ) -> dict[str, Any]:
        """Proxies an HTTP request to one of the task's `mcp_servers`."""
        m = method.upper().strip()
        if m not in HTTP_METHODS:
            raise ProtocolValidationError(f"unsupported HTTP method: {m}")
        u = _validate_clean_text("url", url)
        clean_headers: dict[str, str] = {}
        if headers:
            for k, v in headers.items():
                clean_headers[_validate_clean_text("header key", str(k))] = _validate_clean_text(
                    "header val", str(v), allow_empty=True
                )
        body_bytes = b""
        if isinstance(body, str):
            body_bytes = body.encode("utf-8")
        elif isinstance(body, (bytes, bytearray)):
            body_bytes = bytes(body)
        if len(body_bytes) > MAX_HTTP_BYTES:
            raise ProtocolValidationError(f"http body exceeds {MAX_HTTP_BYTES} bytes")

        t_sec = _clamp_timeout(timeout_sec, self.exec_timeout_limit)
        res = await self.request(
            "http",
            method=m,
            url=u,
            headers=clean_headers or None,
            body_b64=base64.b64encode(body_bytes).decode("ascii") if body_bytes else None,
            timeout_sec=t_sec,
        )
        if not res.get("ok", True):
            raise TaskError(str(res.get("error") or f"http failed: {u}"))
        raw_b64 = res.get("body_b64") or ""
        res["body_bytes"] = base64.b64decode(raw_b64) if raw_b64 else b""
        return res

    async def log(self, text: str) -> None:
        """Emits a `log` note frame (truncated to `MAX_LOG_CHARS`)."""
        clean = _sanitize_text(text)
        if len(clean) > MAX_LOG_CHARS:
            clean = clean[: MAX_LOG_CHARS - 20] + "\n...[truncated]"
        await self.send_note({"type": "log", "text": clean})

    async def usage(
        self,
        model: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        cache_read_tokens: int = 0,
    ) -> None:
        """Emits a `usage` note frame with protocol-clamped whole counts."""
        await self.send_note(
            {
                "type": "usage",
                "model": _sanitize_text(str(model or ""))[:200],
                "input_tokens": _clamp_count(input_tokens),
                "output_tokens": _clamp_count(output_tokens),
                "cache_read_tokens": _clamp_count(cache_read_tokens),
            }
        )

    async def done(self, final_message: str) -> None:
        """Emits the terminal `done` frame (guaranteed at most once)."""
        if self._ended:
            return
        self._ended = True
        clean = _sanitize_text(final_message or self.final_message or "Completed.")
        if len(clean) > MAX_FINAL_CHARS:
            clean = clean[: MAX_FINAL_CHARS - 40] + "\n\n[truncated to protocol limit]"
        await self.send_note({"type": "done", "final_message": clean})

    async def error(self, message: str) -> None:
        """Emits the terminal `error` frame (guaranteed at most once)."""
        if self._ended:
            return
        self._ended = True
        clean = _sanitize_text(message or "unknown harness error")[:MAX_LOG_CHARS]
        await self.send_note({"type": "error", "message": clean})


SolveFn = Callable[[Session], Awaitable[str | None]]


async def handle_connection(
    ws: Any,
    solve: SolveFn,
    cancel_grace_sec: float = CANCEL_GRACE_SEC,
) -> None:
    """Handles one evaluator WebSocket connection from `task` to `done`/`error`."""
    try:
        first_raw = await ws.recv()
    except ConnectionClosed:
        return

    try:
        task = parse_incoming_frame(first_raw)
    except ProtocolValidationError as exc:
        await ws.send(serialize_frame({"type": "error", "message": f"invalid task frame: {exc}"}))
        return

    if task.get("type") != "task" or not isinstance(task.get("instruction"), str):
        await ws.send(serialize_frame({"type": "error", "message": "expected initial task frame"}))
        return

    session = Session(ws, task)
    reader = asyncio.create_task(session._read_loop(), name="ple-ws-reader")
    solver = asyncio.create_task(solve(session), name="ple-solver")

    # Wait until either the solver finishes OR cancel/socket close arrives.
    cancel_waiter = asyncio.create_task(session.cancelled.wait(), name="ple-cancel-wait")
    try:
        done_tasks, _ = await asyncio.wait(
            {solver, cancel_waiter},
            return_when=asyncio.FIRST_COMPLETED,
        )

        if solver in done_tasks:
            try:
                result_msg = solver.result()
                final_text = result_msg if isinstance(result_msg, str) and result_msg.strip() else session.final_message
                await session.done(final_text or "Completed.")
            except Cancelled:
                await session.done(session.final_message or "Task cancelled; partial deliverables preserved on disk.")
            except Exception as exc:  # noqa: BLE001
                await session.log(f"[harness-error] {type(exc).__name__}: {exc}")
                if session.final_message:
                    await session.done(session.final_message)
                else:
                    await session.error(f"{type(exc).__name__}: {exc}")
        else:
            # Cancelled by evaluator (e.g., 6h timeout): give solver a short grace window
            # (strictly inside CANCEL_GRACE_SEC=10s) to flush final_message, then send `done`.
            solver.cancel()
            grace = max(0.5, min(cancel_grace_sec - 2.0, 5.0))
            try:
                result_msg = await asyncio.wait_for(solver, timeout=grace)
                if isinstance(result_msg, str) and result_msg.strip():
                    session.final_message = result_msg
            except (asyncio.CancelledError, asyncio.TimeoutError, Cancelled):
                pass
            except Exception as exc:  # noqa: BLE001
                print(f"[ple-protocol] solver cleanup error on cancel: {exc}", file=sys.stderr, flush=True)

            await session.done(
                session.final_message
                or "Task stopped on evaluator cancel/timeout; latest verified deliverables remain on disk."
            )
    finally:
        cancel_waiter.cancel()
        reader.cancel()
        if not solver.done():
            solver.cancel()
        await asyncio.gather(cancel_waiter, reader, solver, return_exceptions=True)


async def serve_forever(
    solve: SolveFn,
    host: str = "0.0.0.0",
    port: int | None = None,
    stop_event: asyncio.Event | None = None,
) -> None:
    """Starts the PLE WebSocket v1 server and serves until `stop_event` or SIGTERM."""
    listen_port = int(port if port is not None else os.environ.get("PORT", DEFAULT_PORT))
    stop = stop_event or asyncio.Event()

    loop = asyncio.get_running_loop()
    if stop_event is None:
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, stop.set)
            except NotImplementedError:
                pass

    async def _conn(ws: Any) -> None:
        await handle_connection(ws, solve)

    async with ws_serve(
        _conn,
        host,
        listen_port,
        max_size=MAX_FRAME_BYTES,
        ping_interval=None,
        ping_timeout=None,
    ):
        print(f"[ple-harness] listening on ws://{host}:{listen_port}", file=sys.stderr, flush=True)
        await stop.wait()
