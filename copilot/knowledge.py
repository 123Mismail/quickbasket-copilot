"""
Feature 4: Help center knowledge base (RAG).

Provides:
  load_help_pages  — load .md files from data/help/ as LangChain Documents
  split_pages      — split pages at ## headings, then by size
  build_index      — rebuild the Qdrant collection from scratch
  HelpSearch       — search the collection; never crashes on Qdrant failure
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from langchain_core.documents import Document
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter


# ── Loading ───────────────────────────────────────────────────────────────────

def load_help_pages(folder: str = "data/help") -> list[Document]:
    """Load every .md file in folder as one Document (K1).

    Metadata per document:
      file  — filename only, e.g. "07-refund-policy.md"
      title — text of the first "# " heading in the file
    """
    docs: list[Document] = []
    for path in sorted(Path(folder).glob("*.md")):
        text  = path.read_text(encoding="utf-8")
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


# ── Splitting ─────────────────────────────────────────────────────────────────

def split_pages(
    pages: list[Document],
    max_chars: int = 800,
) -> list[Document]:
    """Split pages into chunks at ## headings, then by size (K2).

    Metadata per chunk:
      file    — from parent document
      title   — from parent document
      heading — the ## heading text for this section
      source  — "Title › Heading"
    """
    header_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[("##", "heading")],
        strip_headers=False,
    )
    char_splitter = RecursiveCharacterTextSplitter(
        chunk_size=max_chars,
        chunk_overlap=80,
    )

    chunks: list[Document] = []
    for page in pages:
        file  = page.metadata["file"]
        title = page.metadata["title"]

        for chunk in header_splitter.split_text(page.page_content):
            heading = chunk.metadata.get("heading", "")
            meta = {
                "file":    file,
                "title":   title,
                "heading": heading,
                "source":  f"{title} \u203a {heading}",   # Title › Heading
            }
            chunk.metadata.update(meta)

            # Further split if the section exceeds max_chars (K2b)
            if len(chunk.page_content) > max_chars:
                for sub in char_splitter.split_documents([chunk]):
                    sub.metadata.update(meta)   # preserve source/heading on sub-chunks
                    chunks.append(sub)
            else:
                chunks.append(chunk)

    return chunks


# ── Indexing ──────────────────────────────────────────────────────────────────

def build_index(
    client: Any,
    embeddings: Any,
    collection: str = "quickbasket_help",
    folder: str = "data/help",
) -> dict:
    """Delete and rebuild the Qdrant collection from scratch (K4, K5).

    Returns {"pages": int, "chunks": int}.
    Running twice gives the same counts — no duplicates (K5b).
    """
    from langchain_qdrant import QdrantVectorStore
    from qdrant_client.models import VectorParams, Distance

    pages  = load_help_pages(folder)
    chunks = split_pages(pages)

    # Delete existing collection to prevent duplicates on re-run (K5b)
    existing = {c.name for c in client.get_collections().collections}
    if collection in existing:
        client.delete_collection(collection)

    # Infer vector size from a sample embedding, then create collection
    vec_size = len(embeddings.embed_query("test"))
    client.create_collection(
        collection_name=collection,
        vectors_config=VectorParams(size=vec_size, distance=Distance.COSINE),
    )

    # Add all chunks via the vector store wrapper
    store = QdrantVectorStore(
        client=client,
        collection_name=collection,
        embedding=embeddings,
    )
    store.add_documents(chunks)

    return {"pages": len(pages), "chunks": len(chunks)}


# ── Searching ─────────────────────────────────────────────────────────────────

class HelpSearch:
    """Search the help center collection (K6, K7, K8).

    search(query) always returns a dict — never raises, even if Qdrant is down.
    The QdrantVectorStore is created lazily inside search() so that __init__
    never raises and all Qdrant errors surface as {"found": False, "error": "..."}.
    """

    def __init__(
        self,
        client: Any,
        embeddings: Any,
        collection: str = "quickbasket_help",
        min_score: float = 0.6,
    ) -> None:
        self._client     = client
        self._embeddings = embeddings
        self._collection = collection
        self._min_score  = min_score
        self._store: Any = None   # created on first search

    def _get_store(self) -> Any:
        """Return (or create) the QdrantVectorStore."""
        if self._store is None:
            from langchain_qdrant import QdrantVectorStore
            self._store = QdrantVectorStore(
                client=self._client,
                collection_name=self._collection,
                embedding=self._embeddings,
            )
        return self._store

    def search(self, query: str) -> dict:
        """Return up to 3 best chunks, best first (K6).

        Returns:
          {"found": True,  "results": [{"text", "source", "file", "score"}, ...], "error": None}
          {"found": False, "results": [], "error": None}   — below min_score (K7)
          {"found": False, "results": [], "error": "..."}  — Qdrant failure (K8)
        """
        try:
            store = self._get_store()
            hits  = store.similarity_search_with_relevance_scores(query, k=3)
        except Exception as exc:                                    # K8
            self._store = None   # reset so next call retries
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
