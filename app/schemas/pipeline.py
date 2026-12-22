import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Candidate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    unit_number: int = Field(ge=1)
    field: Literal["evidence", "monument", "location", "architecture", "material", "history", "culture"]
    value: str = Field(min_length=1, max_length=1200)
    excerpt: str = Field(min_length=1, max_length=1200)
    classification: Literal["source_fact", "interpretation", "uncertain"]


class DraftResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    candidates: list[Candidate] = Field(max_length=24)


class DraftRequest(BaseModel):
    provider: Literal["local", "adaption"] = "local"
    consent: bool = False
    # An explicit per-click limit, checked again against server policy.
    max_cost_usd: float = Field(0, ge=0, le=10, allow_inf_nan=False)


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    document_id: uuid.UUID
    provider: str
    model: str
    prompt_version: str
    status: str
    consent: bool
    reserved_microusd: int
    provider_response_id: str | None
    usage: dict
    candidates: list[Candidate]
    error: str | None
    created_at: datetime
