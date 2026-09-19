"""Turn a natural-language prompt into a structured intent using a local LLM.

The router is intentionally the *only* place that uses free-form LLM reasoning
on the user's request. Everything downstream operates on a small, validated
JSON contract, which keeps behaviour predictable and testable.
"""
from __future__ import annotations

from .llm import Ollama

VALID_ACTIONS = {"find_image", "find_document", "open_app", "veracrypt_create", "unknown"}

SYSTEM = """You are the intent parser for a local, offline desktop assistant.
Convert the user's request into a single JSON object. Do not add commentary.

Choose exactly one "action" from:
- "find_image":      user wants to locate an image/photo by its visual content.
- "find_document":   user wants to locate a document/file by its textual content.
- "open_app":        user wants to launch/open an application or game.
- "veracrypt_create": user wants to create a new VeraCrypt encrypted container/volume.
- "unknown":         none of the above.

Return this shape:
{
  "action": "<one of the above>",
  "query":  "<search text, for find_* actions — the described content only>",
  "app":    "<application/game name, for open_app>",
  "size_gb": <number or null, for veracrypt_create>,
  "ask_password": <true/false, for veracrypt_create>
}

Rules:
- For find_* the "query" is the described content, NOT filler words. e.g.
  "find me the image with kids playing in rain" -> query "kids playing in rain".
- For open_app extract just the app name, e.g. "open up valorant" -> app "valorant".
- Omit keys that do not apply. Output ONLY the JSON object."""


def parse_intent(ollama: Ollama, prompt: str) -> dict:
    data = ollama.json_generate(ollama.cfg.router_model, prompt, system=SYSTEM)
    action = data.get("action", "unknown")
    if action not in VALID_ACTIONS:
        action = "unknown"
    data["action"] = action
    return data
