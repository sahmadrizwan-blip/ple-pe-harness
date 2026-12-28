#!/usr/bin/env python3
"""PLE Competition Serve Entrypoint (WebSocket JSON v1 on 0.0.0.0:$PORT)."""

from __future__ import annotations

import asyncio
import sys

from harness.engine import EngineConfig, PEEngine
from harness.llm_client import LLMClient, ModelConfig
from harness.overlay import HarnessOverlay
from harness.protocol import Session, serve_forever


async def solve_task(session: Session) -> str:
    """Runs one PLE task through the 6-phase PE state machine."""
    llm = LLMClient(config=ModelConfig.from_env())
    overlay = HarnessOverlay.load()
    config = EngineConfig.from_env(overlay=overlay)
    try:
        engine = PEEngine(session=session, llm=llm, config=config, overlay=overlay)
        return await engine.run()
    finally:
        await llm.aclose()


def main() -> None:
    try:
        asyncio.run(serve_forever(solve_task))
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    main()
