"""Optional local cross-encoder; never replace failed inference with fake scores."""

import math
from pathlib import Path
from typing import Protocol

from medsim.retrieval.models import Hit, RetrievalError


class Reranker(Protocol):
    fingerprint: str

    def score(self, query: str, texts: list[str]) -> list[float]: ...


class BgeReranker:
    """Load a predownloaded BGE reranker directory via optional FlagEmbedding."""

    def __init__(self, path: Path, fingerprint: str, device: str = "cpu"):
        if not path.is_dir() or not fingerprint.strip():
            raise RetrievalError("local reranker path and fingerprint required")
        try:
            from FlagEmbedding import FlagReranker
        except ImportError as exc:
            raise RetrievalError("optional FlagEmbedding runtime required") from exc
        self.fingerprint = fingerprint
        self.model = FlagReranker(str(path.resolve()), use_fp16=False, devices=device)

    def score(self, query: str, texts: list[str]) -> list[float]:
        pairs = [[query, text] for text in texts]
        if any(len(self.model.tokenizer(pair[0], pair[1], truncation=False)["input_ids"]) > 512
               for pair in pairs):
            raise RetrievalError("reranker input exceeds configured context")
        scores = self.model.compute_score(pairs, batch_size=4, max_length=512, normalize=False)
        return [float(scores)] if isinstance(scores, (float, int)) else [float(v) for v in scores]


def rerank(query: str, hits: list[Hit], model: Reranker) -> list[Hit]:
    if not hits:
        return []
    scores = model.score(query, [hit.unit["content"] for hit in hits])
    if len(scores) != len(hits) or not all(math.isfinite(score) for score in scores):
        raise RetrievalError("invalid reranker scores")
    return sorted(
        [Hit(hit.unit, score) for hit, score in zip(hits, scores, strict=True)],
        key=lambda hit: (-hit.score, hit.unit["unit_id"]),
    )
