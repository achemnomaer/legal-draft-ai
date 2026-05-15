# LegalDraft AI

LegalDraft AI is a full-stack legal document copilot with a deliberately small
LLM provider surface (`groq` and `gemini`). It
ingests messy legal documents (clean PDFs, scanned PDFs, photos of notices),
extracts structured fields, runs a RAG pipeline over the content, generates
**grounded** drafts with inline `[SOURCE N]` citations, and learns from
operator edits so that future drafts automatically incorporate the
practitioner's preferred tone, structure, and content rules.

## Architecture

```
┌────────────────────────────────────────────────────────────────────────────┐
│                              Next.js Frontend                              │
│  Upload page · Document view · Citation highlight · Diff editor · Prefs UI │
└──────────────────────────────────┬─────────────────────────────────────────┘
                                   │ HTTP (typed lib/api.ts)
                                   ▼
┌────────────────────────────────────────────────────────────────────────────┐
│                            FastAPI Backend                                 │
│                                                                            │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────────────┐  │
│  │ 1. INGESTION     │  │ 2. RAG           │  │ 3. GENERATION            │  │
│  │ PyMuPDF + OCR    │─▶│ Chunker          │─▶│ Prompt builder           │  │
│  │ structured.py    │  │ Embedder         │  │ Drafter (grounded,       │  │
│  │ (LLM->JSON)      │  │ ChromaDB store   │  │ [SOURCE N] citations)    │  │
│  └──────────────────┘  └──────────────────┘  └─────────────┬────────────┘  │
│                                                            │               │
│  ┌────────────────────────────────────────────────────────▼────────────┐   │
│  │ 4. EDIT LEARNING LOOP                                                │   │
│  │ capture.py → pattern_extractor.py (LLM diff analysis) →              │   │
│  │ preference_store (SQLite) ───────────────────────┐                   │   │
│  │                          injected back into ─────┘                   │   │
│  │                          generation prompts                          │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
│                                                                            │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │ LLM ABSTRACTION  (backend/llm/)                                       │  │
│  │ BaseLLM ← GroqLLM | GeminiLLM                                         │  │
│  │ factory.get_llm() ← reads LLM_PROVIDER env var                        │  │
│  │ Embeddings = LocalEmbedder (sentence-transformers, all-MiniLM-L6-v2)  │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────────────┘
```

## Setup (fresh machine)

### Prerequisites
- Python 3.10+
- Node 18+ / npm
- Tesseract OCR binary
  - Linux: `sudo apt install tesseract-ocr`
  - macOS: `brew install tesseract`

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env               # then fill in GROQ_API_KEY or GEMINI_API_KEY
uvicorn backend.main:app --reload --port 8000 --app-dir ..
```

The first request will download the `all-MiniLM-L6-v2` sentence-transformers
model (~90 MB) and create `.data/` for ChromaDB and SQLite.

> Run uvicorn from the **project root** (`ai-engineer-1/`) so that the
> `backend` package import path works. Example from project root:
> `uvicorn backend.main:app --reload --port 8000`.

### Frontend

```bash
cd frontend
npm install
cp .env.local.example .env.local   # NEXT_PUBLIC_API_BASE=http://localhost:8000
npm run dev
```

Open <http://localhost:3000>.

### Docker

Docker is optional, but included for reviewer convenience. Create
`backend/.env` first so the backend has an LLM provider configured, then run:

```bash
cp backend/.env.example backend/.env   # fill in GROQ_API_KEY or GEMINI_API_KEY
docker compose up --build
```

The backend will be available at <http://localhost:8000> and the frontend at
<http://localhost:3000>. Runtime state is stored in the `legaldata` Docker
volume so uploads, Chroma, and SQLite survive container restarts.

### Sample documents

```bash
python samples/generate_samples.py   # produces nda.pdf, lease.pdf, eviction_notice.png
```

### Seeding the edit-learning loop

A fresh install has no learned preferences, so the improvement loop looks empty on first
run. `samples/seed_edits.py` primes the preference store with realistic operator-edit
patterns for all five draft types so the loop is immediately visible to reviewers.

**HTTP mode** (recommended — exercises the real LLM diff-analysis pipeline):
```bash
# 1. Start the backend and upload at least one document via the UI or:
#    curl -F "file=@samples/nda.pdf" http://localhost:8000/ingest
# 2. Then seed:
python samples/seed_edits.py
# or against a custom host:
python samples/seed_edits.py --base http://localhost:8000
```

**Direct mode** (offline / no LLM key required — writes preferences straight to SQLite):
```bash
python samples/seed_edits.py --direct
```

After seeding, `GET /preferences/{draft_type}` will return the injected preferences and
the next draft of any type will reflect them.

### Tests

The smoke tests avoid external LLM calls and exercise the core local pipeline:
PDF extraction, image OCR when Tesseract is installed, chunking, prompt
grounding scaffolding, and citation parsing.

```bash
# from the project root, after installing backend dependencies
python -m unittest discover -s tests

