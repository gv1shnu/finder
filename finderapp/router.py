"""Turn a natural-language prompt into an ordered *plan* of steps.

A single request may contain several actions ("find my photoshoot and open
paint"), so the planner always returns a list. Steps map either to a specialized
handler (better UX/safety) or to a generic `shell` step that can accomplish
*anything* else — the escape hatch that keeps finder open-ended rather than
limited to a fixed menu of four actions.
"""
from __future__ import annotations

import sys

from .llm import Ollama

VALID_ACTIONS = {
    "find_image",
    "find_video",
    "find_document",
    "open_app",
    "veracrypt_create",
    "shell",
    "unknown",
}


def _os_name() -> str:
    if sys.platform == "darwin":
        return "macOS"
    if sys.platform.startswith("win"):
        return "Windows"
    return "Linux"


def _system_prompt() -> str:
    return f"""You are the planner for a local, offline desktop assistant running on {_os_name()}.
Convert the user's request into a JSON plan of one or more ordered steps.
Return exactly: {{"steps": [ step, ... ]}} and nothing else.

Each step is an object with an "action" from this list:
- "find_image":       locate images/photos by visual content. fields: query, after, before
- "find_video":       locate videos/clips by visual content.  fields: query, after, before
- "find_document":    locate documents by text content.  fields: query, after, before
- "open_app":         launch an application or game.      fields: app
- "veracrypt_create": create a VeraCrypt encrypted container. fields: size_gb
                      (this step already prompts for the password itself —
                      NEVER add a separate step for asking/entering the password)
- "shell":            ANY other system/desktop task (create/move/rename/zip files,
                      screenshots, media, network, settings, installs, etc.).
                      fields: task  (a clear, self-contained description of the task)

Rules:
- A request may contain MULTIPLE actions. Emit one step per action, in order.
  Example: "find my photoshoot on jan 2026 and open paint" ->
    {{"steps": [
       {{"action": "find_image", "query": "photoshoot",
         "after": "2026-01-01", "before": "2026-01-31"}},
       {{"action": "open_app", "app": "paint"}}
    ]}}
- For find_* the "query" is ONLY the described content. Put any time constraint in
  "after"/"before" as YYYY-MM-DD dates (infer the correct month/year boundaries).
  Omit after/before when the request has no time constraint.
- For open_app extract just the app/game name.
- Use "shell" for anything the specific actions do not cover. Never force an
  unrelated request into find_*/open_app — prefer a "shell" step with a precise
  "task" description instead.
- If a request truly makes no sense, emit a single step {{"action": "unknown"}}.
- Output ONLY the JSON object."""


def parse_plan(ollama: Ollama, prompt: str) -> list[dict]:
    data = ollama.json_generate(ollama.cfg.router_model, prompt, system=_system_prompt())
    steps = data.get("steps")
    # Tolerate a model that returns a single step object instead of a plan.
    if steps is None and "action" in data:
        steps = [data]
    if not isinstance(steps, list) or not steps:
        return [{"action": "unknown"}]
    cleaned: list[dict] = []
    for step in steps:
        if not isinstance(step, dict):
            continue
        action = step.get("action", "unknown")
        if action not in VALID_ACTIONS:
            action = "unknown"
        step["action"] = action
        cleaned.append(step)
    return cleaned or [{"action": "unknown"}]
