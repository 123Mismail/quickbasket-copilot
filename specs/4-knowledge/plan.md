# Plan: Feature 4 — Help Center Knowledge Base

## Architecture overview

```
data/help/*.md
      │
      ▼  load_help_pages()
 [Document]  metadata: file, title
      │
      ▼  split_pages()
 [Document]  metadata: file, title, heading, source="Title › Heading"
      │
      ▼  build_index(client, embeddings, collection)
  Qdrant collection
      │
      ▼  HelpSearch.search(query)
 {"found": bool, "results": [...], "error": ...}
```

---

## Step 1 — `load_help_pages(folder)`

**What it does:** Reads every `.md` file in the folder (sorted), returns one `Document` per file.

**Implementation:**
```python
from pathlib import Path
from langchain_core.documents import Document

def load_help_pages(folder: str = "data/help") -> list[Document]:
    docs = []
    for path in sorted(Path(folder).glob("*.md")):
        text = path.read_text(encoding="utf-8")
        title = ""
        for line in text.splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
                break
        docs.append(Document(
            page_content=text,
            metadata={"file": path.name, "title": title},
        ))
    return docs
```

**Key points:**
- `sorted()` ensures deterministic order across OS.
- Title extracted from the `# ` line (first occurrence).
- `file` = filename only (e.g. `07-refund-policy.md`), not full path.

---

## Step 2 — `split_pages(pages, max_chars=800)`

**What it does:** Splits each page at `##` headings, then recursively splits sections that exceed `max_chars`.

**Implementation:**
```python
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

def split_pages(pages: list[Document], max_chars: int = 800) -> list[Document]:
    header_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[("##", "heading")],
        strip_headers=False,
    )
    char_splitter = RecursiveCharacterTextSplitter(
        chunk_size=max_chars,
        chunk_overlap=80,
    )
    chunks = []
    for page in pages:
        file  = page.metadata["file"]
        title = page.metadata["title"]
        for chunk in header_splitter.split_text(page.page_content):
            heading = chunk.metadata.get("heading", "")
            chunk.metadata.update({
                "file":    file,
                "title":   title,
                "heading": heading,
                "source":  f"{title} › {heading}",
            })
            # Further split if over the size limit
            if len(chunk.page_content) > max_chars:
                for sub in char_splitter.split_documents([chunk]):
                    sub.metadata.update(chunk.metadata)   # preserve all metadata
                    chunks.append(sub)
            else:
                chunks.append(chunk)
    return chunks
```

**Key points:**
- `strip_headers=False` keeps the `##` heading text in `page_content` so it stays in the vector.
- After recursive splitting, metadata is copied onto every sub-chunk so `source` is never lost.
- `source` format is exactly `"Title › Heading"` with the `›` character (U+203A).

---

## Step 3 — `build_index(client, embeddings, collection, folder)`

**What it does:** Rebuilds the Qdrant collection from scratch, returns counts.

**Implementation:**
```python
from langchain_qdrant import QdrantVectorStore

def build_index(
    client,
    embeddings,
    collection: str = "quickbasket_help",
    folder: str = "data/help",
) -> dict:
    pages  = load_help_pages(folder)
    chunks = split_pages(pages)

    # Delete collection if it exists (K5: no duplicates on second run)
    existing = {c.name for c in client.get_collections().collections}
    if collection in existing:
        client.delete_collection(collection)

    # Create collection and store all chunks
    QdrantVectorStore.from_documents(
        documents=chunks,
        embedding=embeddings,
        client=client,
        collection_name=collection,
    )
    return {"pages": len(pages), "chunks": len(chunks)}
```

**Key points:**
- Delete-then-create guarantees K5b (no duplicates on second run).
- `QdrantVectorStore.from_documents` creates the collection and infers vector size from the first embedding.
- Returns `{"pages": int, "chunks": int}` — the CLI prints these.

---

## Step 4 — `HelpSearch`

**What it does:** Wraps a Qdrant collection with a `search(query)` method.

