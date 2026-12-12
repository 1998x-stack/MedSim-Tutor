"""Deterministic lexical baseline and reciprocal rank fusion."""

import math
import re
import unicodedata
from collections import Counter

from medsim.retrieval.models import Hit, Release, RetrievalError


def tokens(text: str) -> list[str]:
    """Normalize Latin tokens and use CJK characters/bigrams without external dictionaries."""
    normalized = unicodedata.normalize("NFKC", text).casefold()
    result = []
    for word in re.findall(r"[\u3400-\u9fff]+|[a-z0-9_]+", normalized):
        if "\u3400" <= word[0] <= "\u9fff":
            result.extend(word)
            result.extend(word[i:i + 2] for i in range(len(word) - 1))
        else:
            result.append(word)
    return result


def validate_query(query: str, limit: int) -> None:
    if not query.strip() or len(query) > 1000 or not 1 <= limit <= 50:
        raise RetrievalError("invalid query or result limit")


def keyword(release: Release, query: str, limit: int = 10) -> list[Hit]:
    """BM25 baseline; return only documents with positive lexical overlap."""
    validate_query(query, limit)
    corpus = [Counter(tokens(unit["content"])) for unit in release.units]
    terms = set(tokens(query))
    size = len(corpus)
    average = sum(sum(doc.values()) for doc in corpus) / size or 1.0
    idf = {
        term: math.log(1 + (size - df + 0.5) / (df + 0.5))
        for term in terms
        for df in [sum(term in doc for doc in corpus)]
    }
    hits = []
    for unit, doc in zip(release.units, corpus, strict=True):
        length = sum(doc.values())
        score = sum(
            idf[term] * count * 2.2 / (count + 1.2 * (0.25 + 0.75 * length / average))
            for term in terms if (count := doc[term])
        )
        if score > 0:
            hits.append(Hit(unit, score))
    return sorted(hits, key=lambda hit: (-hit.score, hit.unit["unit_id"]))[:limit]


def rrf(rankings: list[list[str]], limit: int, k: int = 60) -> list[tuple[str, float]]:
    """Fuse ranks, not incomparable raw scores; duplicates cannot increase a list's weight."""
    if not 1 <= limit <= 50 or k < 1:
        raise RetrievalError("invalid fusion parameters")
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, unit in enumerate(dict.fromkeys(ranking), 1):
            scores[unit] = scores.get(unit, 0.0) + 1 / (k + rank)
    return sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))[:limit]
