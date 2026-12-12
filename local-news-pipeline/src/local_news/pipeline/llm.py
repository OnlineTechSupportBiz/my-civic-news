# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""OpenAI-compatible chat client (works with the LiteLLM proxy at :4000).

Uses response_format json_object and instructs the model to return ONLY JSON.
The proxy ignores json_schema strict mode, so validation is done with pydantic
after parsing. Uses httpx directly so no vendor SDK is required.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass

import httpx

from local_news.config import settings

log = logging.getLogger(__name__)


@dataclass
class LlmResult:
    data: dict
    tokens_in: int | None
    tokens_out: int | None
    raw: str = ""


class LlmClient:
    def __init__(self, timeout: float | None = None) -> None:
        timeout = settings.llm_timeout if timeout is None else timeout
        self._base = settings.llm_base_url.rstrip("/")
        self._key = settings.llm_api_key
        self._model = settings.llm_model
        # Split timeouts: a stalled provider holds the socket open with no bytes
        # moving, so a short read timeout detects it and lets us retry instead of
        # sitting on the request for minutes.
        self._timeout = httpx.Timeout(connect=15.0, read=timeout, write=60.0, pool=15.0)

    def complete_json(
        self,
        system: str,
        user: str,
        *,
        extra: dict | None = None,
        retries: int | None = None,
        max_tokens: int | None = None,
        effort: str | None = None,
    ) -> LlmResult:
        payload: dict = {
            "model": self._model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        system
                        + "\nRespond with ONLY a single JSON object. "
                        "No markdown fences, no commentary outside the JSON."
                    )
                },
                {"role": "user", "content": user},
            ],
            "response_format": {"type": "json_object"},
            "max_tokens": max_tokens or settings.llm_output_tokens,
            "temperature": settings.llm_temperature,
        }
        effort = effort or settings.llm_reasoning_effort
        if effort:
            # OpenRouter's native form; a top-level "reasoning_effort" string is
            # mostly ignored by the proxy (slower and *more* reasoning tokens).
            payload["reasoning"] = {"effort": effort}
        if extra:
            payload.update(extra)
        if retries is None:
            retries = settings.llm_retries
        last_exc: Exception | None = None
        for attempt in range(retries + 1):
            try:
                resp = httpx.post(
                    f"{self._base}/chat/completions",
                    json=payload,
                    headers={
                        "Authorization": f"Bearer {self._key}",
                        "Content-Type": "application/json",
                    },
                    timeout=self._timeout,
                )
                resp.raise_for_status()
                body = resp.json()
                content = body["choices"][0]["message"]["content"] or "{}"
                content = (content.strip().removeprefix("```json")
                           .removeprefix("```").rstrip("`").strip())
                data = json.loads(content)
                break
            except json.JSONDecodeError as exc:
                # A long chunk can come back with the JSON cut mid-string; the
                # reply is unusable, so ask again rather than losing the doc.
                last_exc = exc
                if attempt < retries:
                    import time as _t

                    wait = 5.0 * (attempt + 1)
                    log.warning("llm truncated JSON, retrying in %.0fs (attempt %d/%d)",
                                wait, attempt + 1, retries)
                    _t.sleep(wait)
                else:
                    raise
            except httpx.HTTPError as exc:
                last_exc = exc
                status = getattr(getattr(exc, "response", None), "status_code", None)
                if status in (429, 402) and attempt < retries:
                    # 429 = rate limited. 402 from the proxy means OpenRouter's
                    # in-flight budget is exhausted (concurrent requests against
                    # available credits), not missing credits — it clears on its
                    # own. Both carry Retry-After; 2^attempt is far too fast.
                    import time as _t

                    retry_after = None
                    try:
                        retry_after = exc.response.headers.get("retry-after")
                    except Exception:
                        pass
                    default = 120.0 if status == 402 else 30.0
                    try:
                        wait = float(retry_after) if retry_after else default * (attempt + 1)
                    except (TypeError, ValueError):
                        wait = default * (attempt + 1)
                    log.warning("llm %s, retrying in %.0fs (attempt %d/%d)",
                                status, wait, attempt + 1, retries)
                    _t.sleep(wait)
                elif isinstance(exc, (httpx.TimeoutException, httpx.TransportError)) and attempt < retries:
                    # Stalls and dropped connections are transient: back off far
                    # enough for the provider to recover.
                    import time as _t

                    wait = 20.0 * (attempt + 1)
                    log.warning("llm %s, retrying in %.0fs (attempt %d/%d)",
                                type(exc).__name__, wait, attempt + 1, retries)
                    _t.sleep(wait)
                elif attempt < retries:
                    import time as _t

                    _t.sleep(2 ** attempt)
                else:
                    raise last_exc from exc
        usage = body.get("usage") or {}
        return LlmResult(
            data=data,
            tokens_in=usage.get("prompt_tokens"),
            tokens_out=usage.get("completion_tokens"),
            raw=content,
        )
