from datetime import date, datetime

from sqlalchemy import (
    Integer,
    String,
    Text,
    Date,
    DateTime,
    ForeignKey
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column
)

from database import Base


class Prescription(Base):

    __tablename__ = "prescriptions"

    prescription_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    consultation_id: Mapped[int | None] = mapped_column(
        ForeignKey("consultations.consultation_id")
    )

    patient_id: Mapped[int | None] = mapped_column(
        ForeignKey("patients.patient_id")
    )

    provider_id: Mapped[int | None] = mapped_column(
        ForeignKey("providers.provider_id")
    )

    issued_date: Mapped[date | None] = mapped_column(Date)


class PrescriptionMedication(Base):

    __tablename__ = "prescription_medications"

    medication_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    prescription_id: Mapped[int | None] = mapped_column(
        ForeignKey("prescriptions.prescription_id")
    )

    medicine_name: Mapped[str | None] = mapped_column(String)

    dosage: Mapped[str | None] = mapped_column(String)

    frequency: Mapped[str | None] = mapped_column(String)

    duration_days: Mapped[int | None] = mapped_column(Integer)

    instructions: Mapped[str | None] = mapped_column(Text)


class MedicationHistory(Base):

    __tablename__ = "medication_history"

    medication_history_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patients.patient_id"),
        nullable=False
    )

    prescription_id: Mapped[int | None] = mapped_column(
        ForeignKey("prescriptions.prescription_id")
    )

    medicine_name: Mapped[str | None] = mapped_column(String)

    dosage: Mapped[str | None] = mapped_column(String)

    frequency: Mapped[str | None] = mapped_column(String)

    duration_days: Mapped[int | None] = mapped_column(Integer)

    start_date: Mapped[date | None] = mapped_column(Date)

    end_date: Mapped[date | None] = mapped_column(Date)

    status: Mapped[str | None] = mapped_column(String)


class Followup(Base):

    __tablename__ = "followups"

    followup_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    patient_id: Mapped[int | None] = mapped_column(
        ForeignKey("patients.patient_id")
    )

    consultation_id: Mapped[int | None] = mapped_column(
        ForeignKey("consultations.consultation_id")
    )

    provider_id: Mapped[int | None] = mapped_column(
        ForeignKey("providers.provider_id")
    )

    followup_date: Mapped[date | None] = mapped_column(Date)

    remarks: Mapped[str | None] = mapped_column(Text)

    status: Mapped[str | None] = mapped_column(String)