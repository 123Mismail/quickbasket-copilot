# Tasks: Phase 2 Setup

## Task list

- [ ] **T1** — Install packages: `uv add langchain-qdrant langchain-text-splitters fastapi uvicorn httpx`; commit `pyproject.toml` + `uv.lock`
- [ ] **T2** — Append Phase 2 settings to `.env.example`; fill local `.env`; commit `.env.example`
- [ ] **T3** — Update `.gitignore` to ignore `db/` and `qdrant_data/`; commit
- [ ] **T4** — Add `get_embeddings()` and `get_vector_client()` to `copilot/config.py`; extend `__main__` for `rag` command; commit
- [ ] **T5** — Add `fake_embeddings()` and `memory_qdrant()` to `tests/fakes.py`; commit
- [ ] **T6** — Write 3 new offline tests in `tests/test_setup.py`; run `uv run pytest`; commit
- [ ] **T7** — Confirm all Phase 1 tests still pass; update this file; open PR
