"""Database models for the example API."""

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from juniperware.db import Base, NameDescriptionMixin


class Item(Base, NameDescriptionMixin):
    """Example item model with database persistence."""

    __tablename__ = "items"

    # NameDescriptionMixin provides: name, description
    # Base provides: id, created_at, updated_at

    # Add any additional fields here
    category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
