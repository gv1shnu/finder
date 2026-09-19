"""Walk the configured folders and build the searchable index.

Design goals:
- Offline: images are captioned by a local vision model; text is embedded by a
  local embedding model. Nothing is uploaded.
- Iterative & efficient: a file is (re)processed only when its mtime changed
  since the last run, so repeat `finder index` calls are cheap.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Iterator

from .config import Config
from .extract import extract_text
from .llm import Ollama
from .store import Store
from .video import extract_frame

# The vision model gets the filename + a parsed source handle as context. This is
# the single biggest recognition win: filenames like "palaktiwarii_17…​.jpg" carry
# a reliable identity signal that pixels alone make the model guess (and often get
# wrong, e.g. inventing a different celebrity). We also forbid fabricating a name
# from looks, and forbid the "Here is a description…" preamble.
CAPTION_PROMPT = """You are labeling an image for a personal, offline search index.

Context you may use to identify the subject:
- filename: "{name}"
- source account/handle: "{handle}"

Write 1-3 dense, literal sentences. Include: the main subject(s), what they are
doing, appearance/clothing, the setting, and any visible text, logos or watermarks.

Identity rules (important):
- The handle often names the person or channel. If the handle plausibly maps to a
  specific real person and this is a portrait, use that name (e.g. handle
  "palaktiwarii" -> "Palak Tiwari").
- If the subject is a recognizable fictional / video-game / anime / movie
  character, name the character AND the franchise.
- Do NOT invent a specific celebrity name from looks alone. If you are not
  reasonably sure, describe the person generically ("a young woman").
Output ONLY the description. No preamble, no "Here is...", no quotes."""

# Leading token(s) before the first long numeric run in a social-media filename.
_HANDLE_RE = re.compile(r"^([A-Za-z0-9._]+?)_\d{6,}")

# Defensive cleanup if a model still emits a preamble despite instructions.
_PREAMBLE_RE = re.compile(r"^\s*Here.*?(?:search index|description)[:.]?\s*", re.I | re.S)


def source_handle(filename: str) -> str:
    """Parse a source handle from a filename, e.g. 'palaktiwarii_1789…' -> 'palaktiwarii'."""
    m = _HANDLE_RE.match(filename)
    raw = m.group(1) if m else Path(filename).stem
    return raw.strip("._")


def _clean_caption(text: str) -> str:
    return _PREAMBLE_RE.sub("", text).strip().strip('"')


def _iter_files(cfg: Config, kinds: set[str] | None = None) -> Iterator[tuple[Path, str]]:
    """Yield (path, kind) for every indexable file under the scan dirs.

    `kinds` optionally restricts to a subset of {image, video, document}.
    """
    image_exts = set(cfg.image_exts)
    doc_exts = set(cfg.doc_exts)
    video_exts = set(cfg.video_exts)
    max_bytes = cfg.max_file_mb * 1024 * 1024
    for root in cfg.scan_dirs:
        base = Path(root).expanduser()
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if not p.is_file() or p.name.startswith("."):
                continue
            ext = p.suffix.lower()
            kind = ("image" if ext in image_exts
                    else "document" if ext in doc_exts
                    else "video" if ext in video_exts
                    else None)
            if not kind or (kinds is not None and kind not in kinds):
                continue
            try:
                if p.stat().st_size > max_bytes:
                    continue
            except OSError:
                continue
            yield p, kind


def build_index(cfg: Config, reindex: bool = False, verbose: bool = True,
                kinds: set[str] | None = None) -> dict:
    ollama = Ollama(cfg)
    store = Store()
    stats = {"images": 0, "documents": 0, "videos": 0, "skipped": 0, "errors": 0}
    try:
        for path, kind in _iter_files(cfg, kinds):
            sp = str(path)
            try:
                mtime = path.stat().st_mtime
            except OSError:
                continue
            if not reindex and store.mtime_of(sp) == mtime:
                stats["skipped"] += 1
                continue

            try:
                if kind in ("image", "video"):
                    frame = None
                    if kind == "video":
                        frame = extract_frame(path)
                        if frame is None:
                            stats["skipped"] += 1
                            continue
                        image_path = str(frame)
                    else:
                        image_path = sp
                    prompt = CAPTION_PROMPT.format(
                        name=path.name, handle=source_handle(path.name)
                    )
                    try:
                        content = _clean_caption(
                            ollama.generate(cfg.vision_model, prompt, images=[image_path])
                        )
                    finally:
                        if frame is not None:
                            frame.unlink(missing_ok=True)
                else:
                    content = extract_text(path).strip()
                if not content:
                    stats["skipped"] += 1
                    continue
                # Prefix the filename: names often carry intent ("expense_tracker_2025").
                embed_input = f"{path.name}\n{content}"
                vec = ollama.embed(embed_input)
                store.upsert(sp, kind, content, mtime, path.stat().st_size, vec)
                stats[kind + "s"] += 1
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
