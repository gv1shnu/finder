"""Cross-platform OS integration: launching apps and revealing files.

Uses only sys.platform + subprocess so there are no OS-specific dependencies.
Supports macOS and Windows (with a Linux best-effort fallback).
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

IS_MAC = sys.platform == "darwin"
IS_WIN = sys.platform.startswith("win")


def reveal_in_file_manager(path: str) -> None:
    """Open the OS file manager with the file selected/highlighted."""
    p = str(Path(path))
    try:
        if IS_MAC:
            subprocess.run(["open", "-R", p], check=False)
        elif IS_WIN:
            subprocess.run(["explorer", "/select,", p], check=False)
        else:
            subprocess.run(["xdg-open", str(Path(p).parent)], check=False)
    except FileNotFoundError:
        pass


def list_installed_apps() -> list[str]:
    """Return a list of installed application names for fuzzy matching."""
    names: list[str] = []
    if IS_MAC:
        for base in ("/Applications", "/System/Applications", str(Path.home() / "Applications")):
            d = Path(base)
            if d.exists():
                names += [p.stem for p in d.glob("*.app")]
    elif IS_WIN:
        import os

        start_menus = [
            Path(os.environ.get("ProgramData", r"C:\ProgramData"))
            / "Microsoft/Windows/Start Menu/Programs",
            Path(os.environ.get("AppData", "")) / "Microsoft/Windows/Start Menu/Programs",
        ]
        for d in start_menus:
            if d.exists():
                names += [p.stem for p in d.rglob("*.lnk")]
    else:
        for base in ("/usr/share/applications", str(Path.home() / ".local/share/applications")):
            d = Path(base)
            if d.exists():
                names += [p.stem for p in d.glob("*.desktop")]
    # de-dup, preserve order
    seen: set[str] = set()
    out: list[str] = []
    for n in names:
        if n.lower() not in seen:
            seen.add(n.lower())
            out.append(n)
    return out


def launch_app(name: str) -> tuple[bool, str]:
    """Launch an app by (possibly fuzzy) name. Returns (ok, message)."""
    if IS_MAC:
        # `open -a` handles its own fuzzy resolution against app names.
        r = subprocess.run(["open", "-a", name], capture_output=True, text=True)
        if r.returncode == 0:
            return True, f"Opened {name}."
        return False, r.stderr.strip() or f"Could not open {name!r}."
    if IS_WIN:
        try:
            # `start "" name` resolves registered apps and Start-menu shortcuts.
            subprocess.run(["cmd", "/c", "start", "", name], check=True)
            return True, f"Opened {name}."
        except subprocess.CalledProcessError as e:
            return False, str(e)
    try:
        subprocess.Popen([name])
        return True, f"Opened {name}."
    except FileNotFoundError:
        return False, f"Could not open {name!r}."
