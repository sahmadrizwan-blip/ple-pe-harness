"""Multi-backend SSE streaming LLM client for PLE.

Supports:
- Official Google-sponsored `google-cloud/*` models (`gemini-4-neon`,
  `gemini-4-carbon`, `gemini-4-hydrogen`, `gemini-4-argon`, `claude-opus-5-5`,
  `glm-5.2`, `gpt-oss-120b`, etc.) via injected `MODEL_BASE_URL` / `MODEL_API_KEY`
- OpenAI-compatible streaming endpoints (Kaggle TPU v5e-8 tunnel, Colab Pro
  vLLM, Modal vLLM/Model API) for `GLM-5.3-Flash`, `Qwen4-35B-A3B`,
  `Qwen3.8-27B`, etc.

Key winning properties:
1. Always uses SSE streaming (`stream: true`) so multi-minute reasoning turns
   never trip the 1,800 s egress proxy idle timeout.
2. Preserves `reasoning_content` / `reasoning` and Gemini `extra_content`
   (thought signatures) across multi-turn tool loops (+5.7 to +6.4 pts on
   open models, mandatory on Gemini 4).
3. Prefix-stable prompt caching + automatic `cache_control: {"type": "ephemeral"}`
   breakpoints for Claude models (up to 4 breakpoints).
4. Strict per-model parameter hygiene (no temperature/top_p/budget_tokens on
   Claude Opus 5.5; no thinkingBudget on Gemini 4; adaptive stripping on HTTP 400).
"""

from __future__ import annotations

import asyncio
import copy
import dataclasses
import json
import os
import random
import re
from typing import Any

import httpx

RETRYABLE_STATUSES = frozenset({408, 429, 500, 502, 503, 504})
RETRY_DELAYS_SEC = (2.0, 5.0, 12.0, 25.0, 45.0)

CONTEXT_FULL_RE = re.compile(
    r"context.?(length|window|size|limit)|maximum context|too many tokens"
    r"|prompt is too long|maximum prompt length"
    r"|(input|prompt|request|messages?)\b[^.]{0,40}(too long|exceed)"
    r"|exceed[^.]{0,40}(token|context)|payload too large|request entity too large",
    re.I,
)
UNSUPPORTED_PARAM_RE = re.compile(
    r"unsupported|unrecogni[sz]ed|unknown|not supported|does not support"
    r"|not (allowed|permitted)|extra (inputs|fields)|unexpected",
    re.I,
)
REASONING_EFFORT_ERR_RE = re.compile(
    r"reasoning[_\s-]?effort|supported efforts|unexpected[^.\n]{0,40}effort"
    r"|invalid[^.\n]{0,40}effort|jinja|chat[_\s-]?template|enable_thinking",
    re.I,
)

# Qwen4-35B-A3B's Jinja chat template strictly accepts ONLY these four values;
# sending `"medium"` or any other string triggers HTTP 500.
QWEN4_ALLOWED_REASONING_EFFORTS = frozenset({"xhigh", "high", "low", "off"})

_UNSET: Any = object()


def is_qwen4_model(model_name: str, model_api: str = "") -> bool:
    """Returns True if `model_name` or `model_api` refers to a Qwen4 model (case-insensitive)."""
    return "qwen4" in (model_name or "").lower() or "qwen4" in (model_api or "").lower()


def sanitize_qwen4_reasoning_effort(effort: str | None) -> str | None:
    """Sanitizes `reasoning_effort` for Qwen4 Jinja templates (`{"xhigh", "high", "low", "off"}`).

    Maps `"medium"` -> `"high"` and returns `None` (omit) for any other unsupported value.
    """
    if effort is None:
        return None
    val = str(effort).strip().lower()
    if not val or val in ("none", "disabled"):
        return None
    if val == "medium":
        return "high"
    if val in QWEN4_ALLOWED_REASONING_EFFORTS:
        return val
    return None

