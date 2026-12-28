"""finder command-line interface.

Usage:
  finder "<natural language request>"     run a request
  finder index [--reindex]                build/update the search index
  finder status                           show index + config summary
  finder config                           print the config file path

Examples:
  finder "find me the image with kids playing in rain"
  finder "find the document with my 2025 expense tracker"
  finder "open up valorant"
  finder "create a new veracrypt container with 50gb, ask me for the password"
"""
from __future__ import annotations

import argparse
import shlex
import sys

from . import __version__
from .config import Config, CONFIG_PATH
from .llm import Ollama, OllamaError
from .router import parse_plan
from .server import ensure_running
from .handlers.search import handle_find_image, handle_find_video, handle_find_document
from .handlers.apps import handle_open_app
from .handlers.veracrypt import handle_veracrypt_create
from .handlers.shell import handle_shell


def _dispatch(cfg: Config, step: dict, top_k: int, open_top: bool) -> int:
    action = step.get("action", "unknown")
    if action == "find_image":
        return handle_find_image(cfg, step, top_k, open_top)
    if action == "find_video":
        return handle_find_video(cfg, step, top_k, open_top)
    if action == "find_document":
        return handle_find_document(cfg, step, top_k, open_top)
    if action == "open_app":
        return handle_open_app(cfg, step)
    if action == "veracrypt_create":
        return handle_veracrypt_create(cfg, step)
    if action == "shell":
        return handle_shell(cfg, step)
    print("Sorry, I couldn't map that part of the request to an action.")
    return 1


def _run_request(prompt: str, top_k: int, open_top: bool) -> int:
    cfg = Config.load()
    ollama = Ollama(cfg)
    ensure_running(cfg.ollama_host)
    try:
        plan = parse_plan(ollama, prompt)
    except OllamaError as e:
        print(f"error: {e}", file=sys.stderr)
        return 3

    multi = len(plan) > 1
    worst = 0
    for i, step in enumerate(plan, 1):
        if multi:
            print(f"\n─── step {i}/{len(plan)}: {step.get('action')} ───")
        rc = _dispatch(cfg, step, top_k, open_top)
        worst = worst or rc  # remember the first non-zero, but keep going
    return worst


def _cmd_index(args) -> int:
    cfg = Config.load()
    kinds = None if not args.kind else set(args.kind)
    scope = f" ({', '.join(sorted(kinds))} only)" if kinds else ""
    print(f"Indexing {len(cfg.scan_dirs)} folder(s){scope}: {', '.join(cfg.scan_dirs)}")
    from .indexer import build_index

    ensure_running(cfg.ollama_host)
    try:
        stats = build_index(cfg, reindex=args.reindex, kinds=kinds)
    except OllamaError as e:
        print(f"error: {e}", file=sys.stderr)
        return 3
    print(
        f"\nDone. images={stats['images']} documents={stats['documents']} "
        f"videos={stats.get('videos', 0)} skipped={stats['skipped']} "
        f"errors={stats['errors']} pruned={stats.get('pruned', 0)}"
    )
    return 0


def _cmd_status(_args) -> int:
    cfg = Config.load()
    from .store import Store

    store = Store()
    counts = store.counts()
    store.close()
    print(f"finder {__version__}")
    print(f"config:      {CONFIG_PATH}")
    print(f"ollama:      {cfg.ollama_host}")
    print(f"models:      router={cfg.router_model} vision={cfg.vision_model} embed={cfg.embed_model}")
    print(f"scan dirs:   {', '.join(cfg.scan_dirs) or '(none)'}")
    print(f"indexed:     images={counts.get('image', 0)} "
          f"videos={counts.get('video', 0)} documents={counts.get('document', 0)}")
    return 0


def _cmd_config(_args) -> int:
    Config.load()  # ensure it exists
    print(CONFIG_PATH)
    return 0


HELP = """finder — offline, local natural-language file & action agent

Usage:
  finder "<natural language request>"   understand and run a request
  finder index [--reindex]              build/update the search index
  finder status                         show index + config summary
  finder config                         print the config file path
  finder --interactive                  keep asking for requests until you quit

Options (for requests):
  --top N     number of search results (default 5)
  --open      reveal the top search result in the file manager
  --version   print version

Examples:
  finder "find me the image with kids playing in rain"
  finder "find the document with my 2025 expense tracker"
  finder "open up valorant"
  finder "create a new veracrypt container with 50gb, ask me for the password"
"""

SUBCOMMANDS = {"index", "status", "config"}


def _interactive() -> int:
    """Read requests one per line, so finder can be used from a double-click."""
    print("Type a request in plain English, for example: find the image with kids in the rain")
    print("Type `index` first to scan your folders, `status` to see what is indexed, `quit` to leave.\n")
    while True:
        try:
            line = input("finder> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if line.lower() in ("quit", "exit"):
            return 0
        if not line:
            continue
        first = line.split()[0]
        try:
            main(shlex.split(line) if first in SUBCOMMANDS else [line])
        except KeyboardInterrupt:
            print("\nStopped.")
        except (SystemExit, ValueError):
            pass  # a mistyped option: argparse has already explained it
        print()


def main(argv: list[str] | None = None) -> int:
    # Windows consoles default to cp1252, which cannot print every file name.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    argv = list(sys.argv[1:] if argv is None else argv)

    if not argv or argv[0] in ("-h", "--help"):
        print(HELP)
        return 0
    if argv[0] == "--version":
        print(f"finder {__version__}")
        return 0
    if argv == ["--interactive"]:
        return _interactive()

    # Explicit subcommands take priority; anything else is a free-form request.
    if argv[0] in SUBCOMMANDS:
        sub = argparse.ArgumentParser(prog=f"finder {argv[0]}")
        if argv[0] == "index":
            sub.add_argument("--reindex", action="store_true",
                             help="reprocess every file, ignoring mtimes")
            sub.add_argument("--kind", action="append",
                             choices=["image", "video", "document"],
                             help="restrict to a kind (repeatable); default all")
            return _cmd_index(sub.parse_args(argv[1:]))
        if argv[0] == "status":
            return _cmd_status(sub.parse_args(argv[1:]))
        if argv[0] == "config":
            return _cmd_config(sub.parse_args(argv[1:]))

    # Free-form request: pull out our flags, treat the rest as the prompt.
    rp = argparse.ArgumentParser(prog="finder", add_help=False)
    rp.add_argument("--top", type=int, default=5)
    rp.add_argument("--open", action="store_true")
    opts, rest = rp.parse_known_args(argv)
    request = " ".join(rest).strip()
    if not request:
        print(HELP)
        return 0
    return _run_request(request, opts.top, opts.open)


if __name__ == "__main__":
    sys.exit(main())
