# Plan: Phase 2 Setup

## Overview

Install Phase 2 packages, extend `.env.example` and `config.py`, add fake helpers to `tests/fakes.py`, update `.gitignore`, and write 3 offline setup tests.

No feature code is written here. The goal is a green `uv run pytest` after every step.

---

## Step 1 — Install packages (P1)

Run these commands:

```bash
uv add langchain-qdrant langchain-text-splitters fastapi uvicorn httpx
```

This updates `pyproject.toml` and `uv.lock`. Both are committed together.

**Key notes:**
- Do NOT add `langchain-community` — it is being shut down.
- `httpx` is required by FastAPI's `TestClient`.
- `fastembed` is NOT added yet — only add it if the lead asks.

---

## Step 2 — Extend `.env.example` (P2)

Append Phase 2 settings block to `.env.example` (keep Phase 1 settings untouched above):

```
# ── Phase 2: Embeddings ─────────────────────────────────
EMBEDDING_MODEL=gemini-embedding-001
EMBEDDING_DIM=768

# ── Phase 2: Qdrant ─────────────────────────────────────
# Cloud: set QDRANT_URL + QDRANT_API_KEY; leave empty for local folder
QDRANT_URL=
QDRANT_API_KEY=
QDRANT_PATH=qdrant_data
QDRANT_COLLECTION=quickbasket_help
MIN_SCORE=0.6

# ── Phase 2: Persistence ────────────────────────────────
DB_PATH=db/quickbasket.db

# ── Phase 2: Backend ────────────────────────────────────
FRONTEND_ORIGIN=http://localhost:3000
MAX_MESSAGES_PER_10_MIN=20
```

Also update local `.env` with real values (QDRANT_URL + QDRANT_API_KEY from Qdrant Cloud free tier, or leave QDRANT_URL empty to use local folder).

---

## Step 3 — Update `copilot/config.py` (P3)

Add two new functions after the existing `store_today()`:

### `get_embeddings()`

```python
def get_embeddings():
    from langchain_google_genai import GoogleGenerativeAIEmbeddings
    model  = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")
    dim    = int(os.getenv("EMBEDDING_DIM", "768"))
    return GoogleGenerativeAIEmbeddings(
        model=model,
        output_dimensionality=dim,
        google_api_key=os.getenv("GOOGLE_API_KEY"),
    )
```

**Do NOT set `task_type`** — LangChain handles it internally for pages (RETRIEVAL_DOCUMENT) and queries (RETRIEVAL_QUERY).

### `get_vector_client()`

```python
def get_vector_client():
    from qdrant_client import QdrantClient
    url = os.getenv("QDRANT_URL", "").strip()
    if url:
        return QdrantClient(url=url, api_key=os.getenv("QDRANT_API_KEY"))
    return QdrantClient(path=os.getenv("QDRANT_PATH", "qdrant_data"))
```

### `__main__` block

Extend the existing `if __name__ == "__main__":` block to handle `python -m copilot.config rag`:

```python
if len(sys.argv) > 1 and sys.argv[1] == "rag":
    emb    = get_embeddings()
    vec    = get_vector_client()
    sample = emb.embed_query("test")
    print(f"Embedding length: {len(sample)}")
    vec.get_collections()          # raises if Qdrant unreachable
    print("Qdrant OK")
```

---

## Step 4 — Update `tests/fakes.py` (P4)

Add two helper functions at the bottom of the file:

```python
def fake_embeddings():
    """DeterministicFakeEmbedding — same vector for same text, offline."""
    from langchain_core.embeddings.fake import DeterministicFakeEmbedding
    return DeterministicFakeEmbedding(size=64)


def memory_qdrant():
    """In-memory QdrantClient — no disk, no network."""
    from qdrant_client import QdrantClient
    return QdrantClient(":memory:")
```

These are offline and need no `.env`.

---

## Step 5 — Update `.gitignore` (P5)

Add two lines:

```
db/
qdrant_data/
```

---

## Step 6 — Write setup tests (P6)

Add to `tests/test_setup.py` (3 new tests):

| Test name | What it checks | Why offline |
|---|---|---|
| `test_P4a_fake_embeddings_returns_same_vector_for_same_text` | Two calls with the same string return identical vectors | Uses `DeterministicFakeEmbedding` — no network |
| `test_P4b_memory_qdrant_is_accessible` | `memory_qdrant()` returns a client; `get_collections()` works | In-memory — no network |
| `test_P3_config_env_vars_are_read` | `EMBEDDING_MODEL`, `EMBEDDING_DIM`, `QDRANT_PATH`, `QDRANT_COLLECTION` are read from env via `os.getenv` without crashing | No real calls, just env reads |

All tests use `monkeypatch` for env vars; none call Gemini or Qdrant Cloud.

---

## Step 7 — Verify Phase 1 tests still pass (P7)

```bash
uv run pytest
```

All tests must be green before committing.

---

## File change summary

| File | Change |
|---|---|
| `pyproject.toml` | 5 new dependencies added by uv |
| `uv.lock` | Updated by uv (committed alongside pyproject.toml) |
| `.env.example` | Phase 2 settings block appended |
| `.env` | Phase 2 values filled locally (never committed) |
| `copilot/config.py` | `get_embeddings()` and `get_vector_client()` added; `__main__` extended |
| `tests/fakes.py` | `fake_embeddings()` and `memory_qdrant()` added |
| `.gitignore` | `db/` and `qdrant_data/` added |
| `tests/test_setup.py` | 3 new tests added |

---

## Commit order

1. `uv add` packages → commit `pyproject.toml` + `uv.lock`
2. `.env.example` + `.gitignore` → commit together
3. `config.py` changes → commit
4. `fakes.py` changes → commit
5. `test_setup.py` new tests → run pytest → commit

Each commit must leave all tests green.