# Standard delta / tool_call fields; any unknown extra fields (such as Gemini's
# `extra_content` thought signatures) are preserved verbatim.
STANDARD_CALL_KEYS = frozenset({"index", "id", "type", "function"})
STANDARD_FN_KEYS = frozenset({"name", "arguments"})
STANDARD_DELTA_KEYS = frozenset({
    "role",
    "content",
    "tool_calls",
    "function_call",
    "refusal",
    "audio",
    "annotations",
    "reasoning_content",
    "reasoning",
})


class LLMError(RuntimeError):
    """Base error for LLM client failures."""

    def __init__(self, message: str, status_code: int | None = None, body: str = ""):
        super().__init__(message)
        self.status_code = status_code
        self.body = body


class ContextLengthError(LLMError):
    """Raised when the provider rejects a request for exceeding context/payload limits."""


@dataclasses.dataclass
class LLMUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0


@dataclasses.dataclass
class LLMResponse:
    """Normalized assistant turn response ready to append to conversation history."""

    role: str = "assistant"
    content: str = ""
    reasoning_content: str | None = None
    tool_calls: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    extra_fields: dict[str, Any] = dataclasses.field(default_factory=dict)
    finish_reason: str = ""
    usage: LLMUsage = dataclasses.field(default_factory=LLMUsage)
    model: str = ""

    def to_message(self) -> dict[str, Any]:
        """Converts response into an OpenAI-compatible assistant message preserving reasoning & extras."""
        msg: dict[str, Any] = {"role": "assistant"}
        msg["content"] = self.content if self.content else (None if self.tool_calls else "")
        if self.reasoning_content:
            msg["reasoning_content"] = self.reasoning_content
        if self.tool_calls:
            msg["tool_calls"] = self.tool_calls
        for k, v in self.extra_fields.items():
            if k not in msg:
                msg[k] = v
        return msg


@dataclasses.dataclass
class ModelConfig:
    """Resolved model connection and capability configuration."""

    model_api: str
    model_name: str
    base_url: str
    api_key: str
    max_tokens: int
    reasoning_effort: str | None
    is_claude: bool
    is_gemini: bool
    is_open_weight: bool
    is_qwen4: bool = False

    def __post_init__(self) -> None:
        if not self.is_qwen4 and is_qwen4_model(self.model_name, self.model_api):
            self.is_qwen4 = True
        if self.is_qwen4 and self.reasoning_effort is not None:
            self.reasoning_effort = sanitize_qwen4_reasoning_effort(self.reasoning_effort)

    @classmethod
    def from_env(cls) -> ModelConfig:
        model_api = os.environ.get("MODEL_API", "").strip()
        model_name = (
            os.environ.get("MODEL_NAME", "").strip()
            or (model_api.split("/", 1)[1] if "/" in model_api else model_api)
            or "gemini-4-neon"
        )
        base_url = (
            os.environ.get("MODEL_BASE_URL")
            or os.environ.get("OPENAI_BASE_URL")
            or "https://api.openai.com/v1"
        ).rstrip("/")
        api_key = (
            os.environ.get("MODEL_API_KEY")
            or os.environ.get("OPENAI_API_KEY")
            or "none"
        )

        low = model_name.lower()
        is_claude = "claude" in low
        is_gemini = "gemini" in low
        is_qwen4 = is_qwen4_model(model_name, model_api)
        is_open_weight = any(k in low for k in ("glm", "qwen", "gpt-oss", "gemma", "llama", "kimi", "inkling", "deepseek"))

        default_max = 32000 if is_claude else (65536 if is_gemini else 32000)
        max_tokens = int(os.environ.get("PLE_MAX_OUTPUT_TOKENS", str(default_max)))
        if is_claude:
            max_tokens = min(max_tokens, 32000)
        elif is_gemini:
            max_tokens = min(max_tokens, 65536)

        effort_env = os.environ.get("PLE_REASONING_EFFORT", "").strip().lower()
        if effort_env in ("none", "disabled") or (effort_env == "off" and not is_qwen4):
            effort: str | None = None
        elif effort_env:
            effort = effort_env
        elif is_claude or "glm" in low:
            effort = "max"
        elif is_gemini or is_qwen4 or "gpt-oss" in low:
            # Qwen4 defaults to "high" (never "xhigh" unless explicitly requested via PLE_REASONING_EFFORT).
            effort = "high"
        else:
            effort = None

        # Gemini 4 rejects `max`; clamp to `high`.
        if is_gemini and effort == "max":
            effort = "high"

        # Qwen4 Jinja template strictly allows {"xhigh", "high", "low", "off"};
        # map "medium" -> "high" and omit any unsupported value.
        if is_qwen4:
            effort = sanitize_qwen4_reasoning_effort(effort)

        return cls(
            model_api=model_api or f"openai-compatible/{model_name}",
            model_name=model_name,
            base_url=base_url,
            api_key=api_key,
            max_tokens=max_tokens,
            reasoning_effort=effort,
            is_claude=is_claude,
            is_gemini=is_gemini,
            is_open_weight=is_open_weight,
            is_qwen4=is_qwen4,
        )


