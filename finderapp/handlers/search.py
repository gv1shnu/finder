"""find_image / find_document handlers: semantic search over the local index."""
from __future__ import annotations

import subprocess
import sys

from ..config import Config
from ..llm import Ollama
from ..store import Store
from ..platform import reveal_in_file_manager


def _search(cfg: Config, query: str, kind: str, top_k: int, open_top: bool) -> int:
    if not query:
        print("No search text understood from your request.", file=sys.stderr)
        return 2
    ollama = Ollama(cfg)
    store = Store()
    try:
        qvec = ollama.embed(query)
        results = store.search(qvec, kind=kind, top_k=top_k)
    finally:
        store.close()

    label = "image" if kind == "image" else "document"
    if not results:
        print(f"No {label}s indexed yet, or no match for: {query!r}")
        print("Run `finder index` first if you haven't.")
        return 1

    print(f"Top {label} matches for {query!r}:\n")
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
    return _search(cfg, intent.get("query", "").strip(), "image", top_k, open_top)


def handle_find_document(cfg: Config, intent: dict, top_k: int = 5, open_top: bool = False) -> int:
    return _search(cfg, intent.get("query", "").strip(), "document", top_k, open_top)
