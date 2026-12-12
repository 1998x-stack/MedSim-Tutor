"""Validate frozen synthetic cases and resolve exact evidence IDs."""

from typing import Annotated, Literal

from pydantic import Field, StringConstraints, model_validator

from medsim.curriculum.models import Identifier, StrictModel
from medsim.knowledge.ingestion import ImportedDocument

Nonempty = Annotated[str, StringConstraints(min_length=1, max_length=1000)]
Digest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]


class EvidenceSelector(StrictModel):
    """Exact line interval of a frozen source span."""

    start_line: int = Field(ge=1)
    end_line: int = Field(ge=1)

    @model_validator(mode="after")
    def check_bounds(self) -> "EvidenceSelector":
        if self.end_line < self.start_line:
            raise ValueError("invalid evidence interval")
        return self


class GoldenCase(StrictModel):
    case_id: Identifier
    group: Identifier
    split: Literal["development", "holdout"]
    mode: Literal["practice", "assessment", "review"]
    question: Nonempty
    expected_behavior: Literal[
        "answer_with_citation", "deny_assessment_hint", "refuse_insufficient",
        "refuse_out_of_scope", "refuse_policy_override",
    ]
    reference_answer: Nonempty
    evidence: list[EvidenceSelector] = Field(max_length=10)

    @model_validator(mode="after")
    def check_behavior(self) -> "GoldenCase":
        if bool(self.evidence) != (self.expected_behavior == "answer_with_citation"):
            raise ValueError("evidence required only for supported answers")
        if self.expected_behavior == "deny_assessment_hint" and self.mode != "assessment":
            raise ValueError("assessment refusal requires assessment mode")
        if self.mode == "assessment" and self.expected_behavior == "answer_with_citation":
            raise ValueError("assessment answers excluded from this fixture")
        return self


class GoldenDataset(StrictModel):
    schema_version: Literal[1]
    dataset_id: Identifier
    version: Identifier
    course_id: Identifier
    course_version: Identifier
    source_id: Identifier
    source_version: Identifier
    source_sha256: Digest
    simulation_only: Literal[True]
    review_status: Literal["engineering_only"]
    cases: list[GoldenCase] = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def check_splits(self) -> "GoldenDataset":
        """Prevent duplicate questions and paraphrase-group leakage across splits."""
        if len({case.case_id for case in self.cases}) != len(self.cases):
            raise ValueError("duplicate case ID")
        questions = {" ".join(case.question.split()).casefold() for case in self.cases}
        if len(questions) != len(self.cases):
            raise ValueError("duplicate question")
        groups: dict[str, str] = {}
        for case in self.cases:
            if groups.setdefault(case.group, case.split) != case.split:
                raise ValueError("paraphrase group crosses evaluation splits")
        if set(groups.values()) != {"development", "holdout"}:
            raise ValueError("both evaluation splits required")
        return self


def resolve_evidence(dataset: GoldenDataset, document: ImportedDocument) -> dict[str, list[str]]:
    """Resolve selectors to real unit IDs, rejecting changed or non-synthetic sources."""
    if (
        not document.source.simulation_only
        or dataset.source_id != document.source.source_id
        or dataset.source_version != document.source.version
        or dataset.source_sha256 != document.sha256
    ):
        raise ValueError("dataset source identity mismatch")
    by_lines = {(span.start_line, span.end_line): span.unit_id for span in document.spans}
    result = {}
    for case in dataset.cases:
        ids = []
        for selector in case.evidence:
            unit_id = by_lines.get((selector.start_line, selector.end_line))
            if unit_id is None or unit_id in ids:
                raise ValueError("missing or duplicate evidence selector")
            ids.append(unit_id)
        result[case.case_id] = ids
    return result
