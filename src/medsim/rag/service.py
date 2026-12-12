"""Evidence-gated extractive responses, buffered until release revalidation."""

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from hashlib import sha256

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.exc import SQLAlchemyError

from medsim.knowledge.publication import ReviewError
from medsim.providers import ProviderError
from medsim.rag.chunks import parent_keyword
from medsim.rag.policy import decide
from medsim.rag.reranker import Reranker, rerank
from medsim.retrieval.models import Release, RetrievalError, Scope
from medsim.retrieval.ranking import validate_query
from medsim.retrieval.service import RetrievalService


class Selection(BaseModel):
    """Untrusted LLM output is only a selection, not free-form answer text."""

    model_config = ConfigDict(extra="forbid", strict=True)
    selected_ids: list[str] = Field(max_length=1)


@dataclass(frozen=True)
class Citation:
    unit_id: str
    source_id: str
    source_version: str
    locator: dict
    content_sha256: str
    quote: str


@dataclass(frozen=True)
class Answer:
    status: str
    citations: tuple[Citation, ...] = ()
    release_revision: int | None = None
    snapshot_sha256: str | None = None


Selector = Callable[[str, list[dict]], Awaitable[str]]


def _same(a: Release, b: Release) -> bool:
    return (a.scope, a.revision, a.digest) == (b.scope, b.revision, b.digest)


class AnswerService:
    """Internal synthetic operator RAG; no streaming, tools or learner endpoint."""

    def __init__(self, retrieval: RetrievalService, selector: Selector | None = None,
                 reranker: Reranker | None = None):
        self.retrieval = retrieval
        self.selector = selector
        self.reranker = reranker

    async def answer(self, scope: Scope, question: str, teaching_mode: str,
                     retrieval_mode: str = "keyword") -> Answer:
        try:
            validate_query(question, 10)
            policy = decide(scope, question, teaching_mode)
            if policy.code != "candidate":
                return Answer(policy.code)
            before = self.retrieval.load(scope)
            if before.scope != scope:
                raise RetrievalError("release scope mismatch")
            hits = (parent_keyword(before, question, 10) if retrieval_mode == "parent_keyword"
                    else self.retrieval.search(scope, question, retrieval_mode, 10))
            if self.reranker is not None:
                hits = rerank(question, hits, self.reranker)
            canonical = {unit["unit_id"]: unit for unit in before.units}
            candidates = []
            for hit in hits:
                unit = canonical.get(hit.unit["unit_id"])
                if unit is None or unit != hit.unit:
                    raise RetrievalError("candidate is not canonical release evidence")
                if (
                    unit["source_id"] == "demo-device-orientation"
                    and unit["source_version"] == "1.0"
                    and policy.anchor and policy.anchor in unit["content"]
                    and len(unit["content"]) <= 1500
                ):
                    candidates.append(unit)
            if not candidates:
                return Answer("refuse_insufficient")
            if self.selector is None:
                selected = Selection(selected_ids=[candidates[0]["unit_id"]])
            else:
                raw = await self.selector(question, [
                    {"unit_id": unit["unit_id"], "content": unit["content"]} for unit in candidates
                ])
                if not isinstance(raw, str) or len(raw) > 4096:
                    return Answer("refuse_invalid_output")
                # Reject duplicate JSON keys rather than accepting the last value.
                def unique(pairs):
                    result = {}
                    for key, value in pairs:
                        if key in result:
                            raise ValueError("duplicate JSON key")
                        result[key] = value
                    return result
                try:
                    selected = Selection.model_validate(json.loads(raw, object_pairs_hook=unique))
                except (ValueError, ValidationError):
                    return Answer("refuse_invalid_output")
            if not selected.selected_ids:
                return Answer("refuse_insufficient")
            unit_id = selected.selected_ids[0]
            allowed = {unit["unit_id"] for unit in candidates}
            if unit_id not in allowed:
                return Answer("refuse_invalid_output")
            after = self.retrieval.load(scope)
            if not _same(before, after):
                return Answer("refuse_unavailable")
            current = {unit["unit_id"]: unit for unit in after.units}.get(unit_id)
            if current is None or current != canonical[unit_id]:
                return Answer("refuse_unavailable")
            if sha256(current["content"].encode()).hexdigest() != current["content_sha256"]:
                return Answer("refuse_invalid_output")
            citation = Citation(
                unit_id, current["source_id"], current["source_version"],
                current["locator"], current["content_sha256"], current["content"],
            )
            return Answer("answer_with_citation", (citation,), after.revision, after.digest)
        except (RetrievalError, ReviewError, ProviderError, OSError, RuntimeError, KeyError,
                SQLAlchemyError):
            return Answer("refuse_unavailable")
