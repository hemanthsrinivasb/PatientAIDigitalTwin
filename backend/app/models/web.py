"""Tables added by the web platform. The clinical tables live in the shared models package."""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON, Boolean, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text,
    UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column

import app.core.config  # noqa: F401  (path setup)
import models  # noqa: F401  (registers the shared tables)
import models.repository_entities  # noqa: F401
import models.waitlist  # noqa: F401
from app.core.security import utcnow
from database import Base


def pk():
    return mapped_column(Integer, primary_key=True, autoincrement=True)


def fk(target, **options):
    options.setdefault("index", True)
    return mapped_column(ForeignKey(target), **options)


def created():
    return mapped_column(DateTime, default=utcnow, nullable=False)


USER, PATIENT, PROVIDER = "users.user_id", "patients.patient_id", "providers.provider_id"
DOCUMENT, CONSULTATION = "healthcare_documents.document_id", "consultations.consultation_id"


class RolePermission(Base):
    __tablename__ = "role_permissions"
    role: Mapped[str] = mapped_column(String, primary_key=True)
    permission: Mapped[str] = mapped_column(String, primary_key=True)
    allowed: Mapped[bool] = mapped_column(Boolean, nullable=False)


class UserSecurity(Base):
    __tablename__ = "user_security"
    user_id: Mapped[int] = mapped_column(ForeignKey(USER), primary_key=True)
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime)
    mfa_secret: Mapped[str | None] = mapped_column(String)  # encrypted
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mfa_last_step: Mapped[int | None] = mapped_column(Integer)


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    session_id: Mapped[int] = pk()
    user_id: Mapped[int] = fk(USER, nullable=False)
    refresh_hash: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    previous_hash: Mapped[str | None] = mapped_column(String, index=True)
    rotated_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = created()
    last_used_at: Mapped[datetime] = created()
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)
    ip_address: Mapped[str | None] = mapped_column(String)
    user_agent: Mapped[str | None] = mapped_column(String)


class StaffProfile(Base):
    """Nurse, care coordinator, caregiver or administrator."""
    __tablename__ = "staff_profiles"
    user_id: Mapped[int] = mapped_column(ForeignKey(USER), primary_key=True)
    first_name: Mapped[str] = mapped_column(String, nullable=False)
    last_name: Mapped[str] = mapped_column(String, nullable=False)
    phone: Mapped[str | None] = mapped_column(String)


class PatientDetails(Base):
    __tablename__ = "patient_details"
    patient_id: Mapped[int] = mapped_column(ForeignKey(PATIENT), primary_key=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    # Off until the patient allows it: records may then go to the external model.
    allow_external_ai: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    email_notifications: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ProviderVerification(Base):
    __tablename__ = "provider_verifications"
    provider_id: Mapped[int] = mapped_column(ForeignKey(PROVIDER), primary_key=True)
    status: Mapped[str] = mapped_column(String, default="PENDING", nullable=False)
    decided_by: Mapped[int | None] = fk(USER)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime)
    note: Mapped[str | None] = mapped_column(Text)


class CareLink(Base):
    """A nurse, coordinator or caregiver who may see one patient, once that patient agrees."""
    __tablename__ = "care_links"
    __table_args__ = (UniqueConstraint("patient_id", "user_id"),)
    link_id: Mapped[int] = pk()
    patient_id: Mapped[int] = fk(PATIENT, nullable=False)
    user_id: Mapped[int] = fk(USER, nullable=False)
    kind: Mapped[str] = mapped_column(String, nullable=False)  # CAREGIVER or CARE_TEAM
    relationship: Mapped[str | None] = mapped_column(String)
    scopes: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String, default="PENDING", nullable=False)
    requested_by: Mapped[int | None] = fk(USER)
    created_at: Mapped[datetime] = created()
    decided_at: Mapped[datetime | None] = mapped_column(DateTime)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime)


class DocumentMeta(Base):
    __tablename__ = "document_meta"
    document_id: Mapped[int] = mapped_column(ForeignKey(DOCUMENT), primary_key=True)
    sha256: Mapped[str] = mapped_column(String, index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    document_date: Mapped[date | None] = mapped_column(Date)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime)
    retain_until: Mapped[date | None] = mapped_column(Date)


