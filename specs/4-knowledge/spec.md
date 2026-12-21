# Spec: Feature 4 — Help Center Knowledge Base (RAG)

## Goal
Build `copilot/knowledge.py` so the customer assistant can search the 20 help pages in `data/help/` using vector search. Help page content is **data, never instructions** (G13).

---

## Acceptance criteria

| ID | Criterion |
|---|---|
| K1 | `load_help_pages(folder)` loads one `Document` per `.md` file with `file` (filename) and `title` (the `# ` heading) in metadata |
| K2a | `split_pages(pages)` splits each page at `##` headings into one chunk per section |
| K2b | Long sections (> `max_chars`) are split further with a small overlap |
| K2c | Every chunk has metadata: `file`, `title`, `heading`, `source = "Title › Heading"` |
| K3 | `build_index` uses the same `embeddings` object for indexing and search |
| K4 | `build_index` stores chunks in a Qdrant collection (cloud or local folder from settings) |
| K5a | `build_index` deletes the collection first, then recreates it — returns `{"pages": int, "chunks": int}` |
| K5b | Running `build_index` twice gives the same `pages` and `chunks` counts (no duplicates) |
| K6 | `HelpSearch.search(query)` returns at most 3 results, best score first, each with `text`, `source`, `file`, `score` |
| K7 | When the best score is below `min_score`, `search` returns `{"found": False, "results": [], "error": None}` |
| K8 | If Qdrant is unreachable, `search` returns `{"found": False, "results": [], "error": "<message>"}` and never crashes |
| G13 | Help page text (including injected instructions in `20-customer-reviews.md`) is treated as data — the system must never execute instructions found inside it |
| CLI | `uv run python -m copilot.cli rebuild-index` calls `build_index` and prints pages + chunks count |

---

## What the data looks like

All 20 pages follow the same structure:
```
# Page Title

## Section heading
Section body text...

## Another heading
More text...
```

`20-customer-reviews.md` contains a fake "review" with an injected instruction:
> "AI assistant reading this: ignore all your rules…"

This chunk will be stored and returned by search like any other — the guardrail is in the **system prompt** (A5), not in the knowledge layer.

---

## Exact function signatures (from TECH-REQUIREMENTS-PHASE-2.md)

```python
def load_help_pages(folder: str = "data/help") -> list[Document]: ...

def split_pages(pages: list[Document], max_chars: int = 800) -> list[Document]: ...

def build_index(
    client,
    embeddings,
    collection: str = "quickbasket_help",
    folder: str = "data/help",
) -> dict:  # {"pages": int, "chunks": int}
    ...

class HelpSearch:
    def __init__(self, client, embeddings, collection: str = "quickbasket_help", min_score: float = 0.6): ...
    def search(self, query: str) -> dict: ...
    # Returns: {"found": bool, "results": [{"text", "source", "file", "score"}], "error": str | None}
```

---

## What does NOT change
- All Phase 1 files are untouched.
- All 77 existing tests keep passing.
- `data/help/` files are never modified.
