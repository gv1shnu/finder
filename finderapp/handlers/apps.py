"""open_app handler: fuzzy-match the requested name to an installed app, launch it."""
from __future__ import annotations

import difflib
import sys

from ..config import Config
from ..platform import launch_app, list_installed_apps


def handle_open_app(cfg: Config, intent: dict) -> int:
    name = (intent.get("app") or intent.get("query") or "").strip()
    if not name:
        print("No application name understood from your request.", file=sys.stderr)
        return 2

    installed = list_installed_apps()
    target = name

    # Try to resolve to an actual installed app so a rough name still works.
    lowered = {a.lower(): a for a in installed}
    if name.lower() in lowered:
        target = lowered[name.lower()]
    else:
        # substring match first (e.g. "code" -> "Visual Studio Code")
        subs = [a for a in installed if name.lower() in a.lower()]
        if subs:
            target = min(subs, key=len)
        else:
            close = difflib.get_close_matches(name, installed, n=1, cutoff=0.6)
            if close:
                target = close[0]

    ok, msg = launch_app(target)
    print(msg if ok else f"{msg}")
    if not ok and installed:
        # Only suggest genuinely-close names; avoid noisy unrelated guesses.
        guesses = difflib.get_close_matches(name, installed, n=5, cutoff=0.5)
        if guesses:
            print("Did you mean: " + ", ".join(guesses) + "?")
    return 0 if ok else 1
