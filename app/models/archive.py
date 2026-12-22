"""Private archive originals and their extracted source units."""
import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, ForeignKeyConstraint, Integer, LargeBinary, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ArchiveDocument(Base):
    __tablename__ = "archive_documents"
    __table_args__ = (UniqueConstraint("uploaded_by", "sha256"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    uploaded_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    filename: Mapped[str] = mapped_column(String(255))
    media_type: Mapped[str] = mapped_column(Text)
    size_bytes: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    source: Mapped[str | None] = mapped_column(String(500))
    rights: Mapped[str | None] = mapped_column(String(500))
    ocr_language: Mapped[str | None] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(20), default="queued")
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )
    ocr_engine: Mapped[str] = mapped_column(String(30), default="tesseract")
    processing_token: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    retry_after: Mapped[int | None] = mapped_column(Integer)
    original: Mapped[bytes] = mapped_column(LargeBinary, deferred_raiseload=True)


class ArchiveSourceUnit(Base):
    __tablename__ = "archive_source_units"

    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("archive_documents.id", ondelete="CASCADE"), primary_key=True
    )
    number: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(10))
    text: Mapped[str] = mapped_column(Text)
    # Per-line Tesseract confidence, [{"text": ..., "conf": 0-100}], when the unit was read by OCR.
    confidence: Mapped[list | None] = mapped_column(JSON, nullable=True)
    # The text exactly as first extracted; set the first time a researcher corrects the unit.
    original_text: Mapped[str | None] = mapped_column(Text, nullable=True)


class ArchiveClaim(Base):
    __tablename__ = "archive_claims"
    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id", "unit_number"],
            ["archive_source_units.document_id", "archive_source_units.number"],
            ondelete="CASCADE",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    unit_number: Mapped[int]
    site_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sites.id"), index=True)
    feature: Mapped[str | None] = mapped_column(String(30))
    statement: Mapped[str] = mapped_column(Text)
    excerpt: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), index=True)
    public_original: Mapped[bool]
    revision: Mapped[int]
    classification: Mapped[str] = mapped_column(String(30), default="uncertain")
    field_kind: Mapped[str] = mapped_column(String(30), default="evidence")


class ArchiveDecision(Base):
    __tablename__ = "archive_decisions"

    claim_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("archive_claims.id", ondelete="CASCADE"), primary_key=True)
    revision: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    site_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sites.id"))
    feature: Mapped[str | None] = mapped_column(String(30))
    statement: Mapped[str] = mapped_column(Text)
    excerpt: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10))
    public_original: Mapped[bool]
    note: Mapped[str | None] = mapped_column(Text)
    classification: Mapped[str] = mapped_column(String(30), default="uncertain")
    field_kind: Mapped[str] = mapped_column(String(30), default="evidence")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class ArchiveUnitEdit(Base):
    """Append-only record of a researcher's correction to an extracted unit."""
    __tablename__ = "archive_unit_edits"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    unit_number: Mapped[int]
    editor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    before: Mapped[str] = mapped_column(Text)
    after: Mapped[str] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
