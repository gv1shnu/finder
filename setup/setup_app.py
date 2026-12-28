"""Last part of the Finder installer: Ollama, the AI models and the `finder` command."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import common
from common import IS_WIN, ROOT, SetupError

sys.path.insert(0, str(ROOT))
from finderapp import server  # noqa: E402
from finderapp.config import CONFIG_PATH, Config  # noqa: E402

TIERS = [
    {"name": "large", "min_ram": 48, "min_vram": 24, "size_gb": 38,
     "router": "gemma3:27b", "vision": "qwen2.5vl:32b"},
    {"name": "medium", "min_ram": 24, "min_vram": 12, "size_gb": 15,
     "router": "gemma3:12b", "vision": "qwen2.5vl:7b"},
    {"name": "small", "min_ram": 0, "min_vram": 0, "size_gb": 4,
     "router": "gemma3:4b", "vision": "gemma3:4b"},
]


def configure() -> Config:
    """Keep an existing config; otherwise write one with models that suit this computer."""
    if CONFIG_PATH.exists():
        print(f"- Keeping your settings in {CONFIG_PATH}")
        return Config.load()
    tier = common.pick_tier(TIERS)
    cfg = Config(router_model=tier["router"], vision_model=tier["vision"])
    cfg.save()
    return cfg


def add_command() -> None:
    """Make `finder` work in every new terminal window."""
    if IS_WIN:
        _add_to_windows_path(str(ROOT))
        return
    link = Path.home() / ".local" / "bin" / "finder"
    link.parent.mkdir(parents=True, exist_ok=True)
    if link.exists() and not link.is_symlink():
        print(f"- Left {link} alone: another program is using that name")
        return
    link.unlink(missing_ok=True)
    link.symlink_to(ROOT / "finder")
    if str(link.parent) not in os.environ.get("PATH", "").split(":"):
        profile = Path.home() / ".zprofile"
        line = 'export PATH="$HOME/.local/bin:$PATH"  # added by the Finder installer\n'
        text = profile.read_text() if profile.exists() else ""
        if line not in text:
            with open(profile, "a") as f:
                f.write(("\n" if text and not text.endswith("\n") else "") + line)


def _add_to_windows_path(folder: str) -> None:
    import ctypes
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0,
                        winreg.KEY_READ | winreg.KEY_WRITE) as key:
        try:
            value, kind = winreg.QueryValueEx(key, "Path")
        except FileNotFoundError:
            value, kind = "", winreg.REG_EXPAND_SZ
        parts = [p for p in value.split(";") if p]
        if folder.lower() in (p.rstrip("\\").lower() for p in parts):
            return
        winreg.SetValueEx(key, "Path", 0, kind, ";".join(parts + [folder]))
    # tell Windows, so that new terminal windows see it without signing out
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x1A, 0, "Environment", 2, 5000, None)


def main() -> int:
    try:
        common.install_ollama(server)
        cfg = configure()
        if not server.ensure_running(cfg.ollama_host):
            raise SetupError(f"Ollama did not start at {cfg.ollama_host}. See runtime/ollama-server.log.")
        common.pull_models(cfg.ollama_host.rstrip("/"), [cfg.router_model, cfg.vision_model, cfg.embed_model])
        add_command()
    except (SetupError, OSError) as e:
        print(f"\nSetup stopped: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
