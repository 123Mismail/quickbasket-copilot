# Tasks: Phase 2 Setup

## Task list

- [x] **T1** — Install packages: `uv add langchain-qdrant langchain-text-splitters fastapi uvicorn httpx`; commit `pyproject.toml` + `uv.lock`
- [x] **T2** — Append Phase 2 settings to `.env.example`; fill local `.env`; commit `.env.example`
- [x] **T3** — Update `.gitignore` to ignore `db/` and `qdrant_data/`; commit
- [x] **T4** — Add `get_embeddings()` and `get_vector_client()` to `copilot/config.py`; extend `__main__` for `rag` command; commit
- [x] **T5** — Add `fake_embeddings()` and `memory_qdrant()` to `tests/fakes.py`; commit
- [x] **T6** — Write 3 new offline tests in `tests/test_setup.py`; run `uv run pytest`; commit
- [x] **T7** — All 77 tests pass (74 Phase 1 + 3 new Phase 2); PR open
