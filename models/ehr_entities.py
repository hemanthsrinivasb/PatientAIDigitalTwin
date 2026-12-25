from datetime import date, datetime

from sqlalchemy import (
    Integer,
    String,
    Text,
    Date,
    DateTime,
    Numeric,
    ForeignKey,
    CheckConstraint,
    func
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column
)

from database import Base


class LabReport(Base):

    __tablename__ = "lab_reports"

    report_id: Mapped[int] = mapped_column(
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

    report_name: Mapped[str | None] = mapped_column(
        String
    )

    result_summary: Mapped[str | None] = mapped_column(
        Text
    )

    report_date: Mapped[date | None] = mapped_column(
        Date
    )

    document_id: Mapped[int | None] = mapped_column(
        ForeignKey("healthcare_documents.document_id")
    )


class Referral(Base):

    __tablename__ = "referrals"

    __table_args__ = (
        CheckConstraint(
            "priority IN ('LOW', 'MEDIUM', 'HIGH', 'URGENT')",
            name="ck_referral_priority"
        ),
        CheckConstraint(
            "status IN ('PENDING', 'ACCEPTED', 'COMPLETED', 'REJECTED')",
            name="ck_referral_status"
        ),
    )

    referral_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    patient_id: Mapped[int | None] = mapped_column(
        ForeignKey("patients.patient_id")
    )

    from_provider_id: Mapped[int | None] = mapped_column(
        ForeignKey("providers.provider_id")
    )

    to_provider_id: Mapped[int | None] = mapped_column(
        ForeignKey("providers.provider_id")
    )

    referral_reason: Mapped[str | None] = mapped_column(
        Text
    )

    priority: Mapped[str | None] = mapped_column(
        String
    )

    status: Mapped[str | None] = mapped_column(
        String
    )

    created_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        server_default=func.current_timestamp()
    )


class CarePlan(Base):

    __tablename__ = "care_plans"

    care_plan_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    patient_id: Mapped[int | None] = mapped_column(
        ForeignKey("patients.patient_id")
    )

    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("providers.provider_id")
    )

    title: Mapped[str | None] = mapped_column(
        String
    )

    goal: Mapped[str | None] = mapped_column(
        Text
    )

    status: Mapped[str | None] = mapped_column(
        String
    )

    created_at: Mapped[datetime | None] = mapped_column(
        DateTime
    )


class RiskAssessment(Base):

    __tablename__ = "risk_assessments"

    risk_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    patient_id: Mapped[int | None] = mapped_column(
        ForeignKey("patients.patient_id")
    )

    risk_type: Mapped[str | None] = mapped_column(
        String
    )

    score: Mapped[float | None] = mapped_column(
        Numeric(5, 2)
    )

    severity: Mapped[str | None] = mapped_column(
        String
    )

    rationale: Mapped[str | None] = mapped_column(
        Text
    )

    generated_at: Mapped[datetime | None] = mapped_column(
        DateTime
    )


class ClinicalExtraction(Base):
    """
    Fields extracted from a patient document (existing
    clinical_extractions table). Unverified, machine-extracted data.
    """

    __tablename__ = "clinical_extractions"

    extraction_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )
    document_id: Mapped[int | None] = mapped_column(
        ForeignKey("healthcare_documents.document_id")
    )
    patient_id: Mapped[int | None] = mapped_column(
        ForeignKey("patients.patient_id")
    )
    diagnosis: Mapped[str | None] = mapped_column(Text)
    medications_json: Mapped[str | None] = mapped_column(Text)
    lab_values_json: Mapped[str | None] = mapped_column(Text)
    procedures_json: Mapped[str | None] = mapped_column(Text)
    confidence_score: Mapped[float | None] = mapped_column(
        Numeric(5, 2)
    )
    extracted_at: Mapped[datetime | None] = mapped_column(
        DateTime
    )
