# Design decisions & log

Chronological record of the choices behind finder, why they were made, and what's
left. Newest notes at the bottom of each section.

## Core requirements (from the brief)

- Natural-language prompts in a Windows/Mac terminal.
- Four target flows: find image by content, find document by content, open an
  app, create a VeraCrypt container (prompting for the password).
- **Completely offline, local, iterative yet efficient.**

## Key decisions

### 1. Local LLM via Ollama for intent routing
The four flows are too varied for regex/keyword rules (e.g. "50gb", "expense
tracker of 2025", "kids playing in rain"). A local LLM extracts intent + params
robustly while staying offline. Ollama is the de-facto local runtime and was
already installed on the target machine.
- **Trade-off:** needs Ollama running and a model pulled once. Accepted — it's
  the only realistic path to robust offline NL understanding.

### 2. Image search via vision-captioning, not CLIP
CLIP would need `torch`/`open_clip` (heavy, and no Python 3.14 wheels yet). The
machine already had **gemma3**, a multimodal model that can *see* images. So at
index time we caption each image with gemma3 and embed the caption. Query-time is
a normal text-to-text embedding match.
- **Pro:** zero extra ML deps, fully offline, reuses installed models.
- **Con:** captioning is slow on a 27B model (one-time cost, incremental after).
  A smaller multimodal model can be set in config to speed this up.

### 3. Embeddings via `nomic-embed-text` (Ollama)
Avoids `sentence-transformers`/`torch`. One small model, same runtime as the
router. Filename is prepended to the text before embedding since names carry
strong intent signals.

### 4. SQLite + numpy cosine as the vector store
No extra services; a single file at `~/.finder/index.db`. Full-scan cosine is
sub-second for personal-scale libraries. Isolated behind `store.py` so it can be
swapped for an ANN index later without touching handlers.

### 5. Incremental indexing
Files are keyed by path; re-processed only when mtime changes. Missing files are
pruned. This makes repeat `finder index` runs cheap ("iterative yet efficient").

### 6. VeraCrypt password handling
On macOS/Linux we run VeraCrypt's text-mode CLI **without** `--password`, so
VeraCrypt prompts for it directly — the secret never enters finder's process,
shell history, or the process list. Windows' Format CLI can't prompt, so there
the password is read locally via `getpass` (documented caveat). Creation always
asks for an explicit confirmation first; nothing is created silently.

### 7. Plans, not single intents (multi-action requests)
A request often bundles actions ("find my photoshoot on jan 2026 **and** open
paint"). The router now returns an ordered list of steps and the CLI runs them in
sequence, continuing past a failed step so later actions still happen. Added
after the initial single-intent version proved too narrow.

### 8. A general `shell` action — "not just the four things"
finder must not be capped at a fixed menu. Anything the specialized handlers
don't cover becomes a `shell` step: the local LLM proposes one OS-appropriate
command, which is always shown (with a risk flag + explanation) and only run
after explicit confirmation (default no). This is arbitrary command execution by
design, but every side effect is gated behind a human approving the exact
command — consistent with "confirm before irreversible/system actions". VeraCrypt
keeps its own handler rather than folding into `shell`, purely for the safer
password UX (VeraCrypt prompts directly; the secret never enters finder).

### 9. Date-filtered search
Temporal phrases ("from jan 2026") are parsed by the planner into `after`/`before`
YYYY-MM-DD bounds and applied as an mtime range in `store.search`. Semantic text
and time constraint are handled separately so either can be used alone.
- **Limitation:** filtering is on file mtime, not photo EXIF capture date — good
  enough for "files from that month" but not authoritative for when a photo was
  *taken*. EXIF-based dating is on the roadmap.

### 10. Recognition: feed filename/handle context, forbid guessed names
The vision model, given only pixels, hallucinated identities — e.g. captioning a
photo from the `palaktiwarii` account as "Kiara Advani". The filename carries a
reliable signal we were already using for embeddings but not for captioning. So
the captioner now receives the filename and a parsed **source handle**
(`indexer.source_handle`), and the prompt: (a) may map a handle to a real person
for portraits, (b) may name a recognizable fictional/game/anime character +
franchise, (c) must NOT invent a celebrity name from looks alone — describe
generically when unsure. The old "Here is a description…" preamble is also
banned and stripped defensively.
- **Verified:** `palaktiwarii_…jpg` now captions as "Palak Tiwari" (was "Kiara
  Advani").
- **Limitation (model ceiling):** niche character recognition still fails —
  `maskedandrewgaming_…jpg` (a Resident Evil "Jill" render) is described as a
  generic gym scene. Empirically this is NOT fixed by a bigger model:
  `qwen2.5vl:32b` gives the same literal caption and, asked outright "is this a
  recognizable game character?", answers "Unsure". Since finder deliberately
  refuses to guess, such images are described literally rather than mislabeled.

### 10a. Default `vision_model` = `qwen2.5vl:32b`
Evaluated on an M5 Max / 48 GB. `qwen2.5vl:32b` (~21 GB) is the strongest VLM that
fits comfortably (the 72b would exceed usable memory alongside the router). It is
a better general recognizer/OCR than gemma3, so it is the default `vision_model`;
the router stays `gemma3:27b` (models load on demand, so both never need to be
resident at once). Smaller hardware should set `qwen2.5vl:7b` or reuse
`gemma3:27b`. Note: on the specific "Jill" image the upgrade matched — but did not
beat — gemma3+handle, confirming that case is a training-data ceiling, not a
model-size one.

### 11. Video search by single-frame captioning
Videos are made searchable by extracting one representative frame (ffmpeg, ~25%
into the clip) and captioning it with the vision model, exactly like an image
(handle context included). Stored as `kind='video'` and matched by the new
`find_video` action. `finder index --kind video` scopes a run to one media type.
- **Why one frame:** fully offline, fast (~10s/clip), and a good proxy for "what
  is this clip about". Trade-off: an unrepresentative poster frame can mislead
  (e.g. a meme title card). Multi-frame sampling is the obvious next step.
- **Dependency:** ffmpeg is required only for video; images/documents are
  unaffected if it's absent (`video.extract_frame` returns None → file skipped).

### 12. Python, cross-platform by `sys.platform`
Pure-Python + a few well-supported libs (numpy, requests, pymupdf, python-docx,
openpyxl). OS specifics funnel through `platform.py` and the veracrypt handler.

## Known limitations / roadmap

- [ ] Image captioning with a 27B model is slow on first index. Recommend/pull a
      smaller multimodal model (e.g. a `llava`/`gemma3` small variant) as default.
- [ ] Fine-grained recognition of fictional/game/anime characters is limited by
      the vision model. Evaluate `llama3.2-vision` / `qwen2.5vl` as the default
      `vision_model`; consider a two-pass "identify then describe" for portraits.
- [x] Videos are indexed via single-frame captioning (see decision 11).
- [ ] Multi-frame video sampling for better recall (currently one frame/clip).
- [ ] No OCR for scanned PDFs/screenshots yet (text extraction only).
- [ ] `open_app` fuzzy matching is name-based; no launching by category yet.
- [ ] More system actions (mount/unmount VeraCrypt, zip, screenshots) could reuse
      the same router + handler pattern.
- [ ] Optional ANN index (sqlite-vec/FAISS) once libraries exceed ~100k items.
- [ ] Unit tests for the router contract and store search.

## v0.1 validation (2026-09-19)

End-to-end tested on the target machine against a synthetic dataset (one
generated rainy-kids image + an expense-tracker doc + a decoy doc):

- **find_image** — "kids playing in rain" returned the correct image (top hit).
- **find_document** — "expense tracker of 2025" ranked the budget doc at 82% vs
  the decoy at 49%.
- **open_app** — launched Calculator for real; an absent app ("valorant") fails
  cleanly with no noisy guesses.
- **veracrypt_create** — detects VeraCrypt's absence and guides the user; the
  full create/confirm/password flow is implemented (untestable here without the
  binary installed).
- Router correctly parsed all four example prompts into the intent contract.
- Incremental reindex skips unchanged files (skipped=3 on second run).

## v0.2 validation (2026-09-19)

Added multi-action plans, the general `shell` action, and date-filtered search:

- **Compound prompt** — "find my photoshoot on jan 2026, and open the calculator"
  ran as two steps: the Jan-2026-filtered image search returned the photo, then
  Calculator launched.
- **Date filter** — the same query scoped to March 2026 correctly returned no
  matches; scoping to Jan 2026 matched.
- **`shell` action** — "create an empty file …" was proposed, confirmed, and
  executed (file created); "delete everything in …" was flagged RISKY and, when
  declined, skipped without running.
- Planner no longer emits a spurious extra step for the VeraCrypt password.

## Environment notes (target machine, 2026-09-19)

- macOS (Darwin 25.6), Python 3.14, Ollama 0.34.1.
- Models present: `gemma3:27b`, `gemma3:27b-fiction`, `qwen2.5-coder:32b`,
  `qwen3.8:27b`. `nomic-embed-text` pulled during setup.
- VeraCrypt not installed on this machine — the handler detects its absence and
  guides the user to install it.
