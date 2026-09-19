"""Walk the configured folders and build the searchable index.

Design goals:
- Offline: images are captioned by a local vision model; text is embedded by a
  local embedding model. Nothing is uploaded.
- Iterative & efficient: a file is (re)processed only when its mtime changed
  since the last run, so repeat `finder index` calls are cheap.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Iterator

from .config import Config
from .extract import extract_text
from .llm import Ollama
from .store import Store

CAPTION_PROMPT = (
    "Describe this image in one or two dense sentences for a search index. "
    "Name the main subjects, actions, setting, and notable objects or text. "
    "Be literal and specific; do not editorialize."
)


def _iter_files(cfg: Config) -> Iterator[tuple[Path, str]]:
    """Yield (path, kind) for every indexable file under the scan dirs."""
    image_exts = set(cfg.image_exts)
    doc_exts = set(cfg.doc_exts)
    max_bytes = cfg.max_file_mb * 1024 * 1024
    for root in cfg.scan_dirs:
        base = Path(root).expanduser()
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if not p.is_file() or p.name.startswith("."):
                continue
            ext = p.suffix.lower()
            kind = "image" if ext in image_exts else "document" if ext in doc_exts else None
            if not kind:
                continue
            try:
                if p.stat().st_size > max_bytes:
                    continue
            except OSError:
                continue
            yield p, kind


def build_index(cfg: Config, reindex: bool = False, verbose: bool = True) -> dict:
    ollama = Ollama(cfg)
    store = Store()
    stats = {"images": 0, "documents": 0, "skipped": 0, "errors": 0}
    try:
        for path, kind in _iter_files(cfg):
            sp = str(path)
            try:
                mtime = path.stat().st_mtime
            except OSError:
                continue
            if not reindex and store.mtime_of(sp) == mtime:
                stats["skipped"] += 1
                continue

            try:
                if kind == "image":
                    content = ollama.generate(cfg.vision_model, CAPTION_PROMPT, images=[sp]).strip()
                else:
                    content = extract_text(path).strip()
                if not content:
                    stats["skipped"] += 1
                    continue
                # Prefix the filename: names often carry intent ("expense_tracker_2025").
                embed_input = f"{path.name}\n{content}"
                vec = ollama.embed(embed_input)
                store.upsert(sp, kind, content, mtime, path.stat().st_size, vec)
                stats["images" if kind == "image" else "documents"] += 1
                if verbose:
                    print(f"  indexed [{kind}] {path.name}", file=sys.stderr)
            except Exception as e:  # never let one file abort the whole run
                stats["errors"] += 1
                if verbose:
                    print(f"  error   {path.name}: {e}", file=sys.stderr)
        stats["pruned"] = store.prune_missing()
    finally:
        store.close()
    return stats