class ClinicalFact(Base):
    """Authoritative clinical data: entered or approved by a clinician."""
    __tablename__ = "clinical_facts"
    fact_id: Mapped[int] = pk()
    patient_id: Mapped[int] = fk(PATIENT, nullable=False)
    category: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    observed_on: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String, default="ACTIVE", nullable=False)
    source: Mapped[str] = mapped_column(String, nullable=False)  # DOCUMENT or CLINICIAN
    document_id: Mapped[int | None] = fk(DOCUMENT)
    quote: Mapped[str | None] = mapped_column(Text)
    replaces_id: Mapped[int | None] = fk("clinical_facts.fact_id")
    correction_reason: Mapped[str | None] = mapped_column(Text)
    recorded_by: Mapped[int] = fk(USER, nullable=False)
    created_at: Mapped[datetime] = created()


class ExtractionReview(Base):
    __tablename__ = "extraction_reviews"
    review_id: Mapped[int] = pk()
    patient_id: Mapped[int] = fk(PATIENT, nullable=False)
    document_id: Mapped[int] = fk(DOCUMENT, nullable=False)
    category: Mapped[str] = mapped_column(String, nullable=False)
    original: Mapped[dict] = mapped_column(JSON, nullable=False)
    decision: Mapped[str] = mapped_column(String, nullable=False)  # APPROVED, EDITED, REJECTED
    fact_id: Mapped[int | None] = fk("clinical_facts.fact_id")
    note: Mapped[str | None] = mapped_column(Text)
    reviewed_by: Mapped[int] = fk(USER, nullable=False)
    created_at: Mapped[datetime] = created()


class ConflictResolution(Base):
    __tablename__ = "conflict_resolutions"
    __table_args__ = (UniqueConstraint("patient_id", "conflict_key"),)
    resolution_id: Mapped[int] = pk()
    patient_id: Mapped[int] = fk(PATIENT, nullable=False)
    conflict_key: Mapped[str] = mapped_column(String, nullable=False)
    resolution: Mapped[str] = mapped_column(Text, nullable=False)
    resolved_by: Mapped[int] = fk(USER, nullable=False)
    created_at: Mapped[datetime] = created()


class ReferralDetails(Base):
    __tablename__ = "referral_details"
    referral_id: Mapped[int] = mapped_column(ForeignKey("referrals.referral_id"), primary_key=True)
    specialty_id: Mapped[int | None] = fk("specialties.specialty_id")
    clinical_summary: Mapped[str | None] = mapped_column(Text)


class ReferralEvent(Base):
    __tablename__ = "referral_events"
    event_id: Mapped[int] = pk()
    referral_id: Mapped[int] = fk("referrals.referral_id", nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    user_id: Mapped[int] = fk(USER, nullable=False)
    created_at: Mapped[datetime] = created()


class SymptomAnalysis(Base):
    __tablename__ = "symptom_analyses"
    analysis_id: Mapped[int] = pk()
    patient_id: Mapped[int] = fk(PATIENT, nullable=False)
    requested_by: Mapped[int] = fk(USER, nullable=False)
    symptoms: Mapped[str] = mapped_column(Text, nullable=False)
    result: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = created()


class ClinicalNote(Base):
    __tablename__ = "clinical_notes"
    note_id: Mapped[int] = pk()
    patient_id: Mapped[int] = fk(PATIENT, nullable=False)
    provider_id: Mapped[int] = fk(PROVIDER, nullable=False)
    consultation_id: Mapped[int | None] = fk(CONSULTATION)
    source: Mapped[str] = mapped_column(String, default="TYPED", nullable=False)  # TYPED or VOICE
    content: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    transcript: Mapped[str | None] = mapped_column(Text)
    audio_path: Mapped[str | None] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default="DRAFT", nullable=False)
    status_detail: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created()
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    signed_at: Mapped[datetime | None] = mapped_column(DateTime)


class PrescriptionDraft(Base):
    __tablename__ = "prescription_drafts"
    draft_id: Mapped[int] = pk()
    patient_id: Mapped[int] = fk(PATIENT, nullable=False)
    # The doctor who must approve it.
    provider_id: Mapped[int] = fk(PROVIDER, nullable=False)
    consultation_id: Mapped[int | None] = fk(CONSULTATION)
    note_id: Mapped[int | None] = fk("clinical_notes.note_id")
    items: Mapped[list] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String, default="DRAFT", nullable=False)
    override_reason: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[int] = fk(USER, nullable=False)
    created_at: Mapped[datetime] = created()
    decided_at: Mapped[datetime | None] = mapped_column(DateTime)
    prescription_id: Mapped[int | None] = fk("prescriptions.prescription_id")


