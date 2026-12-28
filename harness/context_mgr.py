"""Prefix-stable context manager with rolling image eviction & milestone compaction.

Prevents two major PLE failure modes documented in HF & paper analyses:
1. Unbounded image history hitting 30 MB payload / 64-image API crashes ->
   rolling image eviction caps active image count & byte budget, replacing
   oldest base64 image blocks with lightweight text placeholders.
2. Context window exhaustion & prompt-cache busting on 6-hour / 27M-token runs ->
   keeps system prompt + initial task instruction strictly frozen at the prefix,
   truncates oversized tool outputs (head+tail), and performs structured
   milestone compaction while preserving the constraint register and recent turns.
"""

from __future__ import annotations

import base64
import copy
import json
import os
from typing import Any

DEFAULT_MAX_ACTIVE_IMAGES = 5
DEFAULT_MAX_IMAGE_BYTES = 12_000_000   # 12 MB (well below 30 MB router cap)
DEFAULT_TOOL_OUTPUT_CHARS = 18_000
DEFAULT_COMPACT_AT_TOKENS = 140_000
DEFAULT_KEEP_RECENT_TURNS = 8


def _parse_positive_int(raw: str) -> int | None:
    cleaned = raw.strip().replace("_", "").replace(",", "")
    if not cleaned:
        return None
    try:
        val = int(cleaned)
    except ValueError:
        return None
    return val if val > 0 else None


def resolve_compact_at_tokens(
    explicit_compact: int | None = None,
    context_window: int | None = None,
) -> int:
    """Computes compaction threshold from `PLE_COMPACT_AT_TOKENS` and/or `PLE_CONTEXT_WINDOW`.

    When `PLE_COMPACT_AT_TOKENS` (or `explicit_compact`) is set, uses it directly while
    clamping to `[8_000, int(context_window * 0.85)]` if `PLE_CONTEXT_WINDOW` is also set.
    Otherwise auto-scales to 50% of `PLE_CONTEXT_WINDOW` or falls back to `DEFAULT_COMPACT_AT_TOKENS`.
    """
    ctx_win = (
        int(context_window)
        if context_window is not None
        else _parse_positive_int(os.environ.get("PLE_CONTEXT_WINDOW", ""))
    )
    exp = (
        int(explicit_compact)
        if explicit_compact is not None
        else _parse_positive_int(os.environ.get("PLE_COMPACT_AT_TOKENS", ""))
    )

    if exp is not None:
        if ctx_win and ctx_win > 0:
            cap = max(8_000, int(ctx_win * 0.85))
            return max(8_000, min(exp, cap))
        return max(8_000, exp)
    if ctx_win and ctx_win > 0:
        return max(8_000, int(ctx_win * 0.50))
    return DEFAULT_COMPACT_AT_TOKENS


def estimate_tokens(messages: list[dict[str, Any]]) -> int:
    """Fast conservative token estimator (~3.5 chars/token + image overhead)."""
    chars = 0
    image_tokens = 0
    for msg in messages:
        content = msg.get("content")
        if isinstance(content, str):
            chars += len(content)
        elif isinstance(content, list):
            for part in content:
                if not isinstance(part, dict):
                    continue
                if part.get("type") == "image_url":
                    image_tokens += 1500
                else:
                    chars += len(str(part.get("text") or ""))
        if msg.get("reasoning_content"):
            chars += len(str(msg["reasoning_content"]))
        if msg.get("tool_calls"):
            chars += len(json.dumps(msg["tool_calls"], ensure_ascii=False))
    return int(chars / 3.5) + image_tokens


def truncate_tool_output(text: str, max_chars: int = DEFAULT_TOOL_OUTPUT_CHARS, log_path: str = "") -> str:
    """Truncates oversized tool output preserving head + tail + external log pointer."""
    if len(text) <= max_chars:
        return text
    head_len = int(max_chars * 0.65)
    tail_len = max(200, max_chars - head_len - 180)
    omitted = len(text) - head_len - tail_len
    pointer = f" Full output saved at {log_path}." if log_path else ""
    return (
        f"{text[:head_len]}\n\n"
        f"... [truncated {omitted} chars.{pointer}] ...\n\n"
        f"{text[-tail_len:]}"
    )