cd frontend
npm run test        # eslint + TypeScript check
npm run build       # production build
```

### Submission hygiene

The repository should be committed from the project root (`ai-engineer-1/`),
not from `frontend/`, so the backend, samples, Docker setup, and root README
are included together. Generated state is ignored by the root `.gitignore`:
`.data/`, `backend/.venv/`, `frontend/node_modules/`, `frontend/.next/`,
Python caches, and local environment files.

## Switching LLM providers

Set **one** environment variable in `backend/.env`. No code changes needed.

| Provider | `LLM_PROVIDER` | Required env vars |
| --- | --- | --- |
| Groq (default) | `groq` | `GROQ_API_KEY`, `GROQ_MODEL` |
| Google Gemini | `gemini` | `GEMINI_API_KEY`, `GEMINI_MODEL` |

`backend/llm/factory.py:get_llm()` reads `LLM_PROVIDER` once per process and
returns the matching `BaseLLM` subclass. Embeddings always use the local
`sentence-transformers` model so retrieval quality is identical and
provider-independent.

Example Gemini setup:

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_google_ai_studio_key
GEMINI_MODEL=gemini-2.5-flash
```

The Gemini provider uses Google's REST `generateContent` API through `httpx`,
so there is no separate Google SDK dependency to install.

## End-to-end sample

**Input:** `samples/nda.pdf` (mutual NDA between Aurora Robotics & Helios
Capital).

**Ingestion output** (`POST /ingest` → `structured`):

```json
{
  "doc_type": "Mutual Non-Disclosure Agreement",
  "parties": ["Aurora Robotics, Inc.", "Helios Capital Partners LLC"],
  "dates": ["March 12, 2024 (Effective Date)"],
  "key_clauses": [
    "Purpose: evaluating autonomous warehouse navigation technology",
    "Recipient obligations: use, care, no third-party disclosure",
    "Term: 2 years; confidentiality survives 3 years",
    "Governing law: Delaware"
  ],
  "summary": "Mutual NDA dated March 12, 2024 between Aurora Robotics and Helios Capital..."
}
```

**Drafting output** (`POST /draft` with `draft_type=case_summary`) — excerpt:

> **Parties.** Aurora Robotics, Inc. (a Delaware corporation) and Helios
> Capital Partners LLC (a California limited liability company) [SOURCE 1].
> **Effective Date.** March 12, 2024 [SOURCE 1]. **Term.** Two (2) years from
> the Effective Date; confidentiality obligations survive for three (3) years
> following termination [SOURCE 3]. **Governing law.** Delaware [SOURCE 3].
> **Open questions.** Return / destruction obligations on termination are not
> addressed in the retrieved sources. Not stated in the sources.

Full pre-baked sample at `samples/sample_outputs/nda_case_summary_draft.md`.

## API reference

| Method & path | Description |
| --- | --- |
| `POST /ingest` | Multipart upload; returns `doc_id` + structured fields |
| `POST /query` | Internal-style endpoint; embed + retrieve top-k chunks |
| `POST /draft` | Generate a grounded draft with `[SOURCE N]` citations |
| `POST /edits` | Submit operator edits → extracts & stores preferences |
| `GET /documents` | List ingested documents |
| `GET /documents/{doc_id}` | Document detail (raw text + structured) |
| `GET /preferences/{draft_type}` | Learned preferences for a draft type |
| `GET /health` | Liveness probe; reports active provider |

All requests/responses are validated by Pydantic models (`backend/models/`).
All errors return JSON `{ "error": "..." }` or FastAPI's `{ "detail": "..." }`
with appropriate HTTP status codes.

## Evaluation approach