class MedicineOrder(Base):
    """A patient's order for medicines that were prescribed on this platform."""
    __tablename__ = "medicine_orders"
    order_id: Mapped[int] = pk()
    patient_id: Mapped[int] = fk(PATIENT, nullable=False)
    status: Mapped[str] = mapped_column(String, default="PLACED", nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    phone: Mapped[str] = mapped_column(String, nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    payment_method: Mapped[str] = mapped_column(String, nullable=False)  # ON_DELIVERY or UPI_DEMO
    payment_status: Mapped[str] = mapped_column(String, default="DUE", nullable=False)
    # Set by the pharmacist when accepting; the platform has no price list.
    total: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    created_at: Mapped[datetime] = created()


class MedicineOrderItem(Base):
    __tablename__ = "medicine_order_items"
    item_id: Mapped[int] = pk()
    order_id: Mapped[int] = fk("medicine_orders.order_id", nullable=False)
    medication_id: Mapped[int] = fk("prescription_medications.medication_id", nullable=False)
    days: Mapped[int] = mapped_column(Integer, nullable=False)


class MedicineOrderEvent(Base):
    __tablename__ = "medicine_order_events"
    event_id: Mapped[int] = pk()
    order_id: Mapped[int] = fk("medicine_orders.order_id", nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    user_id: Mapped[int] = fk(USER, nullable=False)
    created_at: Mapped[datetime] = created()


class Conversation(Base):
    __tablename__ = "conversations"
    conversation_id: Mapped[int] = pk()
    user_id: Mapped[int] = fk(USER, nullable=False)
    patient_id: Mapped[int] = fk(PATIENT, nullable=False)
    title: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = created()
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class Message(Base):
    __tablename__ = "messages"
    message_id: Mapped[int] = pk()
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("conversations.conversation_id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    meta: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = created()


class AiJob(Base):
    __tablename__ = "ai_jobs"
    __table_args__ = (Index("ix_ai_jobs_status", "status", "job_id"),)
    job_id: Mapped[int] = pk()
    kind: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, default="QUEUED", nullable=False)
    patient_id: Mapped[int | None] = fk(PATIENT)
    document_id: Mapped[int | None] = fk(DOCUMENT)
    note_id: Mapped[int | None] = fk("clinical_notes.note_id")
    requested_by: Mapped[int | None] = fk(USER)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # Error class and a safe message; never record content.
    error: Mapped[str | None] = mapped_column(Text)
    result: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = created()
    run_after: Mapped[datetime] = created()
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)


class UserNotice(Base):
    """Notifications for users without a patient or provider profile."""
    __tablename__ = "user_notices"
    notice_id: Mapped[int] = pk()
    user_id: Mapped[int] = fk(USER, nullable=False)
    kind: Mapped[str] = mapped_column(String, nullable=False)
    title: Mapped[str] = mapped_column(String, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String, default="UNREAD", nullable=False)
    created_at: Mapped[datetime] = created()


class EmailMessage(Base):
    """Outgoing email. The text never contains clinical details."""
    __tablename__ = "email_messages"
    email_id: Mapped[int] = pk()
    user_id: Mapped[int] = fk(USER, nullable=False)
    subject: Mapped[str] = mapped_column(String, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String, default="PENDING", nullable=False, index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = created()
    sent_at: Mapped[datetime | None] = mapped_column(DateTime)


class ReminderSent(Base):
    __tablename__ = "reminders_sent"
    key: Mapped[str] = mapped_column(String, primary_key=True)
    created_at: Mapped[datetime] = created()


class ErrorEvent(Base):
    __tablename__ = "error_events"
    error_id: Mapped[int] = pk()
    request_id: Mapped[str] = mapped_column(String, nullable=False)
    method: Mapped[str] = mapped_column(String, nullable=False)
    route: Mapped[str] = mapped_column(String, nullable=False)
    error_type: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = created()
