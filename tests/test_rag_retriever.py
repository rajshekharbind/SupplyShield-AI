"""Unit tests for Markdown chunker and local cited food-handling RAG retriever."""

import pytest

from rag.chunker import load_corpus_chunks
from rag.retriever import DEFAULT_CORPUS_DIR, LocalGuidanceRetriever
from rag.service import query_food_guidance


def test_corpus_chunks_preserve_sections_and_products() -> None:
    chunks = load_corpus_chunks(DEFAULT_CORPUS_DIR)
    assert len(chunks) >= 6
    products = {c.product_hint for c in chunks}
    assert {"tomato", "potato", "leafy greens"}.issubset(products)


def test_retriever_ranks_relevant_product_guidance() -> None:
    retriever = LocalGuidanceRetriever.from_directory()
    hits = retriever.search("tomato cooling fault optimal temperature", product="tomato", top_k=2)
    assert len(hits) >= 1
    assert hits[0]["product_hint"] == "tomato"
    assert "source_title" in hits[0] and "section" in hits[0]


def test_query_food_guidance_always_includes_disclaimer() -> None:
    out = query_food_guidance("quantum spacecraft propulsion", top_k=2)
    assert out["results"] == []
    assert "fssai" in out["disclaimer"].lower()


def test_weak_overlap_does_not_produce_citations() -> None:
    query = "how to play the guitar"
    assert query_food_guidance(query, min_score=0)["results"]
    out = query_food_guidance(query)
    assert out["results"] == []
    assert out["notice"] == "no_strong_match"
    assert "fssai" in out["disclaimer"].lower()


def test_min_score_filters_each_hit_before_returning_citations() -> None:
    query = "tomato cooling fault optimal temperature"
    out = query_food_guidance(query, product="tomato", min_score=0.5)
    assert len(out["results"]) == 1
    assert out["results"][0]["product_hint"] == "tomato"
    assert out["results"][0]["score"] >= 0.5
    assert "notice" not in out
    assert query_food_guidance("tomato")["results"]


@pytest.mark.parametrize("value", [-1.0, float("inf"), float("nan")])
def test_invalid_min_score_is_rejected(value: float) -> None:
    with pytest.raises(ValueError, match="min_score"):
        query_food_guidance("tomato", min_score=value)


def test_repetition_does_not_inflate_relevance() -> None:
    retriever = LocalGuidanceRetriever.from_directory()
    assert retriever.search("potato storage") == retriever.search("potato storage potato storage")
