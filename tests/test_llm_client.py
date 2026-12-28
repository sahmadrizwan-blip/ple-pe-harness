"""Tests for multi-backend SSE streaming LLM client, reasoning_content, and model hygiene."""

from __future__ import annotations

import json

import httpx
import pytest

from harness.llm_client import ContextLengthError, LLMClient, ModelConfig


def _sse_body(chunks: list[dict]) -> bytes:
    lines = [f"data: {json.dumps(c)}\n\n" for c in chunks]
    lines.append("data: [DONE]\n\n")
    return "".join(lines).encode("utf-8")


@pytest.mark.asyncio
async def test_sse_streaming_preserves_reasoning_content_and_gemini_extra_content() -> None:
    sse_chunks = [
        {
            "model": "gemini-4-neon",
            "choices": [
                {
                    "delta": {
                        "role": "assistant",
                        "reasoning_content": "Checking NEC 215 voltage drop... ",
                    }
                }
            ],
        },
        {
            "model": "gemini-4-neon",
            "choices": [
                {
                    "delta": {
                        "reasoning_content": "3% limit applies.",
                        "content": "Running calculation.",
                        "tool_calls": [
                            {
                                "index": 0,
                                "id": "call_1",
                                "type": "function",
                                "function": {"name": "bash", "arguments": '{"command":'},
                                "extra_content": {"google": {"thought_signature": "SIG_ABC_123"}},
                            }
                        ],
                    }
                }
            ],
        },
        {
            "model": "gemini-4-neon",
            "choices": [
                {
                    "delta": {
                        "tool_calls": [
                            {
                                "index": 0,
                                "function": {"arguments": '"python3 calc.py"}'},
                            }
                        ]
                    },
                    "finish_reason": "tool_calls",
                }
            ],
            "usage": {
                "prompt_tokens": 2000,
                "completion_tokens": 450,
                "prompt_tokens_details": {"cached_tokens": 1800},
            },
        },
    ]

    seen_payloads: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_payloads.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=_sse_body(sse_chunks),
        )

    cfg = ModelConfig(
        model_api="google-cloud/gemini-4-neon",
        model_name="gemini-4-neon",
        base_url="https://model.example.org/v1",
        api_key="test-key",
        max_tokens=65536,
        reasoning_effort="max",  # Must be clamped to "high" for Gemini 4
        is_claude=False,
        is_gemini=True,
        is_open_weight=False,
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as hc:
        client = LLMClient(config=cfg, http_client=hc)
        resp = await client.chat_stream(
            messages=[{"role": "system", "content": "sys"}, {"role": "user", "content": "hi"}],
            tools=[{"type": "function", "function": {"name": "bash", "parameters": {"type": "object"}}}],
        )

    assert seen_payloads[0]["stream"] is True
    assert seen_payloads[0]["reasoning_effort"] == "high"
    assert "thinkingBudget" not in seen_payloads[0]

    msg = resp.to_message()
    assert msg["reasoning_content"] == "Checking NEC 215 voltage drop... 3% limit applies."
    assert msg["content"] == "Running calculation."
    assert msg["tool_calls"][0]["function"]["name"] == "bash"
    assert msg["tool_calls"][0]["function"]["arguments"] == '{"command":"python3 calc.py"}'
    assert msg["tool_calls"][0]["extra_content"]["google"]["thought_signature"] == "SIG_ABC_123"
    assert resp.usage.input_tokens == 2000
    assert resp.usage.cache_read_tokens == 1800


def test_claude_opus_5_5_parameter_hygiene_and_cache_control() -> None:
    cfg = ModelConfig(
        model_api="google-cloud/claude-opus-5-5",
        model_name="claude-opus-5-5",
        base_url="https://model.example.org/v1",
        api_key="test-key",
        max_tokens=32000,
        reasoning_effort="max",
        is_claude=True,
        is_gemini=False,
        is_open_weight=False,
    )
    client = LLMClient(config=cfg)
    payload = client.build_payload(
        messages=[
            {"role": "system", "content": "PE system prompt"},
            {"role": "user", "content": "Task instruction"},
            {"role": "assistant", "content": "Working"},
            {"role": "user", "content": "Next step"},
        ],
        tools=[{"type": "function", "function": {"name": "bash", "parameters": {"type": "object"}}}],
        temperature=0.2,  # Must be stripped for Claude Opus 5.5
    )

    assert "temperature" not in payload
    assert payload["tool_choice"] == "auto"
    assert payload["max_tokens"] <= 32000
    # Cache control attached to system (0), first user (1), and latest (3)
    assert payload["messages"][0]["content"][0]["cache_control"] == {"type": "ephemeral"}
    assert payload["messages"][1]["content"][0]["cache_control"] == {"type": "ephemeral"}
    assert payload["messages"][3]["content"][0]["cache_control"] == {"type": "ephemeral"}


@pytest.mark.asyncio
async def test_openai_compatible_adaptive_400_and_context_length_error() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        body = json.loads(request.content.decode("utf-8"))
        if calls == 1 and "stream_options" in body:
            return httpx.Response(400, text="Error: unknown parameter 'stream_options'")
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=_sse_body([{"choices": [{"delta": {"content": "ok-from-vllm"}, "finish_reason": "stop"}]}]),
        )

    cfg = ModelConfig(
        model_api="openai-compatible/Qwen4-35B-A3B",
        model_name="Qwen4-35B-A3B",
        base_url="https://tpu-tunnel.example.org/v1",
        api_key="none",
        max_tokens=16000,
        reasoning_effort=None,
        is_claude=False,
        is_gemini=False,
        is_open_weight=True,
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as hc:
        client = LLMClient(config=cfg, http_client=hc)
        resp = await client.chat_stream([{"role": "user", "content": "hello"}])
        assert resp.content == "ok-from-vllm"
        assert calls == 2

    # Verify HTTP 413 raises ContextLengthError
    def handler_413(request: httpx.Request) -> httpx.Response:
        return httpx.Response(413, text="Payload Too Large: exceeds 30MB")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler_413)) as hc:
        client = LLMClient(config=cfg, http_client=hc)
        with pytest.raises(ContextLengthError):
            await client.chat_stream([{"role": "user", "content": "huge"}])


def test_openrouter_zdr_enforcement(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PLE_OPENROUTER_ZDR", raising=False)
    or_cfg = ModelConfig(
        model_api="openai-compatible/meta/muse-ember-1.1:free",
        model_name="meta/muse-ember-1.1:free",
        base_url="https://openrouter.ai/api/v1",
        api_key="test-key",
        max_tokens=16000,
        reasoning_effort=None,
        is_claude=False,
        is_gemini=False,
        is_open_weight=True,
    )
    or_payload = LLMClient(config=or_cfg).build_payload([{"role": "user", "content": "hi"}])
    assert or_payload["provider"] == {"data_collection": "deny"}

    local_cfg = ModelConfig(
        model_api="openai-compatible/qwen4-35b-a3b",
        model_name="qwen4-35b-a3b",
        base_url="https://local-tunnel.trycloudflare.com/v1",
        api_key="test-key",
        max_tokens=16000,
        reasoning_effort=None,
        is_claude=False,
        is_gemini=False,
        is_open_weight=True,
    )
    local_payload = LLMClient(config=local_cfg).build_payload([{"role": "user", "content": "hi"}])
    assert "provider" not in local_payload

    monkeypatch.setenv("PLE_OPENROUTER_ZDR", "1")
    forced_payload = LLMClient(config=local_cfg).build_payload([{"role": "user", "content": "hi"}])
    assert forced_payload["provider"] == {"data_collection": "deny"}

