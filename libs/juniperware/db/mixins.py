"""Reusable model mixins for common patterns."""

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

if TYPE_CHECKING:
    pass


class NameDescriptionMixin:
    """Mixin for models with name and description fields."""

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class SoftDeleteMixin:
    """Mixin for soft-deletable models."""

    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
    )

    @property
    def is_deleted(self) -> bool:
        """Check if the record is soft-deleted."""
        return self.deleted_at is not None

    def soft_delete(self) -> None:
        """Mark the record as deleted."""
        self.deleted_at = datetime.now(timezone.utc)

    def restore(self) -> None:
        """Restore a soft-deleted record."""
        self.deleted_at = None


class SlugMixin:
    """Mixin for models with a URL-friendly slug."""

    slug: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)


class StatusMixin:
    """Mixin for models with a status field."""

    status: Mapped[str] = mapped_column(String(50), default="active", nullable=False, index=True)


class OrderMixin:
    """Mixin for models that need ordering."""

    sort_order: Mapped[int] = mapped_column(default=0, nullable=False, index=True)
