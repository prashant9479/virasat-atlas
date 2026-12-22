"""Durable local job ledger and reviewed map assets."""
import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, LargeBinary, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AIJob(Base):
    __tablename__ = "ai_jobs"
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("archive_documents.id"), index=True)
    actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True)
    provider: Mapped[str] = mapped_column(String(20))
    model: Mapped[str] = mapped_column(String(200))
    prompt_version: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(30))
    consent: Mapped[bool]
    reserved_microusd: Mapped[int] = mapped_column(Integer, default=0)
    provider_response_id: Mapped[str | None] = mapped_column(String(200))
    usage: Mapped[dict] = mapped_column(JSON, default=dict)
    candidates: Mapped[list] = mapped_column(JSON, default=list)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class AIBudget(Base):
    __tablename__ = "ai_budget"
    id: Mapped[int] = mapped_column(primary_key=True)
    reserved_microusd: Mapped[int] = mapped_column(Integer, default=0)


class RealModelReview(Base):
    """A researcher's decision on the real 3D model suggested for a site. Rejected hides it for good."""
    __tablename__ = "real_model_reviews"
    site_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sites.id"), primary_key=True)
    actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    uid: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(10))
    match: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class LandmarkAsset(Base):
    __tablename__ = "landmark_assets"
    site_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sites.id"), primary_key=True)
    actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    credit: Mapped[str] = mapped_column(String(300))
    license: Mapped[str] = mapped_column(String(300))
    source_url: Mapped[str] = mapped_column(String(1000))
    sha256: Mapped[str] = mapped_column(String(64))
    bearing: Mapped[float]
    width_metres: Mapped[float]
    accuracy: Mapped[str] = mapped_column(String(30), default="illustrative")
    data: Mapped[bytes] = mapped_column(LargeBinary, deferred_raiseload=True)
