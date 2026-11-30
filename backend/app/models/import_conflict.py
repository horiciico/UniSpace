import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class ImportConflict(Base):
    """An overlap found by the last check, or one an admin accepted earlier (D-033)."""

    __tablename__ = "import_conflicts"

    fingerprint: Mapped[str] = mapped_column(String(40), primary_key=True)
    data: Mapped[dict] = mapped_column(JSONB)
    present: Mapped[bool] = mapped_column(Boolean)  # still there at the last check
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    accepted_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL", name="fk_import_conflicts_accepted_by")
    )
