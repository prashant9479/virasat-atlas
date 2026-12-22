"""Photos that visitors offer for building a 3D model of a place. Private until a researcher approves them."""
import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, LargeBinary, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PhotoContribution(Base):
    __tablename__ = "photo_contributions"
    __table_args__ = (UniqueConstraint("site_id", "sha256", name="uq_contribution_site_photo"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    site_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sites.id"), index=True)
    data: Mapped[bytes] = mapped_column(LargeBinary)            # re-encoded JPEG: location and camera metadata removed
    sha256: Mapped[str] = mapped_column(String(64))
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    contributor: Mapped[str | None] = mapped_column(String(80))  # optional credit name given by the visitor
    status: Mapped[str] = mapped_column(String(12), default="pending", index=True)   # pending, approved, rejected
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
