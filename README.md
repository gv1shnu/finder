# Local File Agent

![Python](https://img.shields.io/badge/python-3.10%2B-3776AB)
![Ollama](https://img.shields.io/badge/ollama-local%20LLM-000000)
![NumPy](https://img.shields.io/badge/numpy-1.26%2B-013243)
![Interface](https://img.shields.io/badge/interface-command%20line-555555)
![Platforms](https://img.shields.io/badge/platforms-macOS%20%7C%20Windows-blue)

An **offline, local, natural-language agent** for your files and desktop, run with
the `finder` command. Type a
plain-English request in your terminal (macOS or Windows) and finder figures out
what you meant and does it — without sending anything to the cloud.

```
finder "find me the image with kids playing in rain"
finder "find the video of a sunset over the ocean"
finder "find the document with my 2025 expense tracker"
finder "open up valorant"
finder "create a new veracrypt container with 50gb, ask me for the password"
finder "find my photoshoot from jan 2026, and open paint"   # multiple actions
finder "zip all the pdfs in my Downloads into archive.zip"   # anything else
```

Requests can contain **several actions at once**, can be **filtered by date**,
and aren't limited to a fixed menu — anything the built-in handlers don't cover
falls through to a general step that proposes a command, shows it to you, and
runs it only after you confirm.

Everything runs against a **local [Ollama](https://ollama.com) server** and a
local SQLite index. No account, no API key, no network at runtime.

## Preview

Find an image, a video, or a document by its content:

![find an image by content](docs/previews/find-image.svg)
![find a video by content](docs/previews/find-video.svg)
![find a document by content](docs/previews/find-document.svg)

Chain several actions in one request; create an encrypted container; and fall
back to a confirmed command for anything the built-in handlers don't cover:

![several actions in one request](docs/previews/multi-action.svg)
![create an encrypted VeraCrypt container](docs/previews/veracrypt.svg)
![propose, confirm, run any command](docs/previews/shell-action.svg)

> Previews illustrate typical output. Match scores and paths depend on your own
> files and models.

---

## How it works

```
your prompt ──► planner (local LLM) ──► [ step, step, … ] ──► handlers (in order)
                                                               ├─ find_image      → semantic search over image captions (+date filter)
                                                               ├─ find_video      → semantic search over video frame captions (+date filter)
                                                               ├─ find_document   → semantic search over document text  (+date filter)
                                                               ├─ open_app        → fuzzy match + launch
                                                               ├─ veracrypt_create→ build command + prompt for password
                                                               └─ shell           → propose a command, confirm, run  (the "anything" hatch)
```

1. **Planner** — a local LLM (default `gemma3:27b`) converts your free-form
   request into an ordered list of validated JSON steps. A single request can
   produce several steps ("find … *and* open …"), each run in turn. This is the
   only free-form-reasoning step; handlers themselves are plain code.
2. **Semantic index** — `finder index` walks your folders once and builds a
   searchable index:
   - **Images** are captioned by a local multimodal model (it *sees* the image),
     and the caption is embedded.
   - **Videos** get a representative frame extracted (ffmpeg) and captioned the
     same way, so clips are searchable by content.
   - **Documents** (PDF, docx, xlsx, txt, md, csv) have their text extracted and
     embedded.
   - Embeddings come from a local model (`nomic-embed-text`).
3. **Search** embeds your query and ranks index entries by cosine similarity,
   optionally narrowed to a date range ("from jan 2026").
4. **Actions** — `open_app` and `veracrypt_create` use plain cross-platform OS
   calls; anything else becomes a `shell` step: a local LLM proposes one command
   for your OS, finder shows it (flagging risky ones) and runs it only after you
   confirm.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for details and
[docs/DECISIONS.md](docs/DECISIONS.md) for why it's built this way.

---

## Install

Download the setup zip for your computer from the [latest release](https://github.com/gv1shnu/finder/releases/latest) and unzip it where you want to keep the app.

| | Mac | Windows |
|---|---|---|
| Needs | Apple silicon (M1 or newer), macOS 14+ | 64-bit Windows 10 or 11 |
| 1. Install | Double-click **Install Finder (macOS).command** | Double-click **Install Finder (Windows).bat** |
| 2. Open | Double-click **Start Finder (macOS).command** | Double-click **Start Finder (Windows).bat** |

The installer downloads everything the app needs: Python, the libraries, [Ollama](https://ollama.com) (unless you already have it) and the AI models. It picks models that suit your computer:

| Memory (Mac) or NVIDIA graphics memory (Windows) | Models | Download |
|---|---|---|
| Mac 48 GB, Windows 24 GB | `gemma3:27b`, `qwen2.5vl:32b` | about 38 GB |
| Mac 24 GB, Windows 12 GB | `gemma3:12b`, `qwen2.5vl:7b` | about 15 GB |
| Anything less | `gemma3:4b` | about 4 GB |

If a download stops, run the installer again and it carries on from there.

**The first time, your computer will warn you**, because the installers aren't signed. On a Mac, open System Settings > Privacy & Security and click **Open Anyway**. On Windows, click **More info**, then **Run anyway**.

After installing, the `finder` command also works in any new terminal window. If you move the folder later, run the installer again.


**To remove it**, delete the folder. The AI models are kept by Ollama: `ollama list` shows them and `ollama rm <name>` deletes one.

## Run from source

You need:

- **[Ollama](https://ollama.com)** installed. finder starts it when needed.
- Models pulled once (needs internet only for the pull):
  ```bash
  ollama pull gemma3:27b          # router — natural-language intent parsing
  ollama pull qwen2.5vl:32b       # vision — image captioning / recognition
  ollama pull nomic-embed-text    # embeddings — semantic search
  ```
  `qwen2.5vl:32b` (~21 GB) is a strong recognizer that fits a 48 GB machine. On
  tighter hardware use `qwen2.5vl:7b` or reuse `gemma3:27b` for vision — set your
  choice in the config (see below). Any Ollama multimodal model works.

  > Recognition note: feeding the filename/handle as context lets the captioner
  > use the name a file already carries (e.g. an account `janedoe` → "Jane
  > Doe"). Fine-grained fictional/game-character ID is bounded by the model —
  > some renders aren't recognized by any offline model, and finder describes
  > them literally rather than guessing.
- **Python 3.10+**.

ffmpeg, used to index videos, comes with the libraries.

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
finder index          # build the index (first run captions every image/video — slow once)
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
| `finder index --kind video` | Index only one kind (`image`/`video`/`document`; repeatable) |
| `finder status` | Show config + how many items are indexed |
| `finder config` | Print the config file path |
| `finder --interactive` | Keep asking for requests until you type `quit` |
| `finder "<request>" --open` | Also reveal the top search result in the file manager |
| `finder "<request>" --top 10` | Return more search results |

## Configuration

Config lives at `~/.finder/config.json` (created on first run). Edit it to change
scan folders or models:

```json
{
  "ollama_host": "http://localhost:11434",
  "router_model": "gemma3:27b",
  "vision_model": "qwen2.5vl:32b",
  "embed_model": "nomic-embed-text",
  "scan_dirs": ["/Users/you/Pictures", "/Users/you/Documents", "/Users/you/Downloads"],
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

Working: semantic search over **images, videos, and documents** (with date
filters), multi-action requests, cross-platform app launching, VeraCrypt
container creation, and a general confirm-then-run `shell` action. See
[docs/DECISIONS.md](docs/DECISIONS.md) for the roadmap and known limitations.

## License

[MIT](LICENSE)
