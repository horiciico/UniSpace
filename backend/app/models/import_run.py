from datetime import datetime

from sqlalchemy import DateTime, Integer, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class ImportRun(Base):
    """One run of the import pipelines, from the admin panel or a command line (D-032)."""

    __tablename__ = "import_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(10))  # "panel" or "cli"
    status: Mapped[str] = mapped_column(String(10))  # "running", "done" or "failed"
    step: Mapped[str | None] = mapped_column(String(30))
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    allowed: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    completed: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    result: Mapped[dict | None] = mapped_column(JSONB)
