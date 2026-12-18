"""Thin provider layer so students can use whatever LLM they have access to.

Supported providers (set in config.yaml -> llm.provider):
  - anthropic : Claude models, needs ANTHROPIC_API_KEY
  - openai    : OpenAI or any OpenAI-compatible server (Ollama, vLLM, LM Studio)
                needs OPENAI_API_KEY (any string for local servers) and optional base_url
  - gemini    : Google Gemini models, needs GEMINI_API_KEY (from aistudio.google.com).
                Uses Google's OpenAI-compatible endpoint, so it needs the openai package
  - mock      : offline canned answers, for testing the pipeline without spending credits
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"


@dataclass
class LLMResult:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    seconds: float = 0.0


@dataclass
class LLM:
    provider: str
    model: str
    temperature: float | None = 0.2
    max_tokens: int = 2000
    base_url: str | None = None
    params: dict = field(default_factory=dict)   # extra provider kwargs, passed through untouched
    _client: object = field(default=None, repr=False)

    def __post_init__(self):
        if self.provider == "anthropic":
            import anthropic  # pip install anthropic
            self._client = anthropic.Anthropic()
        elif self.provider == "openai":
            from openai import OpenAI  # pip install openai
            self._client = OpenAI(base_url=self.base_url) if self.base_url else OpenAI()
        elif self.provider == "gemini":
            from openai import OpenAI  # pip install openai
            key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
            if not key:
                raise ValueError("Set GEMINI_API_KEY to use the gemini provider")
            # Gemini often answers 503 / times out under load; retry with backoff instead of failing the run
            self._client = OpenAI(api_key=key, base_url=self.base_url or GEMINI_BASE_URL,
                                  timeout=120, max_retries=6)
        elif self.provider != "mock":
            raise ValueError(f"Unknown provider: {self.provider}")

    def _sampling(self) -> dict:
        kw = dict(self.params)
        if self.temperature is not None:
            kw.setdefault("temperature", self.temperature)
        return kw

    def complete(self, system: str, user: str) -> LLMResult:
        start = time.time()
        if self.provider == "anthropic":
            resp = self._client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                system=system,
                messages=[{"role": "user", "content": user}],
                **self._sampling(),
            )
            text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
            return LLMResult(text, resp.usage.input_tokens, resp.usage.output_tokens, time.time() - start)

        if self.provider in ("openai", "gemini"):
            resp = self._client.chat.completions.create(
                model=self.model,
                max_tokens=self.max_tokens,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                **self._sampling(),
            )
            usage = resp.usage
            return LLMResult(
                resp.choices[0].message.content or "",
                getattr(usage, "prompt_tokens", 0) if usage else 0,
                getattr(usage, "completion_tokens", 0) if usage else 0,
                time.time() - start,
            )

        return LLMResult(_mock_answer(user), len(system + user) // 4, 120, time.time() - start)


def _mock_answer(user: str) -> str:
    """Return a plausible, clearly-fake JSON answer so the pipeline can be tested offline."""
    def grab(tag: str) -> str:
        if f"<{tag}>" in user:
            return user.split(f"<{tag}>")[1].split(f"</{tag}>")[0].strip()
        return "?"

    category = grab("category_code")
    interaction = grab("interaction_id")
    position = grab("position")
    return json.dumps({
        "threats": [{
            "interaction_id": interaction,
            "originator": position,
            "node_id": f"{category}.1",
            "node_title": "[MOCK] placeholder node",
            "description": "[MOCK] This is a canned answer from the mock provider. Switch llm.provider in config.yaml.",
            "assumptions": "[MOCK] none",
            "evidence": ["[MOCK]"],
            "confidence": "low",
        }]
    })


def from_config(cfg: dict) -> LLM:
    c = cfg["llm"]
    return LLM(
        provider=c.get("provider", "mock"),
        model=c.get("model", "mock"),
        temperature=None if c.get("temperature") is None else float(c["temperature"]),
        max_tokens=int(c.get("max_tokens", 2000)),
        base_url=c.get("base_url") or (os.environ.get("OPENAI_BASE_URL") if c.get("provider") == "openai" else None),
        params=dict(c.get("params") or {}),
    )
