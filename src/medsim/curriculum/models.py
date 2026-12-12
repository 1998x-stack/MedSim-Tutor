"""Validate a small, explicitly synthetic curriculum fixture."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Identifier = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}$")]


class StrictModel(BaseModel):
    """Reject unknown fields and coercion."""

    model_config = ConfigDict(extra="forbid", strict=True)


class Step(StrictModel):
    id: Identifier
    event: Annotated[str, StringConstraints(min_length=1, max_length=150)]
    requires: list[Identifier] = Field(default_factory=list)


class Rule(StrictModel):
    id: Identifier
    error: Identifier
    score_delta: int = Field(ge=-100, le=0)


class ModePolicy(StrictModel):
    hints: bool


class TeachingPolicy(StrictModel):
    practice: ModePolicy
    assessment: ModePolicy
    review: ModePolicy


class DemoCourse(StrictModel):
    """Draft synthetic-only course; formal medical curriculum is out of scope."""

    schema_version: Literal[1]
    course_id: Identifier
    version: Identifier
    title: Annotated[str, StringConstraints(min_length=1, max_length=250)]
    simulation_only: Literal[True]
    review_status: Literal["draft"]
    source_id: Identifier
    source_version: Identifier
    steps: list[Step] = Field(min_length=1, max_length=100)
    rules: list[Rule] = Field(max_length=100)
    policy: TeachingPolicy

    @model_validator(mode="after")
    def validate_dependencies(self) -> "DemoCourse":
        """Require prior prerequisites and unique IDs; assessment cannot reveal hints."""
        seen: set[str] = set()
        for step in self.steps:
            if step.id in seen:
                raise ValueError("duplicate step ID")
            if len(step.requires) != len(set(step.requires)) or not set(step.requires) <= seen:
                raise ValueError("prerequisites must refer to distinct prior steps")
            seen.add(step.id)
        if len({rule.id for rule in self.rules}) != len(self.rules):
            raise ValueError("duplicate rule ID")
        if self.policy.assessment.hints:
            raise ValueError("assessment hints are prohibited")
        return self
