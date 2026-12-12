"""Validated retrieval contracts and stable release identities."""

import math
from dataclasses import dataclass
from hashlib import sha256
from typing import Protocol

from medsim.knowledge.ingestion import IDENTIFIER


class RetrievalError(ValueError):
    """Retrieval dependency or integrity failure; do not return partial evidence."""


@dataclass(frozen=True)
class Scope:
    course_id: str
    version: str
    simulation_only: bool = True

    def __post_init__(self) -> None:
        if not IDENTIFIER.fullmatch(self.course_id) or not IDENTIFIER.fullmatch(self.version):
            raise RetrievalError("invalid course scope")
        if self.simulation_only is not True:
            raise RetrievalError("medical retrieval is disabled")


@dataclass(frozen=True)
class Release:
    scope: Scope
    revision: int
    digest: str
    units: tuple[dict, ...]

    @classmethod
    def from_export(cls, scope: Scope, units: list[dict]) -> "Release":
        if not units:
            raise RetrievalError("no published synthetic knowledge")
        revision, digest = units[0]["release_revision"], units[0]["snapshot_sha256"]
        seen = set()
        for unit in units:
            if (
                unit["course_id"] != scope.course_id or unit["course_version"] != scope.version
                or unit["simulation_only"] is not True or unit["publication_status"] != "published"
                or unit["release_revision"] != revision or unit["snapshot_sha256"] != digest
                or unit["unit_id"] in seen
                or sha256(unit["content"].encode()).hexdigest() != unit["content_sha256"]
            ):
                raise RetrievalError("inconsistent release evidence")
            seen.add(unit["unit_id"])
        return cls(scope, revision, digest, tuple(units))


@dataclass(frozen=True)
class Vector:
    dense: tuple[float, ...]
    sparse: dict[int, float]

    def validate(self, dimension: int) -> None:
        if (
            len(self.dense) != dimension or not all(math.isfinite(v) for v in self.dense)
            or not any(self.dense)
            or any(type(k) is not int or not 0 <= k < 2**32 or not math.isfinite(v)
                   or v <= 0 for k, v in self.sparse.items())
        ):
            raise RetrievalError("invalid embedding")


class Embedder(Protocol):
    """One fingerprint must denote identical model, tokenizer and encode configuration."""

    fingerprint: str
    dimension: int

    def encode(self, texts: list[str]) -> list[Vector]: ...


@dataclass(frozen=True)
class Hit:
    unit: dict
    score: float
