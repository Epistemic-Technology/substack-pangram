"""TypeSafe Jev (System One decision model): typed multiple-choice answers with probabilities, no generated text.

Ported from mc-lit-review's engine (docs there: docs/jev.md). POST {base_url}/v1/systemone with
  {"model": ..., "state": <str|obj>, "questions": {name: {"type": "choice", "instructions": ..., "criteria": {...}}}}
Response: {"model": ..., "answers": {name: {"type": "choice", "choice": ..., "probabilities": {...}, "confidence": ...}},
           "usage": {"input_tokens": n, ...}}. Confidence is derived from the distribution: (N*p_max - 1)/(N - 1).
"""
from __future__ import annotations

import json
import time
from typing import Any

import requests


class JevFatal(RuntimeError):
    """Authentication or billing failure: retrying will not help."""


class JevClient:
    def __init__(self, api_key: str | None, model: str, base_url: str, timeout: float = 60.0, user_agent: str = "substack-pangram") -> None:
        if not api_key:
            raise JevFatal("TYPESAFE_API_KEY is not set (add it to the credentials env file)")
        self.model = model
        self.url = base_url.rstrip("/") + "/v1/systemone"
        self.timeout = timeout
        self._s = requests.Session()
        self._s.headers.update({"Authorization": f"Bearer {api_key}", "Content-Type": "application/json", "User-Agent": user_agent})

    def ask(self, state: dict[str, Any], questions: dict[str, dict[str, Any]], body_key: str = "body") -> dict[str, Any]:
        """Returns {"answers": {name: {"choice", "probabilities", "confidence"}}, "model", "input_tokens", "output_tokens",
        "shrinks", "error"}. Retries 429/5xx with backoff; when the state overflows the token budget, cuts the body to
        70% and retries (up to three times)."""
        out: dict[str, Any] = {"answers": None, "model": self.model, "input_tokens": None, "output_tokens": None, "shrinks": 0, "error": None}
        backoff = 2.0
        for _ in range(9):
            payload = json.dumps({"model": self.model, "state": state, "questions": questions}, ensure_ascii=False).encode("utf-8")
            try:
                r = self._s.post(self.url, data=payload, timeout=self.timeout)
            except requests.RequestException as e:
                out["error"] = f"connection: {e}"
                return out
            if r.status_code in (429, 529) or r.status_code >= 500:
                ra = r.headers.get("Retry-After")
                time.sleep(min(float(ra) if ra and ra.replace(".", "", 1).isdigit() else backoff, 60))
                backoff = min(backoff * 2, 60)
                continue
            if r.status_code in (401, 402, 403):
                raise JevFatal(f"jev http {r.status_code}: {r.text[:300]}")
            if r.status_code == 400 and "max_tokens_exceeded" in r.text and state.get(body_key) and out["shrinks"] < 3:
                body = str(state[body_key]).rstrip()
                state = {**state, body_key: body[: int(len(body) * 0.7)] + "\n\n[The text continues; it was cut here for length.]"}
                out["shrinks"] += 1
                continue
            if r.status_code != 200:
                out["error"] = f"api_{r.status_code}: {r.text[:200]}"
                return out
            d = r.json()
            answers: dict[str, dict[str, Any]] = {}
            for name, a in (d.get("answers") or {}).items():
                probs = {k: float(v) for k, v in (a.get("probabilities") or {}).items()}
                choice = a.get("choice") or (max(probs, key=probs.get) if probs else None)
                conf = a.get("confidence")
                answers[name] = {"choice": choice, "probabilities": probs, "confidence": float(conf) if conf is not None else None}
            usage = d.get("usage") or {}
            out.update({"answers": answers, "model": str(d.get("model") or self.model),
                        "input_tokens": int(usage.get("input_tokens") or 0), "output_tokens": int(usage.get("output_tokens") or 0)})
            return out
        out["error"] = "rate_limit: gave up after repeated 429/5xx"
        return out
