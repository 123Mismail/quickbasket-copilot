import os
import sys
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.rate_limiters import InMemoryRateLimiter


def get_model():
    """Return the configured Gemini chat model with retries and rate limiting."""
    load_dotenv(override=True)
    api_key   = os.getenv("GOOGLE_API_KEY")
    model_str = os.getenv("MODEL")
    rpm       = int(os.getenv("REQUESTS_PER_MINUTE", "6"))

    if not api_key:
        raise SystemExit("ERROR: GOOGLE_API_KEY is not set in .env")
    if not model_str:
        raise SystemExit("ERROR: MODEL is not set in .env")

    bare_model = model_str.removeprefix("google_genai:")
    rate_limiter = InMemoryRateLimiter(requests_per_second=rpm / 60)

    return ChatGoogleGenerativeAI(
        model=bare_model,
        google_api_key=api_key,
        max_retries=3,
        rate_limiter=rate_limiter,
        # NO temperature — Gemini 3 models default to 1.0 (S4)
    )


def store_today() -> str:
    """Return the store's current date from STORE_TODAY env var."""
    load_dotenv()
    today = os.getenv("STORE_TODAY")
    if not today:
        raise SystemExit("ERROR: STORE_TODAY is not set in .env")
    return today


def get_embeddings():
    """Return the configured embedding model (P3).

    Uses GoogleGenerativeAIEmbeddings with EMBEDDING_MODEL and EMBEDDING_DIM.
    Do NOT set task_type — LangChain marks pages/queries correctly internally.
    Key is read from the environment after load_dotenv — not passed explicitly,
    because langchain-google-genai v4.x picks it up from GOOGLE_API_KEY directly.
    """
    load_dotenv(override=True)
    from langchain_google_genai import GoogleGenerativeAIEmbeddings
    model = os.getenv("EMBEDDING_MODEL", "models/gemini-embedding-001")
    dim   = int(os.getenv("EMBEDDING_DIM", "768"))
    return GoogleGenerativeAIEmbeddings(
        model=model,
        output_dimensionality=dim,
    )


def get_vector_client():
    """Return a QdrantClient — cloud when QDRANT_URL is set, local folder otherwise (P3)."""
    load_dotenv()
    from qdrant_client import QdrantClient
    url = os.getenv("QDRANT_URL", "").strip()
    if url:
        return QdrantClient(url=url, api_key=os.getenv("QDRANT_API_KEY"))
    return QdrantClient(path=os.getenv("QDRANT_PATH", "qdrant_data"))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "rag":
        # P3c: check embeddings + Qdrant
        emb    = get_embeddings()
        client = get_vector_client()
        sample = emb.embed_query("test")
        print(f"Embedding length: {len(sample)}")
        client.get_collections()   # raises if Qdrant is unreachable
        print("Qdrant OK")
    else:
        # S5: smoke-test — makes one real call and prints the reply
        model = get_model()
        reply = model.invoke("Reply in one sentence: what is 2 + 2?")
        print(reply.content)
