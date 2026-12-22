"""Photo bytes for field entries, kept in the database so they survive restarts on hosts with a temporary disk."""
from datetime import datetime, timezone

from sqlalchemy import DateTime, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class EntryImage(Base):
    __tablename__ = "entry_images"

    name: Mapped[str] = mapped_column(String(300), primary_key=True)   # same value as entries.image_path
    content_type: Mapped[str] = mapped_column(String(40))
    data: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
