# Architecture

finder is a small pipeline: **natural language → structured intent → handler**.
Every component is local.

## Module map

| Module | Responsibility |
|---|---|
| `finderapp/cli.py` | Argument parsing, command dispatch, entry point (`finder`). |
| `finderapp/config.py` | Load/save `~/.finder/config.json`; defaults for scan dirs, models. |
| `finderapp/llm.py` | Ollama client: `generate` (text + vision), `embed`, JSON parsing. |
| `finderapp/router.py` | Prompt → ordered list of validated step objects (the plan). |
| `finderapp/indexer.py` | Walk folders, caption images/video frames, extract doc text, embed, store. |
| `finderapp/extract.py` | Per-filetype text extraction (PDF/docx/xlsx/txt/…). |
| `finderapp/video.py` | Extract a representative video frame via ffmpeg for captioning. |
| `finderapp/store.py` | SQLite vector store + numpy cosine search. |
| `finderapp/platform.py` | Cross-platform app launch + "reveal in file manager". |
| `finderapp/handlers/` | One module per action (`search`, `apps`, `veracrypt`, `shell`). |

## The plan contract

The planner (`router.parse_plan`) returns an **ordered list of steps** so one
request can trigger several actions ("find my photoshoot *and* open paint"):

```json
{
  "steps": [
    { "action": "find_image", "query": "photoshoot",
      "after": "2026-01-01", "before": "2026-01-31" },
    { "action": "open_app", "app": "paint" }
  ]
}
```

Per-action fields:

| action | fields |
|---|---|
| `find_image` / `find_video` / `find_document` | `query`, optional `after`/`before` (YYYY-MM-DD) |
| `open_app` | `app` |
| `veracrypt_create` | `size_gb` (prompts for the password itself) |
| `shell` | `task` — a plain description of any other job |
| `unknown` | — |

`cli._run_request` dispatches each step in order, printing a step header when
there is more than one, and continues even if an earlier step fails (so "open
paint" still runs when the search finds nothing).

**Why a `shell` action.** finder is not limited to a fixed menu. Anything the
specific handlers don't cover becomes a `shell` step: `handlers/shell.py` asks
the local LLM for a single OS-appropriate command, prints it with a risk flag and
one-line explanation, and executes it **only after an explicit confirmation**
(default no; destructive commands get a stronger prompt). Keeping the LLM's
output constrained to this contract means the rest of the system is ordinary,
testable code — the model proposes, a human approves, plain code executes.

## Indexing pipeline

```
for each file under scan_dirs:
    if mtime unchanged since last run: skip          # incremental
    if image:  caption = vision_model.describe(image)
    if video:  caption = vision_model.describe(extract_frame(file))
    else:      caption = extract_text(file)
    vector = embed_model(filename + "\n" + caption)
    store.upsert(path, kind, caption, mtime, size, vector)
prune rows whose file no longer exists
```

- **Images** rely on a multimodal model producing a literal caption; the caption
  (not the pixels) is what gets embedded and searched. The captioner is given the
  filename and a parsed **source handle** (`indexer.source_handle`) as context and
  is told not to invent celebrity names — this fixes identity hallucination for
  files whose names carry a subject (e.g. `palaktiwarii_…jpg`). Fine-grained
  character recognition remains bounded by the vision model's knowledge.
- **Videos** are indexed by captioning one representative frame (`video.py`
  seeks ~25% in via ffmpeg). Cheap and offline, but single-frame — a clip whose
  poster frame is unrepresentative can be mis-captioned; multi-frame sampling is
  a roadmap item.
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