**Implementation:**
```python
class HelpSearch:
    def __init__(
        self,
        client,
        embeddings,
        collection: str = "quickbasket_help",
        min_score: float = 0.6,
    ) -> None:
        self._store     = QdrantVectorStore(
            client=client,
            collection_name=collection,
            embedding=embeddings,
        )
        self._min_score = min_score

    def search(self, query: str) -> dict:
        try:
            hits = self._store.similarity_search_with_relevance_scores(query, k=3)
        except Exception as exc:
            return {"found": False, "results": [], "error": str(exc)}

        # K7: best score below cutoff → not found
        if not hits or hits[0][1] < self._min_score:
            return {"found": False, "results": [], "error": None}

        results = [
            {
                "text":   doc.page_content,
                "source": doc.metadata.get("source", ""),
                "file":   doc.metadata.get("file", ""),
                "score":  float(score),
            }
            for doc, score in hits
            if score >= self._min_score
        ]
        return {"found": bool(results), "results": results, "error": None}
```

**Key points:**
- `similarity_search_with_relevance_scores` returns scores in [0, 1] (higher = more similar).
- Results are already sorted best-first by LangChain.
- Double filter: outer `hits[0][1] < min_score` for early K7 exit; inner `if score >= min_score` to drop borderline results after top-1 passes.
- `try/except Exception` handles all Qdrant failures (network, missing collection, etc.) — K8.

---

## Step 5 — CLI `rebuild-index` command

Add to the existing `copilot/cli.py` (using `typer` or `argparse`, matching existing style):

```python
# inside cli.py
elif command == "rebuild-index":
    import os
    from copilot.config import get_embeddings, get_vector_client
    from copilot.knowledge import build_index
    client     = get_vector_client()
    embeddings = get_embeddings()
    collection = os.getenv("QDRANT_COLLECTION", "quickbasket_help")
    result     = build_index(client, embeddings, collection)
    print(f"Indexed {result['pages']} pages, {result['chunks']} chunks.")
```

---

## Step 6 — Tests (`tests/test_knowledge.py`)

Minimum 8 tests; targeting 10. All use `fake_embeddings()` + `memory_qdrant()` — offline, no `.env` needed.

| Test name | Rule | What it checks |
|---|---|---|
| `test_K1a_load_help_pages_returns_20_documents` | K1 | exactly 20 Documents |
| `test_K1b_document_has_file_and_title_metadata` | K1 | `file` = filename, `title` = page `# ` heading |
| `test_K2a_split_pages_has_heading_in_metadata` | K2a/K2c | each chunk has `heading` metadata |
| `test_K2b_split_pages_source_is_title_heading` | K2c | `source` == `"Title › Heading"` |
| `test_K2c_split_pages_long_section_is_split_further` | K2b | section > 800 chars produces > 1 chunk |
| `test_K5a_build_index_returns_page_and_chunk_counts` | K5a | returns `{"pages": 20, "chunks": N}` |
| `test_K5b_build_index_twice_no_duplicates` | K5b | second `build_index` same counts |
| `test_K6a_search_returns_up_to_3_results` | K6 | `len(results) <= 3`, sorted by score desc |
| `test_K7a_search_below_min_score_returns_not_found` | K7 | `found=False`, `results=[]` |
| `test_K8a_search_qdrant_error_no_crash` | K8 | returns error dict, never raises |

---

## File change summary

| File | Change |
|---|---|
| `copilot/knowledge.py` | New file — `load_help_pages`, `split_pages`, `build_index`, `HelpSearch` |
| `copilot/cli.py` | Add `rebuild-index` command |
| `tests/test_knowledge.py` | New file — 10 tests |

Phase 1 files (`store.py`, `agent.py`, `safety.py`, `logs.py`) are **not touched**.

---

## Commit order

1. `knowledge.py` — `load_help_pages` + `split_pages` → run pytest
2. `knowledge.py` — `build_index` + `HelpSearch` → run pytest
3. `cli.py` — `rebuild-index` command → run pytest
4. `tests/test_knowledge.py` — all 10 tests → run pytest → commit all green
