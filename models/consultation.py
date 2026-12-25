from datetime import datetime

from sqlalchemy import (
    Integer,
    Text,
    DateTime,
    ForeignKey,
    func
)

from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class Consultation(Base):

    __tablename__ = "consultations"

    consultation_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    appointment_id: Mapped[int | None] = mapped_column(
        ForeignKey("appointments.appointment_id")
    )

    patient_id: Mapped[int | None] = mapped_column(
        ForeignKey("patients.patient_id")
    )

    provider_id: Mapped[int | None] = mapped_column(
        ForeignKey("providers.provider_id")
    )

    consultation_datetime: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False
    )

    consultation_summary: Mapped[str | None] = mapped_column(Text)

    symptoms: Mapped[str | None] = mapped_column(Text)

    diagnosis: Mapped[str | None] = mapped_column(Text)

    notes: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        server_default=func.current_timestamp()
    )