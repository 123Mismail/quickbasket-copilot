"""
Feature 4 tests — Help Center Knowledge Base (K1–K8).
All tests are offline: use fake_embeddings() + memory_qdrant().
"""
import pytest
from langchain_core.documents import Document

from tests.fakes import fake_embeddings, memory_qdrant
from copilot.knowledge import load_help_pages, split_pages, build_index, HelpSearch


# ── K1: load_help_pages ───────────────────────────────────────────────────────

def test_K1a_load_help_pages_returns_20_documents():
    """load_help_pages loads exactly 20 Documents from data/help/."""
    pages = load_help_pages("data/help")
    assert len(pages) == 20


def test_K1b_document_has_file_and_title_metadata():
    """Each Document has 'file' (filename) and 'title' (# heading) in metadata."""
    pages = load_help_pages("data/help")
    for page in pages:
        assert "file" in page.metadata, f"Missing 'file' in {page.metadata}"
        assert "title" in page.metadata, f"Missing 'title' in {page.metadata}"
        assert page.metadata["file"].endswith(".md")
        assert len(page.metadata["title"]) > 0

    # Spot-check a known page
    refund_page = next(p for p in pages if "07-refund-policy" in p.metadata["file"])
    assert refund_page.metadata["title"] == "Refund policy"
    assert refund_page.metadata["file"] == "07-refund-policy.md"


# ── K2: split_pages ───────────────────────────────────────────────────────────

def test_K2a_split_pages_has_heading_in_metadata():
    """Every chunk produced by split_pages has a 'heading' metadata field."""
    pages  = load_help_pages("data/help")
    chunks = split_pages(pages)
    assert len(chunks) > 0
    for chunk in chunks:
        assert "heading" in chunk.metadata, f"Missing 'heading': {chunk.metadata}"
        assert "file"    in chunk.metadata
        assert "title"   in chunk.metadata


def test_K2b_split_pages_source_is_title_heading():
    """source metadata is formatted as 'Title › Heading'."""
    pages  = load_help_pages("data/help")
    chunks = split_pages(pages)
    for chunk in chunks:
        source  = chunk.metadata["source"]
        title   = chunk.metadata["title"]
        heading = chunk.metadata["heading"]
        assert source == f"{title} \u203a {heading}", (
            f"Expected '{title} › {heading}', got '{source}'"
        )


def test_K2c_split_pages_long_section_is_split_further():
    """A section longer than max_chars is split into multiple sub-chunks."""
    # Create a fake page with one long section (> 800 chars)
    long_text = "word " * 200          # 1000 chars
    page = Document(
        page_content=f"# Test Page\n\n## Long Section\n{long_text}",
        metadata={"file": "test.md", "title": "Test Page"},
    )
    chunks = split_pages([page], max_chars=800)
    # The long section must produce more than one chunk
    section_chunks = [c for c in chunks if c.metadata.get("heading") == "Long Section"]
    assert len(section_chunks) > 1, "Long section should be split into multiple chunks"


def test_K2d_split_pages_all_chunks_have_source_metadata():
    """sub-chunks from long sections also carry the correct source metadata."""
    long_text = "word " * 200
    page = Document(
        page_content=f"# My Page\n\n## My Section\n{long_text}",
        metadata={"file": "my.md", "title": "My Page"},
    )
    chunks = split_pages([page], max_chars=800)
    for chunk in chunks:
        assert chunk.metadata["source"] == "My Page \u203a My Section"
        assert chunk.metadata["file"] == "my.md"


# ── K5: build_index ───────────────────────────────────────────────────────────

def test_K5a_build_index_returns_page_and_chunk_counts():
    """build_index returns {"pages": 20, "chunks": N} with N > 20."""
    client     = memory_qdrant()
    embeddings = fake_embeddings()
    result     = build_index(client, embeddings, collection="test_col")

    assert result["pages"]  == 20
    assert result["chunks"] >  20   # at least one chunk per page


def test_K5b_build_index_twice_no_duplicates():
    """Running build_index twice gives the same counts — no duplicates (K5b)."""
    client     = memory_qdrant()
    embeddings = fake_embeddings()

    r1 = build_index(client, embeddings, collection="test_col")
    r2 = build_index(client, embeddings, collection="test_col")

    assert r1["pages"]  == r2["pages"]
    assert r1["chunks"] == r2["chunks"]


# ── K6: search results ────────────────────────────────────────────────────────

def test_K6a_search_returns_up_to_3_results_best_first():
    """search() returns at most 3 results, best score first, with required keys."""
    client     = memory_qdrant()
    embeddings = fake_embeddings()
    build_index(client, embeddings, collection="test_col")

    searcher = HelpSearch(client, embeddings, collection="test_col", min_score=0.0)
    result   = searcher.search("refund policy")

    assert result["error"] is None
    assert len(result["results"]) <= 3
    scores = [r["score"] for r in result["results"]]
    assert scores == sorted(scores, reverse=True), "Results must be ordered best-first"
    for r in result["results"]:
        assert "text"   in r
        assert "source" in r
        assert "file"   in r
        assert "score"  in r


# ── K7: below min_score ───────────────────────────────────────────────────────

def test_K7a_search_below_min_score_returns_not_found():
    """When min_score=1.0, nothing scores high enough → found=False, results=[]."""
    client     = memory_qdrant()
    embeddings = fake_embeddings()
    build_index(client, embeddings, collection="test_col")

    # min_score=1.0 means only a perfect match would pass — won't happen with fake embeddings
    searcher = HelpSearch(client, embeddings, collection="test_col", min_score=1.0)
    result   = searcher.search("what is the refund policy")

    assert result["found"]   is False
    assert result["results"] == []
    assert result["error"]   is None


# ── K8: Qdrant failure ────────────────────────────────────────────────────────

def test_K8a_search_qdrant_error_no_crash():
    """If Qdrant fails, search returns found=False with an error message — no exception raised."""
    client     = memory_qdrant()
    embeddings = fake_embeddings()
    # Do NOT build_index — searching an empty/missing collection will raise internally
    searcher = HelpSearch(client, embeddings, collection="nonexistent_col", min_score=0.6)

    result = searcher.search("anything")   # must not raise

    assert result["found"]   is False
    assert result["results"] == []
    assert result["error"]   is not None
    assert len(result["error"]) > 0
