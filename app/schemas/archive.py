import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_serializer


class ArchiveDocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    uploaded_by: uuid.UUID
    filename: str
    media_type: str
    size_bytes: int
    sha256: str
    source: str | None
    rights: str | None
    ocr_language: str | None
    ocr_engine: str = "tesseract"
    status: Literal["queued", "processing", "needs_review", "failed"]
    error: str | None
    created_at: datetime
    retry_after: int | None


class ArchiveSourceUnitOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    number: int
    kind: Literal["page", "image", "slide", "section"]
    text: str
    confidence: list[dict] | None = None
    original_text: str | None = None

    @model_serializer(mode="wrap")
    def omit_empty_extras(self, handler):
        """Show per-line confidence and the pre-correction text only when a unit has them."""
        data = handler(self)
        for key in ("confidence", "original_text"):
            if data.get(key) is None:
                data.pop(key, None)
        return data


class ArchiveDetailOut(BaseModel):
    document: ArchiveDocumentOut
    units: list[ArchiveSourceUnitOut]


ClaimStatus = Literal["draft", "approved", "rejected"]


class ClaimText(BaseModel):
    site_id: uuid.UUID
    feature: Literal["courtyard", "entrance", "prayer-hall", "citadel-gate", "lattice-window"] | None = None
    statement: str = Field(min_length=1, max_length=1200)
    excerpt: str = Field(min_length=1, max_length=1200)
    classification: Literal["source_fact", "interpretation", "uncertain"] = "uncertain"
    field_kind: Literal["evidence", "monument", "location", "architecture", "material", "history", "culture"] = "evidence"

    @field_validator("statement", "excerpt")
    @classmethod
    def clean_text(cls, value: str) -> str:
        if not value.strip() or "\x00" in value:
            raise ValueError("Enter plain text.")
        return value.strip()


class ClaimCreate(ClaimText):
    unit_number: int = Field(ge=1)


class ClaimReview(ClaimText):
    revision: int = Field(ge=1)
    status: ClaimStatus
    public_original: bool = False
    note: str | None = Field(default=None, max_length=1200)

    @field_validator("note")
    @classmethod
    def validate_note(cls, value: str | None) -> str | None:
        if value is not None and "\x00" in value:
            raise ValueError("Enter plain text.")
        return value


class ClaimOut(ClaimText):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    document_id: uuid.UUID
    unit_number: int
    status: ClaimStatus
    public_original: bool
    revision: int


class DecisionOut(ClaimText):
    model_config = ConfigDict(from_attributes=True)

    revision: int
    actor_id: uuid.UUID
    status: ClaimStatus
    public_original: bool
    note: str | None
    created_at: datetime


class PublicClaimOut(BaseModel):
    id: uuid.UUID
    site_id: uuid.UUID
    site_name: str
    feature: str | None
    statement: str
    unit_number: int
    unit_kind: str
    source: str | None
    rights: str | None
    excerpt: str | None
    original_url: str | None
    classification: str = "uncertain"
    field_kind: str = "evidence"


class UnitCorrection(BaseModel):
    text: str = Field(min_length=1, max_length=200000)
    note: str | None = Field(default=None, max_length=500)

    @field_validator("text", "note")
    @classmethod
    def plain_text(cls, value: str | None) -> str | None:
        if value is not None and "\x00" in value:
            raise ValueError("Enter plain text.")
        return value


class UnitEditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    editor_id: uuid.UUID
    before: str
    after: str
    note: str | None
    created_at: datetime
