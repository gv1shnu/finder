# Architecture

finder is a small pipeline: **natural language → structured intent → handler**.
Every component is local.

## Module map

| Module | Responsibility |
|---|---|
| `finderapp/cli.py` | Argument parsing, command dispatch, entry point (`finder`). |
| `finderapp/config.py` | Load/save `~/.finder/config.json`; defaults for scan dirs, models. |
| `finderapp/llm.py` | Ollama client: `generate` (text + vision), `embed`, JSON parsing. |
| `finderapp/router.py` | Prompt → validated intent JSON via the router model. |
| `finderapp/indexer.py` | Walk folders, caption images, extract doc text, embed, store. |
| `finderapp/extract.py` | Per-filetype text extraction (PDF/docx/xlsx/txt/…). |
| `finderapp/store.py` | SQLite vector store + numpy cosine search. |
| `finderapp/platform.py` | Cross-platform app launch + "reveal in file manager". |
| `finderapp/handlers/` | One module per action (`search`, `apps`, `veracrypt`). |

## The intent contract

The router returns exactly one JSON object:

```json
{
  "action": "find_image | find_document | open_app | veracrypt_create | unknown",
  "query":  "search text (find_* only)",
  "app":    "application name (open_app only)",
  "size_gb": 50,
  "ask_password": true
}
```

Keeping the LLM's output constrained to this shape means the rest of the system
is ordinary, testable code — the model never executes anything directly.

## Indexing pipeline

```
for each file under scan_dirs:
    if mtime unchanged since last run: skip          # incremental
    if image:  caption = vision_model.describe(image)
    else:      caption = extract_text(file)
    vector = embed_model(filename + "\n" + caption)
    store.upsert(path, kind, caption, mtime, size, vector)
prune rows whose file no longer exists
```

- **Images** rely on a multimodal model producing a literal caption; the caption
  (not the pixels) is what gets embedded and searched.
- **Filename is prepended** to the embed input because names carry intent
  (`expense_tracker_2025.xlsx`).
- **Text is capped** (`extract.MAX_CHARS`) so one huge file can't dominate and
  embedding stays fast.

## Search

Query text is embedded with the same model, then compared to stored vectors with
cosine similarity in numpy. For a personal machine (up to ~tens of thousands of
items) a full scan per query is well under a second. If the index grows much
larger, swap `store.search` for an ANN index (e.g. `sqlite-vec` / FAISS) — the
interface is small and isolated.

## Cross-platform strategy

- App launch: `open -a` (macOS), `start` (Windows), `Popen` (Linux).
- VeraCrypt: text-mode CLI on macOS/Linux (interactive password prompt);
  `VeraCrypt Format.exe` switches on Windows.
- All OS calls funnel through `platform.py` / the veracrypt handler, so adding a
  platform is localized.

## Data locations

- `~/.finder/config.json` — user config.
- `~/.finder/index.db` — SQLite index (captions, extracted text, embeddings).

Both are outside the repo and git-ignored.
