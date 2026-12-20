"""Thin provider layer so students can use whatever LLM they have access to.

Supported providers (set in config.yaml -> llm.provider):
  - anthropic : Claude models, needs ANTHROPIC_API_KEY
  - openai    : OpenAI or any OpenAI-compatible server (Ollama, vLLM, LM Studio)
                needs OPENAI_API_KEY (any string for local servers) and optional base_url
  - gemini    : Google Gemini models, needs GEMINI_API_KEY (from aistudio.google.com).
                Uses Google's OpenAI-compatible endpoint, so it needs the openai package
  - cmu       : CMU AI Gateway (LiteLLM proxy at ai-gateway.andrew.cmu.edu), needs CMU_AI_GATEWAY_KEY,
                a virtual key from the gateway dashboard. OpenAI-compatible, so it needs the openai package.
                This is also the key DARE (dare.cmu.edu) uses as a "LiteLLM wallet"; DARE itself is a
                chat app, not a model API. List the models your key allows with `python -m tm models`
  - mock      : offline canned answers, for testing the pipeline without spending credits
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
CMU_GATEWAY_BASE_URL = "https://ai-gateway.andrew.cmu.edu/v1"
OPENAI_COMPATIBLE = ("openai", "gemini", "cmu")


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
        elif self.provider == "cmu":
            from openai import OpenAI  # pip install openai
            key = os.environ.get("CMU_AI_GATEWAY_KEY")
            if not key:
                raise ValueError("Set CMU_AI_GATEWAY_KEY to use the cmu provider "
                                 "(create a virtual key at https://ai-gateway.andrew.cmu.edu/ui)")
            self._client = OpenAI(api_key=key, base_url=self.base_url or CMU_GATEWAY_BASE_URL,
                                  timeout=180, max_retries=4)
        elif self.provider != "mock":
            raise ValueError(f"Unknown provider: {self.provider}")

    def _sampling(self) -> dict:
        kw = dict(self.params)
        if self.temperature is not None:
            kw.setdefault("temperature", self.temperature)
        return kw

    def list_models(self) -> list[str]:
        """Model ids this key can use (OpenAI-compatible providers and anthropic)."""
        if self.provider == "mock":
            return ["mock"]
        return sorted(m.id for m in self._client.models.list())

    def complete(self, system: str, user: str) -> LLMResult:
        """One request. An empty `system` sends no system prompt at all (Stage A uses this)."""
        start = time.time()
        if self.provider == "anthropic":
            resp = self._client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                **({"system": system} if system else {}),
                messages=[{"role": "user", "content": user}],
                **self._sampling(),
            )
            text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
            return LLMResult(text, resp.usage.input_tokens, resp.usage.output_tokens, time.time() - start)

        if self.provider in OPENAI_COMPATIBLE:
            messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": user}]
            resp = self._client.chat.completions.create(
                model=self.model,
                max_tokens=self.max_tokens,
                messages=messages,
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
    """Return a plausible, clearly-fake answer so the notebooks can be tested offline:
    JSON for a Stage B call, a markdown threat table for the Stage A prompt."""
    if "<category_code>" not in user:
        return ("[MOCK] Canned Stage A answer. Switch llm.provider in config.yaml.\n\n"
                "| # | Interaction | Originator | ID | Threat Title | Description | Assumptions |\n"
                "|---|---|---|---|---|---|---|\n"
                "| 1 | Parent -> Web App | DF | L.1.1 | [MOCK] Linking | [MOCK] placeholder | [MOCK] none |\n"
                "| 2 | Web App -> Video DB | D | DD.1 | [MOCK] Data disclosure | [MOCK] placeholder | [MOCK] none |\n")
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


def from_config(cfg: dict, **overrides) -> LLM:
    """Build the client from config.yaml's `llm` block; keyword overrides win (e.g. max_tokens=16000)."""
    c = {**cfg["llm"], **overrides}
    return LLM(
        provider=c.get("provider", "mock"),
        model=c.get("model", "mock"),
        temperature=None if c.get("temperature") is None else float(c["temperature"]),
        max_tokens=int(c.get("max_tokens", 2000)),
        base_url=c.get("base_url") or (os.environ.get("OPENAI_BASE_URL") if c.get("provider") == "openai" else None),
        params=dict(c.get("params") or {}),
    )
