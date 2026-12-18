"""Pydantic schemas used to validate every LLM response (FR: schema validation + 1 repair retry)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

QLabel = Literal["OK", "LEADING", "HYPOTHETICAL", "PITCH", "MULTI-PART"]
Relation = Literal["supports", "contradicts", "unrelated"]


def _to_int(v):
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (int, float)):
        return int(v)
    if isinstance(v, str):
        s = v.strip().upper().replace("L", "")
        try:
            return int(float(s))
        except ValueError:
            return v
    return v


class QuestionOut(BaseModel):
    model_config = ConfigDict(extra="forbid")
    turn_id: int
    label: QLabel
    reason: str = ""
    rewrite: str = ""

    @field_validator("turn_id", mode="before")
    @classmethod
    def _tid(cls, v):
        return _to_int(v)

    @field_validator("label", mode="before")
    @classmethod
    def _lbl(cls, v):
        if isinstance(v, str):
            return v.strip().upper().replace("_", "-")
        return v


class UnitOut(BaseModel):
    model_config = ConfigDict(extra="forbid")
    turn_id: int
    quote: str
    ladder: int = Field(ge=0, le=4)
    code: str = ""
    rationale: str = ""
    confidence: float = Field(default=0.7, ge=0.0, le=1.0)

    @field_validator("turn_id", "ladder", mode="before")
    @classmethod
    def _ints(cls, v):
        return _to_int(v)

    @field_validator("confidence", mode="before")
    @classmethod
    def _conf(cls, v):
        if v is None or v == "":
            return 0.7
        try:
            f = float(v)
        except (TypeError, ValueError):
            return 0.7
        if f > 1.0 and f <= 100.0:
            f = f / 100.0
        return max(0.0, min(1.0, f))


class ExtractionOut(BaseModel):
    model_config = ConfigDict(extra="forbid")
    questions: list[QuestionOut] = Field(default_factory=list)
    units: list[UnitOut] = Field(default_factory=list)


class MappingItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    unit_id: str
    hypothesis_id: str
    relation: Relation = "unrelated"

    @field_validator("relation", mode="before")
    @classmethod
    def _rel(cls, v):
        if isinstance(v, str):
            s = v.strip().lower()
            if s in ("support", "supports", "supported"):
                return "supports"
            if s in ("contradict", "contradicts", "contradicted", "refutes"):
                return "contradicts"
            return "unrelated"
        return v


class MappingOut(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mappings: list[MappingItem] = Field(default_factory=list)


class CaseOut(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hypothesis_id: str
    counter_case: str = ""
    cited_unit_ids: list[str] = Field(default_factory=list)


class CounterOut(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cases: list[CaseOut] = Field(default_factory=list)


class PlanOut(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hypothesis_id: str
    target_segment: str = ""
    why: str = ""
    questions: list[str] = Field(default_factory=list)


class NextRoundOut(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plans: list[PlanOut] = Field(default_factory=list)


class KeyTestOut(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ok: bool = True
    model: str = ""