### Grounding enforcement
- System prompt explicitly forbids unsupported claims and requires inline
  `[SOURCE N]` citations after every factual statement.
- Sources are pre-numbered server-side and rendered to the model as
  `[SOURCE 1] ... [SOURCE 2] ...` blocks; the same numbering is returned to
  the client, which renders them as clickable highlights linked to the
  retrieved chunk.
- The model is instructed to say *"Not stated in the sources."* rather than
  speculate when a section cannot be supported.

### Edit-learning loop
- Every operator edit is stored as `(original, edited)` in SQLite.
- A second LLM call analyses the unified diff and emits a JSON array of
  short, reusable **preference rules** (tone, structure, terminology,
  inclusion/exclusion patterns) — not literal text patches.
- Preferences are keyed by `draft_type` and injected into the system prompt
  on every subsequent draft of the same type. Each preference tracks a
  `times_applied` counter so usefulness can be measured.

### How I would measure improvement
1. **Grounding rate:** for each draft, regex `[SOURCE N]` densities and run
   a separate "claim verification" pass that asks the LLM to validate each
   sentence against the labelled sources; report % of sentences passing.
2. **Edit-distance trend:** measure the average Levenshtein / token edit
   distance between AI drafts and operator-finalised drafts over time for
   the same `draft_type`. A working learning loop should drive this down.
3. **Preference adoption:** % of stored preferences that show up
   (textually or structurally) in subsequent drafts.

## Assumptions and tradeoffs

- **Char-window chunking** instead of token-aware chunking; good enough at
  the document sizes we expect and avoids a tokenizer dependency.
- **Local embeddings everywhere** (sentence-transformers) — keeps retrieval
  quality constant across LLM providers and avoids surprise API costs. Trade
  off: not as strong as Voyage or OpenAI embeddings.
- **Preference store is flat** — no clustering or deduplication beyond
  per-edit. With many edits, semantic dedup would prevent prompt bloat.
- **No authentication** — single-user demo. Add per-user namespacing of
  Chroma collections and SQLite tables for multi-tenant use.
- **OCR via tesseract** is good for clean scans but struggles with true
  handwriting; cloud OCR (e.g. Textract, Google DocAI) would be a drop-in
  upgrade behind the same `extractor.extract_any()` interface.
- **Pattern extractor uses the same LLM** as drafting. Keeping only Groq and
  Gemini makes the assessment easier to run and test; a production system could
  route extraction to a stronger model separately.

## What I'd do with more time

- **Retrieval reranking:** add a cross-encoder reranker after the current
  dense + BM25 hybrid retrieval stage.
- **Hard grounding gate:** the verifier currently reports sentence-level
  support in the UI; a production version would refuse to return drafts whose
  grounding score falls below a configured threshold.
- **Preference semantic dedup & decay:** cluster similar preferences,
  decay rarely-applied ones, surface conflicts to the operator.
- **Per-clause provenance UI:** hover any draft sentence to see exactly
  which chunk(s) supported it (we already track the data, just not exposed).
- **Async ingestion + progress streaming** for large PDFs.
- **Eval harness:** small golden set of (document → ideal draft) pairs,
  automatic grounding & faithfulness scoring on every commit.
- **Per-user namespacing** in Chroma and SQLite for real multi-tenant use.

## Project layout

```
ai-engineer-1/
├── backend/
│   ├── Dockerfile
│   ├── main.py
│   ├── db.py                   # SQLModel tables + engine
│   ├── llm/                    # provider abstraction (groq | gemini)
│   ├── ingestion/              # Layer 1: extraction + structured fields
│   ├── rag/                    # Layer 2: chunker + embedder + Chroma store
│   ├── generation/             # Layer 3: prompt builder + drafter
│   ├── learning/               # Layer 4: capture + pattern extractor + preferences
│   ├── models/                 # Pydantic request/response models
│   └── requirements.txt
├── frontend/
│   ├── Dockerfile
│   ├── app/                    # Next.js App Router pages
│   ├── components/             # UploadZone, DraftPanel, DiffEditor, ...
│   └── lib/api.ts              # typed fetch wrappers
├── samples/
│   ├── generate_samples.py
│   ├── seed_edits.py           # primes the preference store for reviewer demos
│   └── sample_outputs/
├── tests/
│   └── test_core_pipeline.py
├── docker-compose.yml
└── README.md
```
