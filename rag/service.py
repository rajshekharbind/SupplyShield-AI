"""Public service API for cited food-handling knowledge retrieval."""

from functools import lru_cache
from typing import Any

from rag.retriever import DEFAULT_MIN_SCORE, LocalGuidanceRetriever

RAG_DISCLAIMER = (
    "Informational reference guidance only (local demo corpus). "
    "Verify operational decisions against official FSSAI/FAO standards and certified inspectors."
)


@lru_cache(maxsize=1)
def _get_default_retriever() -> LocalGuidanceRetriever:
    return LocalGuidanceRetriever.from_directory()


def query_food_guidance(
    query: str,
    *,
    product: str | None = None,
    top_k: int = 3,
    min_score: float = DEFAULT_MIN_SCORE,
) -> dict[str, Any]:
    """Retrieve cited food-handling guidance chunks with non-binding notice."""
    results = _get_default_retriever().search(
        query, product=product, top_k=top_k, min_score=min_score
    )
    return {
        "query": query,
        "product_filter": product,
        "backend": "local_lexical_tfidf",
        "results": results,
        **({} if results else {"notice": "no_strong_match"}),
        "disclaimer": RAG_DISCLAIMER,
    }
