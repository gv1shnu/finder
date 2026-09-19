"""Configuration for finder.

All settings live in a single JSON file under the user's home directory so the
tool behaves identically on macOS and Windows. Anything the user is likely to
tweak (which folders to index, which models to use) lives here.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path


def _default_home() -> Path:
    """Return ~/.finder, the per-user data directory (index db, config, cache)."""
    return Path(os.environ.get("FINDER_HOME", Path.home() / ".finder"))


HOME = _default_home()
CONFIG_PATH = HOME / "config.json"
DB_PATH = HOME / "index.db"


def _default_scan_dirs() -> list[str]:
    home = Path.home()
    candidates = [
        home / "Pictures",
        home / "Documents",
        home / "Downloads",
        home / "Desktop",
    ]
    return [str(p) for p in candidates if p.exists()]


@dataclass
class Config:
    # Ollama connection (local only — no data leaves the machine).
    ollama_host: str = "http://localhost:11434"

    # Model used to turn a natural-language prompt into a structured intent.
    router_model: str = "gemma3:27b"
    # Multimodal model used to caption images at index time. qwen2.5vl is a
    # stronger recognizer/OCR than gemma3; :32b is the largest that fits a 48GB
    # machine comfortably. Use a smaller variant (qwen2.5vl:7b) or gemma3:27b on
    # tighter hardware — see docs/DECISIONS.md.
    vision_model: str = "qwen2.5vl:32b"
    # Embedding model used for semantic search over captions/text.
    embed_model: str = "nomic-embed-text"

    # Folders walked by `finder index`.
    scan_dirs: list[str] = field(default_factory=_default_scan_dirs)

    # File-type routing.
    image_exts: list[str] = field(
        default_factory=lambda: [".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".heic", ".tiff"]
    )
    doc_exts: list[str] = field(
        default_factory=lambda: [".pdf", ".docx", ".txt", ".md", ".xlsx", ".csv", ".rtf"]
    )
    video_exts: list[str] = field(
        default_factory=lambda: [".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"]
    )

    # Skip files larger than this (MB) during indexing to stay fast.
    max_file_mb: int = 50

    def save(self) -> None:
        HOME.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(asdict(self), indent=2))

    @classmethod
    def load(cls) -> "Config":
        if CONFIG_PATH.exists():
            data = json.loads(CONFIG_PATH.read_text())
            known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
            return cls(**{k: v for k, v in data.items() if k in known})
        cfg = cls()
        cfg.save()  # write defaults on first run so the user can edit them
        return cfg
