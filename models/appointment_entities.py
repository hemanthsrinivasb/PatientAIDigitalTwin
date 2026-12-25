from datetime import datetime

from sqlalchemy import (
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey
)

from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class Consent(Base):

    __tablename__ = "consents"

    consent_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    patient_id: Mapped[int | None] = mapped_column(
        ForeignKey("patients.patient_id")
    )

    # The doctor this consent applies to.
    provider_id: Mapped[int | None] = mapped_column(
        ForeignKey("providers.provider_id")
    )

    consent_type: Mapped[str | None] = mapped_column(String)

    purpose: Mapped[str | None] = mapped_column(Text)

    status: Mapped[str | None] = mapped_column(String)

    granted_on: Mapped[datetime | None] = mapped_column(DateTime)

    effective_until: Mapped[datetime | None] = mapped_column(DateTime)


class TimelineEvent(Base):

    __tablename__ = "timeline_events"

    event_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    patient_id: Mapped[int | None] = mapped_column(
        ForeignKey("patients.patient_id")
    )

    event_type: Mapped[str] = mapped_column(
        String,
        nullable=False
    )

    reference_id: Mapped[int | None] = mapped_column(Integer)

    event_date: Mapped[datetime | None] = mapped_column(DateTime)

    description: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime | None] = mapped_column(DateTime)