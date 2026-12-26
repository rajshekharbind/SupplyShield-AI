# `rag` — Food-Handling Knowledge Base (Local Cited RAG)

Implemented **Stage 11**:
- `corpus/` — Reference post-harvest guides (tomato, potato, leafy greens) clearly marked non-binding
- `chunker.py` — Heading-aware Markdown chunker preserving section citations
- `retriever.py` — Offline zero-dependency TF-IDF cosine retriever (Qdrant-ready interface)
- `service.py` — `query_food_guidance()` attaching FSSAI/FAO non-binding disclaimers

Exposed via `GET /api/v1/knowledge/search?q=<query>&product=<name>` and MCP tool `search_food_guidance`.

## Filtering weak matches

Both `query_food_guidance` and `LocalGuidanceRetriever.search` accept a non-negative
`min_score` keyword argument. The default is 0.33. The retriever divides the
document score by the length of the query term-frequency vector so that longer
queries do not get a higher score just for repeating words. Scores are lexical
weights, not probabilities. Set `min_score=0` to keep all positive matches up to
`top_k`. The cutoff applies before rounding.

With the demo corpus, "how to play the guitar" scores 0.2381 at most, while
"tomato" reaches 0.3696 and "potato storage" reaches 0.5498. Recheck the cutoff
when the corpus changes. If nothing qualifies, the service returns an empty
`results` list and `"notice": "no_strong_match"` alongside the usual disclaimer.
