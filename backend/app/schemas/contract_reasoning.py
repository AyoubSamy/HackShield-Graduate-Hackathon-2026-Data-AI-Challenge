from datetime import date
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class ContractEvidence(BaseModel):
    evidence_id: str = Field(pattern=r"^ev-[a-z0-9-]+$")
    source_type: Literal["form", "image", "pdf", "audio", "contract"]
    claim: str
    confidence: float = Field(ge=0, le=1)
    source_ref: str | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)


class ContractReasoningInput(BaseModel):
    claim_id: str = Field(min_length=1)
    domain: Literal["auto"]
    evidences: list[ContractEvidence]

    @model_validator(mode="after")
    def validate_unique_evidence_ids(self) -> "ContractReasoningInput":
        if len({item.evidence_id for item in self.evidences}) != len(self.evidences):
            raise ValueError("Evidence identifiers must be unique within a claim")
        return self


class Policy(BaseModel):
    policy_id: str = Field(min_length=1)
    effective_from: date
    effective_to: date
    coverage: list[str]
    deductible_eur: Decimal = Field(ge=0, decimal_places=2)

    @model_validator(mode="after")
    def validate_effective_period(self) -> "Policy":
        if self.effective_from > self.effective_to:
            raise ValueError("Policy effective dates are out of order")
        return self


class ClauseCitation(BaseModel):
    clause_id: str
    source_ref: str
    quote: str
    evidence_ids: list[str]


class ContractReasoningResult(BaseModel):
    claim_id: str
    coverage_decision: Literal["covered", "not_covered", "undetermined"]
    reason: str
    explanation: str
    explanation_source: Literal["local", "groq"] = "local"
    policy_id: str | None = None
    eligible_amount_eur: Decimal | None = None
    citations: list[ClauseCitation] = Field(default_factory=list)
