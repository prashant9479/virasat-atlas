"""Public view of a user."""
import uuid
from datetime import datetime

from pydantic import BaseModel

from app.schemas.auth import AccountEmail


class UserOut(BaseModel):
    id: uuid.UUID
    name: str
    email: AccountEmail
    phone: str | None
    role: str
    created_at: datetime

    model_config = {"from_attributes": True}
