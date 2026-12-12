"""Deterministic, lossless child windows with stable parent provenance."""

import re
from dataclasses import dataclass
from hashlib import sha256

from medsim.retrieval.models import Hit, Release, RetrievalError
from medsim.retrieval.ranking import keyword


@dataclass(frozen=True)
class Child:
    child_id: str
    parent_id: str
    start: int
    end: int
    content: str


def split_unit(unit: dict, max_chars: int = 480) -> list[Child]:
    """Prefer sentence/line boundaries; keep simple Markdown table blocks intact.

    Offsets are Python Unicode code points in the immutable parent text.
    Long unbroken sentences are split at the hard limit, not silently truncated.
    """
    if not 32 <= max_chars <= 4096:
        raise RetrievalError("invalid child size")
    content = unit["content"]
    parent = unit["unit_id"]
    if len(content) <= max_chars or (
        content.lstrip().startswith("|") and all(
            line.lstrip().startswith("|") for line in content.splitlines() if line.strip()
        )
    ):
        bounds = [(0, len(content))]
    else:
        bounds = []
        start = 0
        while start < len(content):
            end = min(start + max_chars, len(content))
            if end < len(content):
                matches = list(re.finditer(r"[。！？!?；;\n]", content[start:end]))
                if matches and matches[-1].end() >= max_chars // 2:
                    end = start + matches[-1].end()
            bounds.append((start, end))
            start = end
    result = []
    for start, end in bounds:
        value = content[start:end]
        identity = f"child-v1:{parent}:{max_chars}:{start}:{end}"
        result.append(Child(sha256(identity.encode()).hexdigest(), parent, start, end, value))
    return result


def parent_keyword(release: Release, query: str, limit: int = 10) -> list[Hit]:
    """Rank child text, collapse by parent, return original immutable parent evidence."""
    children = []
    parents = {unit["unit_id"]: unit for unit in release.units}
    for unit in release.units:
        for child in split_unit(unit):
            children.append({
                **unit, "unit_id": child.child_id, "parent_id": child.parent_id,
                "content": child.content, "content_sha256": sha256(child.content.encode()).hexdigest(),
            })
    derived = Release(release.scope, release.revision, release.digest, tuple(children))
    # The baseline keyword API caps results at 50; group after bounded candidate retrieval.
    ranked = keyword(derived, query, 50)
    seen = set()
    hits = []
    for hit in ranked:
        parent = hit.unit["parent_id"]
        if parent not in seen:
            hits.append(Hit(parents[parent], hit.score))
            seen.add(parent)
    return hits[:limit]
