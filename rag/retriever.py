"""Zero-dependency local lexical retriever with Qdrant-ready interface."""

import math
import re
from collections import Counter
from pathlib import Path
from typing import Any

from rag.chunker import DocumentChunk, load_corpus_chunks

DEFAULT_CORPUS_DIR = Path(__file__).resolve().parent / "corpus"
DEFAULT_MIN_SCORE = 0.33
_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> list[str]:
    return [tok for tok in _TOKEN_RE.findall(text.lower()) if len(tok) > 1]


class LocalGuidanceRetriever:
    """Lightweight TF-IDF cosine retriever running offline with zero extra servers."""

    def __init__(self, chunks: list[DocumentChunk]) -> None:
        self.chunks = chunks
        self._doc_tokens = [_tokenize(f"{c.source_title} {c.section} {c.text}") for c in chunks]
        self._doc_freqs: Counter[str] = Counter()
        for tokens in self._doc_tokens:
            for tok in set(tokens):
                self._doc_freqs[tok] += 1

    @classmethod
    def from_directory(cls, corpus_dir: Path = DEFAULT_CORPUS_DIR) -> "LocalGuidanceRetriever":
        return cls(load_corpus_chunks(corpus_dir))

    def search(
        self,
        query: str,
        *,
        product: str | None = None,
        top_k: int = 3,
        min_score: float = DEFAULT_MIN_SCORE,
    ) -> list[dict[str, Any]]:
        """Keep positive matches at or above the cutoff, before rounding scores."""
        if not math.isfinite(min_score) or min_score < 0:
            raise ValueError("min_score must be finite and non-negative")
        q_tokens = _tokenize(query)
        if not q_tokens or not self.chunks:
            return []

        n_docs = len(self.chunks)
        q_counts = Counter(q_tokens)
        # Normalize for query length so incidental matches in longer queries
        # need more evidence than a single product name.
        query_norm = math.sqrt(sum(count**2 for count in q_counts.values()))
        product_norm = product.strip().lower() if product else None

        scored: list[tuple[float, DocumentChunk]] = []
        for chunk, tokens in zip(self.chunks, self._doc_tokens, strict=True):
            if (
                product_norm
                and chunk.product_hint != "general"
                and product_norm not in chunk.product_hint
            ):
                continue
            if not tokens:
                continue
            d_counts = Counter(tokens)
            score = 0.0
            for tok, qf in q_counts.items():
                if tok in d_counts:
                    idf = math.log((1 + n_docs) / (1 + self._doc_freqs[tok])) + 1.0
                    score += (qf * idf) * (1.0 + math.log(d_counts[tok]))
            score /= math.sqrt(len(tokens)) * query_norm
            if score > 0.0 and score >= min_score:
                scored.append((score, chunk))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [
            {
                "chunk_id": chunk.chunk_id,
                "source_title": chunk.source_title,
                "section": chunk.section,
                "product_hint": chunk.product_hint,
                "score": round(score, 4),
                "excerpt": chunk.text,
            }
            for score, chunk in scored[: max(1, top_k)]
        ]