def _apply_claude_cache_control(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Attaches up to 4 ephemeral cache_control breakpoints for Claude models.

    Marks:
    1. System prompt (index 0)
    2. First user message (task instruction)
    3. Latest message with non-empty content (sliding prefix checkpoint)
    """
    cloned = copy.deepcopy(messages)
    targets: list[int] = []
    if cloned:
        targets.append(0)
    if len(cloned) > 1:
        targets.append(1)
    if len(cloned) > 2:
        for idx in range(len(cloned) - 1, 1, -1):
            c = cloned[idx].get("content")
            if (isinstance(c, str) and c) or (isinstance(c, list) and c):
                targets.append(idx)
                break

    for idx in targets[:4]:
        msg = cloned[idx]
        content = msg.get("content")
        if isinstance(content, str) and content:
            msg["content"] = [
                {"type": "text", "text": content, "cache_control": {"type": "ephemeral"}}
            ]
        elif isinstance(content, list) and content:
            last_part = content[-1]
            if isinstance(last_part, dict):
                last_part["cache_control"] = {"type": "ephemeral"}
    return cloned


def _merge_extra(target: dict[str, Any], key: str, value: Any) -> None:
    """Merges streamed non-standard fields (e.g. Gemini `extra_content`)."""
    if value is None:
        return
    if key not in target:
        target[key] = copy.deepcopy(value)
    elif isinstance(target[key], dict) and isinstance(value, dict):
        for k, v in value.items():
            _merge_extra(target[key], k, v)
    elif isinstance(target[key], str) and isinstance(value, str):
        target[key] += value
    else:
        target[key] = copy.deepcopy(value)


_THINK_RE = re.compile(r"<think>(.*?)</think>", re.S | re.I)
_TOOL_CALL_TAG_RE = re.compile(r"<tool_call>\s*(.*?)\s*</tool_call>", re.S | re.I)
_FUNCTION_TAG_RE = re.compile(r"<function=([A-Za-z0-9_.:-]+)\s*>(.*?)</function>", re.S | re.I)
_PARAM_TAG_RE = re.compile(r"<parameter=([A-Za-z0-9_.:-]+)\s*>(.*?)</parameter>", re.S | re.I)


def _extract_inline_think(text: str) -> tuple[str, str | None]:
    """Extracts inline `<think>...</think>` blocks if the server did not split `reasoning_content`."""
    if "<think>" not in text.lower():
        return text, None
    thinks: list[str] = []

    def _collect(m: re.Match[str]) -> str:
        thinks.append(m.group(1).strip())
        return ""

    cleaned = _THINK_RE.sub(_collect, text).strip()
    reasoning = "\n".join(t for t in thinks if t) or None
    return cleaned, reasoning


def _coerce_param_value(raw: str) -> Any:
    val = raw.strip()
    if not val:
        return ""
    if val in ("true", "false", "null") or val[0] in ("{", "[", '"') or val[0].isdigit() or (val[0] == "-" and len(val) > 1 and val[1].isdigit()):
        try:
            return json.loads(val)
        except ValueError:
            pass
    return val


def _parse_function_block(name: str, body: str, call_idx: int) -> dict[str, Any]:
    body_s = body.strip()
    params = list(_PARAM_TAG_RE.finditer(body_s))
    if params:
        args_obj: dict[str, Any] = {}
        for pm in params:
            args_obj[pm.group(1).strip()] = _coerce_param_value(pm.group(2))
        args_str = json.dumps(args_obj, ensure_ascii=False)
    elif body_s.startswith("{"):
        args_str = body_s
    elif not body_s:
        args_str = "{}"
    else:
        args_str = json.dumps({"input": body_s}, ensure_ascii=False)
    return {
        "id": f"call_text_{call_idx}",
        "type": "function",
        "function": {"name": name.strip(), "arguments": args_str},
    }


def _parse_text_tool_calls(text: str) -> tuple[str, list[dict[str, Any]]]:
    """Fallback parser for open-weight models emitting `<tool_call>` or `<function=...>` in text."""
    if not text or ("<tool_call>" not in text.lower() and "<function=" not in text.lower()):
        return text, []

    calls: list[dict[str, Any]] = []
    spans: list[tuple[int, int]] = []

    # 1. Parse `<tool_call>...</tool_call>` blocks (JSON or nested `<function=...>`)
    for m in _TOOL_CALL_TAG_RE.finditer(text):
        inner = m.group(1).strip()
        if not inner:
            continue
        parsed_any = False
        # Nested `<function=name>...</function>` inside `<tool_call>`
        fn_matches = list(_FUNCTION_TAG_RE.finditer(inner))
        if fn_matches:
            for fm in fn_matches:
                calls.append(_parse_function_block(fm.group(1), fm.group(2), len(calls)))
            parsed_any = True
        else:
            # Strip optional markdown fence inside `<tool_call>`
            cand = re.sub(r"^```(?:json)?\s*|\s*```$", "", inner, flags=re.S).strip()
            try:
                obj = json.loads(cand)
            except ValueError:
                obj = None
            if isinstance(obj, dict) and obj.get("name"):
                raw_args = obj.get("arguments", {})
                if isinstance(raw_args, str):
                    args_str = raw_args
                else:
                    args_str = json.dumps(raw_args if raw_args is not None else {}, ensure_ascii=False)
                calls.append(
                    {
                        "id": str(obj.get("id") or f"call_text_{len(calls)}"),
                        "type": "function",
                        "function": {"name": str(obj["name"]), "arguments": args_str},
                    }
                )
                parsed_any = True
        if parsed_any:
            spans.append(m.span())

    # 2. Parse standalone `<function=name>...</function>` blocks outside already-consumed spans
    for m in _FUNCTION_TAG_RE.finditer(text):
        s, e = m.span()
        if any(cs <= s and e <= ce for cs, ce in spans):
            continue
        calls.append(_parse_function_block(m.group(1), m.group(2), len(calls)))
        spans.append((s, e))

    if not calls:
        return text, []

    # Remove consumed tool-call markup from visible assistant content
    spans.sort()
    out_parts: list[str] = []
    pos = 0
    for s, e in spans:
        if s > pos:
            out_parts.append(text[pos:s])
        pos = max(pos, e)
    if pos < len(text):
        out_parts.append(text[pos:])
    cleaned = "".join(out_parts).strip()
    return cleaned, calls


class StreamAccumulator:
    """Reassembles OpenAI-compatible SSE chunks into an `LLMResponse`."""

    def __init__(self, default_model: str):
        self.model = default_model
        self.content_parts: list[str] = []
        self.reasoning_parts: list[str] = []
        self.tool_calls_by_idx: dict[int, dict[str, Any]] = {}
        self._last_tc_idx: int | None = None
        self.extra_fields: dict[str, Any] = {}
        self.finish_reason = ""
        self.usage = LLMUsage()

    def feed_chunk(self, chunk: dict[str, Any]) -> None:
        if chunk.get("model"):
            self.model = str(chunk["model"])

        usage = chunk.get("usage")
        if isinstance(usage, dict):
            self.usage.input_tokens = int(usage.get("prompt_tokens") or usage.get("input_tokens") or self.usage.input_tokens)
            self.usage.output_tokens = int(usage.get("completion_tokens") or usage.get("output_tokens") or self.usage.output_tokens)
            details = usage.get("prompt_tokens_details") or {}
            cached = (
                details.get("cached_tokens")
                if isinstance(details, dict)
                else None
            )
            if cached is None:
                cached = usage.get("cache_read_input_tokens") or usage.get("cache_read_tokens")
            if cached is not None:
                self.usage.cache_read_tokens = int(cached)

        choices = chunk.get("choices")
        if not isinstance(choices, list) or not choices:
            return
        choice = choices[0]
        if not isinstance(choice, dict):
            return
        if choice.get("finish_reason"):
            self.finish_reason = str(choice["finish_reason"])

        delta = choice.get("delta") or choice.get("message")
        if not isinstance(delta, dict):
            return

        if isinstance(delta.get("content"), str):
            self.content_parts.append(delta["content"])

        # Open-weight & reasoning models emit `reasoning_content` or `reasoning`.
        rc = delta.get("reasoning_content")
        if rc is None:
            rc = delta.get("reasoning")
        if isinstance(rc, str):
            self.reasoning_parts.append(rc)

        # Preserve any non-standard delta fields (e.g., provider signatures).
        for k, v in delta.items():
            if k not in STANDARD_DELTA_KEYS and v is not None:
                _merge_extra(self.extra_fields, k, v)

        tcs = delta.get("tool_calls")
        if isinstance(tcs, list):
            for tc in tcs:
                if not isinstance(tc, dict):
                    continue
                fn = tc.get("function")
                raw_idx = tc.get("index")
                if raw_idx is not None:
                    idx = int(raw_idx)
                else:
                    # If server omits `index` on argument continuation chunks, reuse the last slot
                    # instead of creating duplicate empty tool-call slots.
                    starts_new = bool(tc.get("id")) or (
                        isinstance(fn, dict) and bool(fn.get("name")) and self._last_tc_idx is not None
                        and bool(self.tool_calls_by_idx.get(self._last_tc_idx, {}).get("function", {}).get("name"))
                    )
                    if self._last_tc_idx is None or starts_new:
                        idx = len(self.tool_calls_by_idx)
                    else:
                        idx = self._last_tc_idx
                self._last_tc_idx = idx
                slot = self.tool_calls_by_idx.setdefault(
                    idx,
                    {
                        "id": "",
                        "type": "function",
                        "function": {"name": "", "arguments": ""},
                    },
                )
                if tc.get("id"):
                    slot["id"] = str(tc["id"])
                if tc.get("type"):
                    slot["type"] = str(tc["type"])
                if isinstance(fn, dict):
                    if isinstance(fn.get("name"), str):
                        slot["function"]["name"] += fn["name"]
                    if isinstance(fn.get("arguments"), str):
                        slot["function"]["arguments"] += fn["arguments"]
                    for fk, fv in fn.items():
                        if fk not in STANDARD_FN_KEYS and fv is not None:
                            _merge_extra(slot["function"], fk, fv)
                # Preserve Gemini `extra_content` (thought signature) and other tool_call extras!
                for ck, cv in tc.items():
                    if ck not in STANDARD_CALL_KEYS and cv is not None:
                        _merge_extra(slot, ck, cv)

    def build(self) -> LLMResponse:
        ordered_calls: list[dict[str, Any]] = []
        for idx in sorted(self.tool_calls_by_idx):
            tc = self.tool_calls_by_idx[idx]
            if not tc["id"]:
                tc["id"] = f"call_{idx}"
            ordered_calls.append(tc)
        content = "".join(self.content_parts)
        reasoning = "".join(self.reasoning_parts) or None
        if not reasoning and content:
            content, extracted_think = _extract_inline_think(content)
            if extracted_think:
                reasoning = extracted_think
        if not ordered_calls and content:
            content, parsed_calls = _parse_text_tool_calls(content)
            if parsed_calls:
                ordered_calls = parsed_calls
        return LLMResponse(
            content=content,
            reasoning_content=reasoning,
            tool_calls=ordered_calls,
            extra_fields=self.extra_fields,
            finish_reason=self.finish_reason,
            usage=self.usage,
            model=self.model,
        )


class LLMClient:
    """Async SSE-streaming OpenAI-compatible multi-backend LLM client."""

    def __init__(
        self,
        config: ModelConfig | None = None,
        http_client: httpx.AsyncClient | None = None,
        request_timeout_sec: float = 900.0,
    ):
        self.config = config or ModelConfig.from_env()
        self._owns_client = http_client is None
        self._http = http_client or httpx.AsyncClient(
            timeout=httpx.Timeout(connect=30.0, read=request_timeout_sec, write=60.0, pool=30.0),
            trust_env=True,  # Uses HTTP_PROXY / HTTPS_PROXY / ALL_PROXY in serve container
            follow_redirects=False,
        )
        # Runtime feature flags disabled automatically if an endpoint rejects them with 400/500.
        self._send_stream_options = True
        self._send_reasoning_effort = True
        self._send_reasoning_content = True

    async def aclose(self) -> None:
        if self._owns_client:
            await self._http.aclose()

    def build_payload(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        reasoning_effort: str | None = _UNSET,
        max_tokens: int | None = None,
        temperature: float | None = None,
    ) -> dict[str, Any]:
        """Constructs a model-hygienic Chat Completions streaming request body."""
        cfg = self.config
        if not self._send_reasoning_content:
            base_msgs = [
                {k: v for k, v in m.items() if k not in ("reasoning_content", "reasoning")}
                for m in messages
            ]
        else:
            base_msgs = messages
        prepared_msgs = _apply_claude_cache_control(base_msgs) if cfg.is_claude else base_msgs

        if reasoning_effort is _UNSET:
            eff: str | None = cfg.reasoning_effort
        elif reasoning_effort is None:
            # Explicit None omits `reasoning_effort` (e.g. verifier JSON calls).
            eff = None
        else:
            raw_eff = str(reasoning_effort).strip().lower()
            if not raw_eff or raw_eff in ("none", "disabled") or (raw_eff == "off" and not cfg.is_qwen4):
                eff = None
            else:
                eff = raw_eff

        if cfg.is_gemini and eff == "max":
            eff = "high"
        if cfg.is_qwen4:
            eff = sanitize_qwen4_reasoning_effort(eff)

        payload: dict[str, Any] = {
            "model": cfg.model_name,
            "messages": prepared_msgs,
            "max_tokens": min(max_tokens or cfg.max_tokens, cfg.max_tokens),
            "stream": True,
        }

        if self._send_stream_options:
            payload["stream_options"] = {"include_usage": True}

        if tools:
            payload["tools"] = tools
            # Claude Opus 5.5 rejects forced tool_choice; always use "auto".
            payload["tool_choice"] = "auto"

        if self._send_reasoning_effort and eff:
            payload["reasoning_effort"] = eff

        # Strict parameter hygiene:
        # - Claude Opus 5.5 returns 400 on temperature/top_p/top_k/budget_tokens.
        # - Gemini 4 returns 400 on thinkingBudget.
        if not cfg.is_claude and temperature is not None:
            payload["temperature"] = temperature

        # Opt-in or automatic OpenRouter Zero Data Retention (ZDR) enforcement.
        _zdr_env = os.environ.get("PLE_OPENROUTER_ZDR", "").strip().lower()
        if _zdr_env in ("1", "true", "yes") or "openrouter.ai" in (cfg.base_url or "").lower():
            payload["provider"] = {"data_collection": "deny"}

        return payload

    async def chat_stream(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        reasoning_effort: str | None = _UNSET,
        max_tokens: int | None = None,
        temperature: float | None = None,
    ) -> LLMResponse:
        """Executes a streaming Chat Completions request with retries & 400/500 adaptation."""
        url = f"{self.config.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
            "Accept": "text/event-stream, application/json",
        }

        attempt = 0
        adapt_count = 0
        while True:
            payload = self.build_payload(
                messages=messages,
                tools=tools,
                reasoning_effort=reasoning_effort,
                max_tokens=max_tokens,
                temperature=temperature,
            )
            try:
                async with self._http.stream("POST", url, headers=headers, json=payload) as resp:
                    if resp.status_code == 200:
                        ctype = (resp.headers.get("content-type") or "").lower()
                        if "application/json" in ctype and "event-stream" not in ctype:
                            raw_body = await resp.aread()
                            data = json.loads(raw_body.decode("utf-8"))
                            acc = StreamAccumulator(self.config.model_name)
                            acc.feed_chunk(data)
                            return acc.build()
                        return await self._consume_sse(resp)

                    body_bytes = await resp.aread()
                    body_text = body_bytes.decode("utf-8", errors="replace")

                    if resp.status_code == 413 or (
                        resp.status_code == 400 and CONTEXT_FULL_RE.search(body_text)
                    ):
                        raise ContextLengthError(
                            f"Context/payload limit exceeded ({resp.status_code}): {body_text[:400]}",
                            status_code=resp.status_code,
                            body=body_text,
                        )

                    if resp.status_code in (400, 500) and adapt_count < 3:
                        # Adaptively strip optional fields unsupported by a local/custom server.
                        # Note: llama-server's Jinja chat templates return HTTP 500 (not 400)
                        # when rejecting `reasoning_effort` (e.g. "Unexpected reasoning effort ...").
                        changed = False
                        low_body = body_text.lower()
                        has_unsupported = bool(UNSUPPORTED_PARAM_RE.search(body_text))
                        if (
                            resp.status_code == 400
                            and has_unsupported
                            and "stream_options" in low_body
                            and self._send_stream_options
                        ):
                            self._send_stream_options = False
                            changed = True
                        if (
                            "reasoning_effort" in payload
                            and self._send_reasoning_effort
                            and (
                                REASONING_EFFORT_ERR_RE.search(body_text)
                                or (
                                    has_unsupported
                                    and ("reasoning_effort" in low_body or "reasoning effort" in low_body)
                                )
                            )
                        ):
                            self._send_reasoning_effort = False
                            changed = True
                        has_rc_in_history = any(
                            "reasoning_content" in m or "reasoning" in m for m in messages
                        )
                        if (
                            self._send_reasoning_content
                            and has_rc_in_history
                            and (
                                "reasoning_content" in low_body
                                or (
                                    not changed
                                    and resp.status_code == 400
                                    and has_unsupported
                                    and "reasoning" in low_body
                                )
                            )
                        ):
                            self._send_reasoning_content = False
                            changed = True
                        if changed:
                            adapt_count += 1
                            continue

                    if resp.status_code in RETRYABLE_STATUSES and attempt < len(RETRY_DELAYS_SEC):
                        # If a local/open-weight server repeatedly returns opaque HTTP 500 while
                        # `reasoning_effort` is present, strip `reasoning_effort` on retry.
                        if (
                            resp.status_code == 500
                            and attempt >= 1
                            and "reasoning_effort" in payload
                            and self._send_reasoning_effort
                            and (self.config.is_open_weight or self.config.is_qwen4)
                        ):
                            self._send_reasoning_effort = False
                        delay = RETRY_DELAYS_SEC[attempt] * (0.75 + 0.5 * random.random())
                        attempt += 1
                        await asyncio.sleep(delay)
                        continue

                    raise LLMError(
                        f"LLM HTTP {resp.status_code}: {body_text[:500]}",
                        status_code=resp.status_code,
                        body=body_text,
                    )

            except (httpx.TimeoutException, httpx.TransportError) as exc:
                if attempt < len(RETRY_DELAYS_SEC):
                    delay = RETRY_DELAYS_SEC[attempt] * (0.75 + 0.5 * random.random())
                    attempt += 1
                    await asyncio.sleep(delay)
                    continue
                raise LLMError(f"LLM transport error: {exc}") from exc

    async def _consume_sse(self, resp: httpx.Response) -> LLMResponse:
        acc = StreamAccumulator(self.config.model_name)
        async for line in resp.aiter_lines():
            if not line:
                continue
            if line.startswith(":"):
                continue  # SSE keepalive comment
            if not line.startswith("data:"):
                continue
            data_str = line[5:].strip()
            if not data_str:
                continue
            if data_str == "[DONE]":
                break
            try:
                chunk = json.loads(data_str)
            except ValueError:
                continue
            if isinstance(chunk, dict):
                acc.feed_chunk(chunk)
        return acc.build()