def make_image_parts(
    image_bytes: bytes,
    mime_type: str = "image/png",
    label: str = "drawing",
    caption: str = "",
) -> list[dict[str, Any]]:
    """Creates multimodal content blocks for one base64 image with eviction metadata."""
    b64 = base64.b64encode(image_bytes).decode("ascii")
    text_prefix = f"[Visual inspection: {label}]"
    if caption:
        text_prefix += f" {caption}"
    return [
        {"type": "text", "text": text_prefix},
        {
            "type": "image_url",
            "image_url": {"url": f"data:{mime_type};base64,{b64}"},
            "_ple_image_label": label,
            "_ple_image_bytes": len(image_bytes),
        },
    ]


def make_image_message(
    image_bytes: bytes,
    mime_type: str = "image/png",
    label: str = "drawing",
    caption: str = "",
) -> dict[str, Any]:
    """Creates a multimodal user message carrying a base64 image with metadata."""
    return {
        "role": "user",
        "content": make_image_parts(image_bytes, mime_type=mime_type, label=label, caption=caption),
    }


def merge_message_contents(first: Any, second: Any) -> Any:
    """Merges two message `content` payloads (str or multimodal list) losslessly."""
    if first is None or first == "":
        return copy.deepcopy(second)
    if second is None or second == "":
        return copy.deepcopy(first)
    if isinstance(first, str) and isinstance(second, str):
        return f"{first}\n\n{second}"
    parts: list[Any] = []
    if isinstance(first, str):
        parts.append({"type": "text", "text": first})
    elif isinstance(first, list):
        parts.extend(copy.deepcopy(first))
    if isinstance(second, str):
        parts.append({"type": "text", "text": second})
    elif isinstance(second, list):
        parts.extend(copy.deepcopy(second))
    return parts


