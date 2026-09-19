"""Thin client for a local Ollama server.

Everything here talks to http://localhost:11434 only. No request ever leaves the
machine, which is what makes finder fully offline at runtime.
"""
from __future__ import annotations

import base64
import json
from typing import Any

import requests

from .config import Config


class OllamaError(RuntimeError):
    pass


class Ollama:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.host = cfg.ollama_host.rstrip("/")

    def _post(self, path: str, payload: dict[str, Any], timeout: int = 300) -> dict:
        try:
            r = requests.post(f"{self.host}{path}", json=payload, timeout=timeout)
        except requests.exceptions.ConnectionError as e:
            raise OllamaError(
                f"Cannot reach Ollama at {self.host}. Is it running? Try `ollama serve`."
            ) from e
        if r.status_code != 200:
            raise OllamaError(f"Ollama {path} returned {r.status_code}: {r.text[:200]}")
        return r.json()

    def generate(self, model: str, prompt: str, images: list[str] | None = None,
                 json_mode: bool = False, system: str | None = None) -> str:
        """Single-shot text generation. `images` are file paths for vision models."""
        payload: dict[str, Any] = {"model": model, "prompt": prompt, "stream": False}
        if system:
            payload["system"] = system
        if json_mode:
            payload["format"] = "json"
        if images:
            payload["images"] = [self._encode_image(p) for p in images]
        data = self._post("/api/generate", payload)
        return data.get("response", "")

    def embed(self, text: str) -> list[float]:
        data = self._post(
            "/api/embeddings",
            {"model": self.cfg.embed_model, "prompt": text},
            timeout=120,
        )
        vec = data.get("embedding")
        if not vec:
            raise OllamaError(f"Empty embedding for model {self.cfg.embed_model}")
        return vec

    @staticmethod
    def _encode_image(path: str) -> str:
        with open(path, "rb") as f:
            return base64.b64encode(f.read()).decode("ascii")

    def json_generate(self, model: str, prompt: str, system: str | None = None) -> dict:
        """Generate and parse a JSON object, tolerating code-fence wrappers."""
        raw = self.generate(model, prompt, json_mode=True, system=system)
        return _extract_json(raw)


def _extract_json(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.lower().startswith("json"):
            raw = raw[4:]
    start, end = raw.find("{"), raw.rfind("}")
    if start != -1 and end != -1:
        raw = raw[start : end + 1]
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        raise OllamaError(f"Model did not return valid JSON: {raw[:200]}") from e
