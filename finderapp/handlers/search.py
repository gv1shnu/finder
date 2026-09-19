"""find_image / find_document handlers: semantic search over the local index."""
from __future__ import annotations

import sys
from datetime import datetime, timezone

from ..config import Config
from ..llm import Ollama
from ..store import Store
from ..platform import reveal_in_file_manager


def _to_epoch(date_str: str | None, end_of_day: bool = False) -> float | None:
    """Parse a YYYY-MM-DD date to an epoch timestamp; None if unparseable."""
    if not date_str:
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y-%m", "%Y"):
        try:
            dt = datetime.strptime(date_str.strip(), fmt)
            if end_of_day:
                dt = dt.replace(hour=23, minute=59, second=59)
            return dt.replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            continue
    return None


def _search(cfg: Config, intent: dict, kind: str, top_k: int, open_top: bool) -> int:
    query = (intent.get("query") or "").strip()
    if not query:
        print("No search text understood from your request.", file=sys.stderr)
        return 2
    date_from = _to_epoch(intent.get("after"))
    date_to = _to_epoch(intent.get("before"), end_of_day=True)

    ollama = Ollama(cfg)
    store = Store()
    widened = False
    try:
        qvec = ollama.embed(query)
        results = store.search(qvec, kind=kind, top_k=top_k,
                               date_from=date_from, date_to=date_to)
        # A date phrase like "of 2025" is often part of the *content*, not the
        # file's date. If the date filter excludes everything, fall back to an
        # unfiltered search (no extra embedding cost) rather than miss the file.
        if not results and (date_from is not None or date_to is not None):
            results = store.search(qvec, kind=kind, top_k=top_k)
            widened = True
    finally:
        store.close()

    label = {"image": "image", "video": "video", "document": "document"}.get(kind, kind)
    span = ""
    if intent.get("after") or intent.get("before"):
        span = f" (between {intent.get('after', '…')} and {intent.get('before', '…')})"
    if not results:
        print(f"No {label}s match {query!r}{span}.")
        print("Run `finder index` first if you haven't.")
        return 1

    if widened:
        print(f"No {label}s in that date range — showing closest matches overall.\n")
    print(f"Top {label} matches for {query!r}{'' if widened else span}:\n")
    for i, r in enumerate(results, 1):
        pct = int(r["score"] * 100)
        snippet = r["content"].replace("\n", " ")
        if len(snippet) > 100:
            snippet = snippet[:100] + "…"
        print(f"  {i}. [{pct:>3}%] {r['path']}")
        print(f"        {snippet}\n")

    if open_top and results:
        reveal_in_file_manager(results[0]["path"])
    return 0


def handle_find_image(cfg: Config, intent: dict, top_k: int = 5, open_top: bool = False) -> int:
    return _search(cfg, intent, "image", top_k, open_top)


def handle_find_video(cfg: Config, intent: dict, top_k: int = 5, open_top: bool = False) -> int:
    return _search(cfg, intent, "video", top_k, open_top)


def handle_find_document(cfg: Config, intent: dict, top_k: int = 5, open_top: bool = False) -> int:
    return _search(cfg, intent, "document", top_k, open_top)
