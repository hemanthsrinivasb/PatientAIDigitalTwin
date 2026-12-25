from datetime import datetime

from sqlalchemy import (
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    func
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column
)

from database import Base


class Notification(Base):

    __tablename__ = "notifications"

    notification_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    patient_id: Mapped[int | None] = mapped_column(
        ForeignKey("patients.patient_id")
    )

    provider_id: Mapped[int | None] = mapped_column(
        ForeignKey("providers.provider_id")
    )

    notification_type: Mapped[str | None] = mapped_column(
        String
    )

    title: Mapped[str | None] = mapped_column(
        String
    )

    message: Mapped[str | None] = mapped_column(
        Text
    )

    status: Mapped[str | None] = mapped_column(
        String
    )

    created_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
    )