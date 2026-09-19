# finder

An **offline, local, natural-language agent** for your files and desktop. Type a
plain-English request in your terminal (macOS or Windows) and finder figures out
what you meant and does it — without sending anything to the cloud.

```
finder "find me the image with kids playing in rain"
finder "find the document with my 2025 expense tracker"
finder "open up valorant"
finder "create a new veracrypt container with 50gb, ask me for the password"
```

Everything runs against a **local [Ollama](https://ollama.com) server** and a
local SQLite index. No account, no API key, no network at runtime.

---

## How it works

```
your prompt ──► router (local LLM) ──► {action, params} ──► handler
                                                             ├─ find_image      → semantic search over image captions
                                                             ├─ find_document   → semantic search over document text
                                                             ├─ open_app        → fuzzy match + launch
                                                             └─ veracrypt_create→ build command + prompt for password
```

1. **Router** — a local LLM (default `gemma3:27b`) converts your free-form
   request into a small, validated JSON intent. This is the only free-form step.
2. **Semantic index** — `finder index` walks your folders once and builds a
   searchable index:
   - **Images** are captioned by a local multimodal model (gemma3 *sees* the
     image), and the caption is embedded.
   - **Documents** (PDF, docx, xlsx, txt, md, csv) have their text extracted and
     embedded.
   - Embeddings come from a local model (`nomic-embed-text`).
3. **Search** embeds your query and ranks index entries by cosine similarity.
4. **Actions** (`open_app`, `veracrypt_create`) are handled with plain,
   cross-platform OS calls.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for details and
[docs/DECISIONS.md](docs/DECISIONS.md) for why it's built this way.

---

## Requirements

- **[Ollama](https://ollama.com)** running locally (`ollama serve`).
- Models pulled once (needs internet only for the pull):
  ```bash
  ollama pull gemma3:27b          # router + vision (any multimodal model works)
  ollama pull nomic-embed-text    # embeddings
  ```
  Smaller/faster models work too — set them in the config (see below).
- **Python 3.10+**.

## Setup

```bash
cd finder
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt   # Windows: .venv\Scripts\pip install -r requirements.txt
```

Put finder on your PATH (optional):

```bash
# macOS / Linux
ln -s "$(pwd)/finder" /usr/local/bin/finder
# Windows: add this folder to PATH, then use finder.bat
```

Or install it as a proper command:

```bash
.venv/bin/pip install -e .
```

## First run

```bash
finder index          # build the index (first run captions every image — slow once)
finder status         # see what's indexed and which models are used
finder "find me the image with kids playing in rain"
```

`finder index` is **incremental**: later runs only touch files whose modified
time changed, so keeping the index fresh is cheap. Run it on a schedule if you like.

---

## Commands

| Command | What it does |
|---|---|
| `finder "<request>"` | Understand and run a natural-language request |
| `finder index [--reindex]` | Build/update the index (`--reindex` reprocesses everything) |
| `finder status` | Show config + how many items are indexed |
| `finder config` | Print the config file path |
| `finder "<request>" --open` | Also reveal the top search result in the file manager |
| `finder "<request>" --top 10` | Return more search results |

## Configuration

Config lives at `~/.finder/config.json` (created on first run). Edit it to change
scan folders or models:

```json
{
  "ollama_host": "http://localhost:11434",
  "router_model": "gemma3:27b",
  "vision_model": "gemma3:27b",
  "embed_model": "nomic-embed-text",
  "scan_dirs": ["/Users/you/Pictures", "/Users/you/Documents"],
  "max_file_mb": 50
}
```

The index database is at `~/.finder/index.db`. Delete it to start fresh.

## Privacy & safety

- **Offline at runtime.** Only connections are to `localhost:11434` (Ollama).
- **VeraCrypt passwords** are never handled by finder on macOS/Linux — VeraCrypt
  prompts you directly. Container creation always asks for confirmation first.
- Nothing is deleted or overwritten without a prompt.

## Status

v0.1 — supports the four flows above. See [docs/DECISIONS.md](docs/DECISIONS.md)
for the roadmap and known limitations.
