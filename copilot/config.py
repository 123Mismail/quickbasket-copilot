import os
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


if __name__ == "__main__":
    # S5: smoke-test — makes one real call and prints the reply
    model = get_model()
    reply = model.invoke("Reply in one sentence: what is 2 + 2?")
    print(reply.content)
