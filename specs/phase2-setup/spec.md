# Spec: Phase 2 Setup (P1–P7)

## Goal
Wire Phase 2 dependencies into the project so every downstream feature (4–8) can build on a working foundation. No feature code yet — only setup.

## Acceptance criteria

| ID | Criterion |
|---|---|
| P1 | Packages `langchain-qdrant`, `langchain-text-splitters`, `fastapi`, `uvicorn`, `httpx` are added with `uv add` and `uv.lock` is updated |
| P2 | `.env.example` lists all Phase 2 settings with blank values; `.env` has real values for local dev |
| P3a | `config.py` exports `get_embeddings()` returning a `GoogleGenerativeAIEmbeddings` (or FastEmbed) instance using `EMBEDDING_MODEL` and `EMBEDDING_DIM` |
| P3b | `config.py` exports `get_vector_client()` returning a `QdrantClient` — cloud when `QDRANT_URL` is set, local folder otherwise |
| P3c | `python -m copilot.config rag` prints embedding length and "Qdrant OK" (needs key + network) |
| P4a | `tests/fakes.py` exports `fake_embeddings()` → `DeterministicFakeEmbedding(size=64)` |
| P4b | `tests/fakes.py` exports `memory_qdrant()` → `QdrantClient(":memory:")` |
| P5 | `.gitignore` ignores `db/` and `qdrant_data/` |
| P6 | At least 3 new tests in `tests/test_setup.py` pass with Wi-Fi off |
| P7 | All Phase 1 tests still pass (`uv run pytest`) |

## New settings (Phase 2)

| Setting | Example | Purpose |
|---|---|---|
| `EMBEDDING_MODEL` | `gemini-embedding-001` | Embedding model name |
| `EMBEDDING_DIM` | `768` | Vector size (384 for FastEmbed backup) |
| `QDRANT_URL` | `https://xxxx.cloud.qdrant.io:6333` | Cloud URL; empty = use local folder |
| `QDRANT_API_KEY` | (secret) | Cloud key; never on GitHub |
| `QDRANT_PATH` | `qdrant_data` | Local folder when no cloud URL |
| `QDRANT_COLLECTION` | `quickbasket_help` | Collection name |
| `MIN_SCORE` | `0.6` | Search cutoff for K7 |
| `DB_PATH` | `db/quickbasket.db` | SQLite file path |
| `FRONTEND_ORIGIN` | `http://localhost:3000` | CORS origin for web chat |
| `MAX_MESSAGES_PER_10_MIN` | `20` | G15 rate-limit window |

## What does NOT change

- Phase 1 files (`store.py`, `agent.py`, `safety.py`, `logs.py`, `cli.py`) are untouched.
- Phase 1 test files are untouched and all must keep passing.
- `data/` files are never modified.
