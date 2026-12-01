from functools import lru_cache
from pathlib import Path

import jieba
from rank_bm25 import BM25Okapi

from app.rag import parser


def _tokenize(text: str) -> list[str]:
    tokens = jieba.lcut(text)
    cleaned_tokens = []
    for token in tokens:
        cleaned_token = token.strip()
        has_alnum = False
        for char in cleaned_token:
            if char.isalnum():
                has_alnum = True
                break
        if has_alnum:
            cleaned_tokens.append(cleaned_token.lower())

    return cleaned_tokens

@lru_cache(maxsize=1)
def _get_index(
    docs_dir: Path,
) -> tuple[BM25Okapi | None, list[dict[str, str | int]]]:
    """Keep the index and its source records together for reuse within the process."""
    records = parser.parse_documents(docs_dir)
    corpus = []
    indexed_records = []
    for record in records:
        record_tokens = _tokenize(record["text"])
        if not record_tokens:
            continue
        corpus.append(record_tokens)
        indexed_records.append(record)
    if not corpus:
        return None, []
    return BM25Okapi(corpus), indexed_records


def search_documents(query: str, top_k: int = 5) -> list[dict[str, str | int | float]]:
    query_tokens = _tokenize(query)
    if not query_tokens or top_k < 1:
        return []

    docs_dir = Path(__file__).resolve().parents[2] / "data" / "docs"
    bm25, indexed_records = _get_index(docs_dir)
    if bm25 is None:
        return []

    scores = bm25.get_scores(query_tokens)
    candidates = []
    for score, record in zip(scores, indexed_records):
        if score != 0:
            candidates.append((score, record))

    ranked_candidates = sorted(candidates, key=lambda candidate: candidate[0], reverse=True)
    results = []
    for score, record in ranked_candidates[:top_k]:
        snippet = record["text"][:150]
        results.append({
            "doc_name": record["doc_name"],
            "page": record["page"],
            "score": float(score),
            "snippet": snippet,
        })

    return results