def normalize_role_alternation(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Guarantees strict role alternation (`user`/`assistant`/`tool`) for Qwen4/GLM/Anthropic templates.

    - Merges any consecutive `user` messages into a single `user` message.
    - Drops orphaned `tool` messages not tied to a preceding `assistant(tool_calls)` turn.
    """
    out: list[dict[str, Any]] = []
    expecting_tool_ids: set[str] = set()

    for raw in messages:
        msg = copy.deepcopy(raw)
        role = str(msg.get("role") or "")

        if role == "tool":
            # Only keep tool messages that follow an assistant tool_call turn
            if not expecting_tool_ids:
                continue
            tid = str(msg.get("tool_call_id") or "")
            if tid in expecting_tool_ids or not tid:
                expecting_tool_ids.discard(tid)
                out.append(msg)
            continue

        # Leaving any prior tool-response block
        expecting_tool_ids.clear()

        if role == "assistant":
            tcs = msg.get("tool_calls")
            if isinstance(tcs, list) and tcs:
                expecting_tool_ids = {str(tc.get("id") or "") for tc in tcs if isinstance(tc, dict)}
            out.append(msg)
            continue

        if role == "user":
            if out and out[-1].get("role") == "user":
                out[-1]["content"] = merge_message_contents(out[-1].get("content"), msg.get("content"))
            else:
                out.append(msg)
            continue

        out.append(msg)

    return out


def strip_internal_metadata(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Returns API-clean messages with `_ple_*` bookkeeping keys removed."""
    cleaned: list[dict[str, Any]] = []
    for msg in messages:
        m = dict(msg)
        content = m.get("content")
        if isinstance(content, list):
            new_parts = []
            for p in content:
                if isinstance(p, dict):
                    new_parts.append({k: v for k, v in p.items() if not str(k).startswith("_ple_")})
                else:
                    new_parts.append(p)
            m["content"] = new_parts
        cleaned.append(m)
    return cleaned


class ContextManager:
    """Manages prefix-stable conversation history, rolling image eviction, and compaction."""

    def __init__(
        self,
        system_prompt: str,
        task_instruction: str,
        max_active_images: int = DEFAULT_MAX_ACTIVE_IMAGES,
        max_image_bytes: int = DEFAULT_MAX_IMAGE_BYTES,
        compact_at_tokens: int | None = None,
        keep_recent_turns: int = DEFAULT_KEEP_RECENT_TURNS,
    ):
        self.max_active_images = max(1, max_active_images)
        self.max_image_bytes = max(500_000, max_image_bytes)
        self.compact_at_tokens = (
            resolve_compact_at_tokens()
            if compact_at_tokens is None
            else max(8_000, int(compact_at_tokens))
        )
        self.keep_recent_turns = max(2, keep_recent_turns)

        # Prefix-stable anchor messages (indices 0 and 1 are frozen once Turn 1 begins).
        self.messages: list[dict[str, Any]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": task_instruction},
        ]
        self.evicted_image_count = 0
        self.compaction_count = 0

    def set_bootstrap_appendix(self, appendix: str) -> None:
        """Merges Phase 1 bootstrap into the initial user turn BEFORE Turn 1 (prevents `[system, user, user]`)."""
        if not appendix or not appendix.strip():
            return
        self.messages[1]["content"] = merge_message_contents(self.messages[1].get("content"), appendix)

    def append(self, message: dict[str, Any]) -> None:
        # Merge consecutive user messages after index 1 so prefix [0:2] remains untouched.
        if (
            message.get("role") == "user"
            and len(self.messages) > 2
            and self.messages[-1].get("role") == "user"
            and not isinstance(message.get("content"), list)
            and not isinstance(self.messages[-1].get("content"), list)
        ):
            self.messages[-1]["content"] = merge_message_contents(
                self.messages[-1].get("content"), message.get("content")
            )
        else:
            self.messages.append(message)
        self.evict_old_images()

    def add_image(
        self,
        image_bytes: bytes,
        mime_type: str = "image/png",
        label: str = "drawing",
        caption: str = "",
    ) -> int:
        """Adds an image turn and enforces rolling image count & byte limits."""
        self.messages.append(make_image_message(image_bytes, mime_type=mime_type, label=label, caption=caption))
        return self.evict_old_images()

    def add_images(self, images: list[dict[str, Any]]) -> int:
        """Adds one or more images from a single turn as ONE multimodal user message (no consecutive user turns)."""
        if not images:
            return 0
        parts: list[dict[str, Any]] = []
        for img in images:
            parts.extend(
                make_image_parts(
                    img["bytes"],
                    mime_type=img.get("mime", "image/png"),
                    label=img.get("label", "drawing"),
                    caption=img.get("caption", ""),
                )
            )
        self.messages.append({"role": "user", "content": parts})
        return self.evict_old_images()

    def active_image_stats(self) -> tuple[int, int]:
        """Returns `(active_image_count, total_image_bytes)` across live history."""
        count = 0
        total_bytes = 0
        for msg in self.messages:
            content = msg.get("content")
            if not isinstance(content, list):
                continue
            for part in content:
                if isinstance(part, dict) and part.get("type") == "image_url":
                    count += 1
                    est = part.get("_ple_image_bytes")
                    if isinstance(est, int):
                        total_bytes += est
                    else:
                        url = str((part.get("image_url") or {}).get("url") or "")
                        total_bytes += int(len(url) * 0.75)
        return count, total_bytes

    def evict_old_images(self, force_all: bool = False) -> int:
        """Evicts oldest image blocks until count <= max_active_images and bytes <= max_image_bytes."""
        locations: list[tuple[int, int, int, str]] = []
        for mi, msg in enumerate(self.messages):
            content = msg.get("content")
            if not isinstance(content, list):
                continue
            for pi, part in enumerate(content):
                if isinstance(part, dict) and part.get("type") == "image_url":
                    b_size = part.get("_ple_image_bytes")
                    if not isinstance(b_size, int):
                        url = str((part.get("image_url") or {}).get("url") or "")
                        b_size = int(len(url) * 0.75)
                    label = str(part.get("_ple_image_label") or f"turn_{mi}_img_{pi}")
                    locations.append((mi, pi, b_size, label))

        total_bytes = sum(loc[2] for loc in locations)
        active = len(locations)
        evicted_now = 0

        idx = 0
        while idx < len(locations) and (
            force_all or active > self.max_active_images or total_bytes > self.max_image_bytes
        ):
            if not force_all and active == 1 and total_bytes <= self.max_image_bytes:
                break
            mi, pi, b_size, label = locations[idx]
            self.messages[mi]["content"][pi] = {
                "type": "text",
                "text": f"[Image evicted: {label} ({b_size} bytes) — extracted coordinates/facts preserved in notes]",
            }
            active -= 1
            total_bytes -= b_size
            evicted_now += 1
            self.evicted_image_count += 1
            idx += 1

        return evicted_now

    def prune_old_reasoning(self, keep_last: int | None = None) -> int:
        """Strips stale `reasoning_content` from older turns while preserving recent reasoning."""
        keep = self.keep_recent_turns if keep_last is None else max(0, keep_last)
        cutoff = max(2, len(self.messages) - keep)
        pruned = 0
        for msg in self.messages[2:cutoff]:
            if msg.get("role") == "assistant" and ("reasoning_content" in msg or "reasoning" in msg):
                msg.pop("reasoning_content", None)
                msg.pop("reasoning", None)
                pruned += 1
        return pruned

    def needs_compaction(self, last_prompt_tokens: int = 0) -> bool:
        tokens = max(last_prompt_tokens, estimate_tokens(self.messages))
        return tokens >= self.compact_at_tokens and len(self.messages) > (2 + self.keep_recent_turns)

    def _clean_tail(self, tail: list[dict[str, Any]]) -> list[dict[str, Any]]:
        cleaned = list(tail)
        # Never start tail on an orphaned `tool` message without its preceding `assistant` tool_call.
        while cleaned and cleaned[0].get("role") == "tool":
            cleaned = cleaned[1:]
        # Never end tail on an `assistant` message with pending `tool_calls` that lost its `tool` responses.
        while cleaned and cleaned[-1].get("role") == "assistant" and cleaned[-1].get("tool_calls"):
            cleaned = cleaned[:-1]
        return cleaned

    def compact(self, milestone_summary: str) -> None:
        """Performs structured milestone compaction keeping prefix [0:2] + summary + recent turns."""
        self.prune_old_reasoning()
        if len(self.messages) <= 2 + self.keep_recent_turns:
            return

        prefix = copy.deepcopy(self.messages[:2])
        tail = self._clean_tail(self.messages[-self.keep_recent_turns :])

        checkpoint_text = (
            "=== MILESTONE COMPACTION CHECKPOINT ===\n"
            "Earlier raw tool outputs were compacted to preserve context budget. "
            "Continue seamlessly from this verified engineering state:\n\n"
            f"{milestone_summary}"
        )
        checkpoint_msg: dict[str, Any] = {"role": "user", "content": checkpoint_text}

        # Avoid `user, user` if tail starts with a string user message by merging into checkpoint_msg.
        if tail and tail[0].get("role") == "user" and isinstance(tail[0].get("content"), str):
            checkpoint_msg["content"] = merge_message_contents(checkpoint_text, tail[0]["content"])
            tail = tail[1:]

        self.messages = prefix + [checkpoint_msg] + tail
        self.compaction_count += 1
        self.evict_old_images()

    def force_compact(self, milestone_summary: str) -> None:
        """Aggressive fallback compaction for `ContextLengthError` recovery (works even on short histories)."""
        self.evict_old_images(force_all=True)
        self.prune_old_reasoning(keep_last=0)

        prefix = copy.deepcopy(self.messages[:2])
        tail = self._clean_tail(self.messages[2:][-4:])
        # Truncate any large tool outputs remaining in tail
        shrunk_tail: list[dict[str, Any]] = []
        for msg in tail:
            m = copy.deepcopy(msg)
            if m.get("role") == "tool" and isinstance(m.get("content"), str) and len(m["content"]) > 4000:
                m["content"] = truncate_tool_output(m["content"], max_chars=4000)
            shrunk_tail.append(m)

        checkpoint_text = (
            "=== MILESTONE COMPACTION CHECKPOINT (EMERGENCY CONTEXT RECOVERY) ===\n"
            "Context limit was reached; older history and images were evicted. "
            "Continue from this verified engineering state:\n\n"
            f"{milestone_summary}"
        )
        checkpoint_msg: dict[str, Any] = {"role": "user", "content": checkpoint_text}
        if shrunk_tail and shrunk_tail[0].get("role") == "user" and isinstance(shrunk_tail[0].get("content"), str):
            checkpoint_msg["content"] = merge_message_contents(checkpoint_text, shrunk_tail[0]["content"])
            shrunk_tail = shrunk_tail[1:]

        self.messages = prefix + [checkpoint_msg] + shrunk_tail
        self.compaction_count += 1

    def api_messages(self) -> list[dict[str, Any]]:
        """Returns API-clean, strictly role-alternating messages ready for `LLMClient.chat_stream`."""
        return normalize_role_alternation(strip_internal_metadata(self.messages))
