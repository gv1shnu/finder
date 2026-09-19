"""Generic `shell` handler — the open-ended escape hatch.

For any task the specialized handlers don't cover, a local LLM proposes a single
command appropriate for this OS. The command is ALWAYS shown with a plain-English
explanation and a risk flag, and is NEVER executed without an explicit typed
confirmation (default: no). This is what lets finder do "anything" while keeping
a human in the loop for every side effect.
"""
from __future__ import annotations

import subprocess
import sys

from ..config import Config
from ..llm import Ollama, OllamaError
from ..router import _os_name

_CMD_SYSTEM = """You translate a desktop task into ONE command line for {os}.
Return JSON only: {{"command": "...", "explanation": "one short sentence",
"risky": true/false}}.
- Produce a single command (chain with && if truly necessary).
- Use the correct shell for the OS ({shell}).
- Prefer non-destructive, idempotent commands. Set "risky" true if the command
  deletes/overwrites data, changes system settings, or is hard to undo.
- Do not include sudo unless the task clearly requires elevation.
- If the task is impossible or unsafe to express as one command, return
  {{"command": "", "explanation": "why", "risky": true}}."""


def _shell_kind() -> str:
    if sys.platform.startswith("win"):
        return "cmd.exe / PowerShell"
    return "bash/zsh (POSIX)"


def handle_shell(cfg: Config, intent: dict, assume_yes: bool = False) -> int:
    task = (intent.get("task") or intent.get("query") or "").strip()
    if not task:
        print("No task understood from your request.", file=sys.stderr)
        return 2

    ollama = Ollama(cfg)
    system = _CMD_SYSTEM.format(os=_os_name(), shell=_shell_kind())
    try:
        spec = ollama.json_generate(cfg.router_model, f"Task: {task}", system=system)
    except OllamaError as e:
        print(f"error: {e}", file=sys.stderr)
        return 3

    command = (spec.get("command") or "").strip()
    explanation = (spec.get("explanation") or "").strip()
    risky = bool(spec.get("risky"))

    if not command:
        print(f"Couldn't turn that into a safe command: {explanation or task}")
        return 1

    print(f"\nTask: {task}")
    print(f"Proposed command ({'RISKY' if risky else 'safe'}):\n")
    print(f"    {command}\n")
    if explanation:
        print(f"  {explanation}\n")

    if not assume_yes:
        prompt = "Run this command? (yes/no)" if not risky else \
                 "This may change or delete data. Run it? (yes/no)"
        ans = input(f"{prompt} ").strip().lower()
        if ans not in ("y", "yes"):
            print("Skipped.")
            return 1

    r = subprocess.run(command, shell=True)
    if r.returncode == 0:
        print("Done.")
        return 0
    print(f"Command exited with status {r.returncode}.", file=sys.stderr)
    return r.returncode
