"""
Central authorization.

The role and account status are read from the database; nothing supplied by
the session is trusted beyond the authenticated user_id.

- PATIENT      : own records only
- DOCTOR       : a selected patient with an approved, ongoing or completed
                 appointment with that doctor AND who consents to that doctor
- ORGANIZATION : its own operational data; never patient-level records
"""
import logging
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import or_, select

from database import get_session
from models.appointment_entities import Consent
from models.doctor import Doctor
from models.organization import Organization
from models.patient import Patient
from models.repository_entities import Appointment
from models.user import User
from services.audit_service import AuditService

logger = logging.getLogger(__name__)

def consent_given(patient_column, provider_id):
    """
    SQL condition: the patient in patient_column (a column or an ID) has a
    GRANTED, unexpired consent for this doctor. Every doctor read uses it.
    """
    return (
        select(Consent.consent_id)
        .where(Consent.patient_id == patient_column,
               Consent.provider_id == provider_id,
               Consent.status == "GRANTED",
               or_(Consent.effective_until.is_(None),
                   Consent.effective_until > datetime.now()))
        .exists())


# Appointment states that establish a care relationship.
CARE_STATUSES = ("APPROVED", "CONSULTING", "COMPLETED")


@dataclass(frozen=True)
class AccessContext:
    user_id: int
    role: str
    patient_id: int | None = None
    provider_id: int | None = None
    organization_id: int | None = None


class AccessControl:

    @staticmethod
    def identify(user_data):
        """Resolve the signed-in user to their own profile."""
        user_id = user_data.get("user_id") if isinstance(user_data, dict) else None
        role = user_data.get("role") if isinstance(user_data, dict) else None
        if isinstance(user_id, bool) or not isinstance(user_id, int) or user_id <= 0:
            raise PermissionError("Invalid session.")

        with get_session() as session:
            granted = session.scalar(
                select(User.role)
                .where(User.user_id == user_id, User.status == "ACTIVE",
                       User.role == role))
            if granted is None:
                raise PermissionError("Active account with this role not found.")

            model, key = {
                "PATIENT": (Patient, "patient_id"),
                "DOCTOR": (Doctor, "provider_id"),
                "ORGANIZATION": (Organization, "organization_id"),
            }[granted]
            profile_id = session.scalar(
                select(getattr(model, key)).where(model.user_id == user_id))

        if profile_id is None:
            raise PermissionError("Profile not found.")
        return AccessContext(user_id=user_id, role=granted, **{key: profile_id})

    @classmethod
    def for_patient(cls, user_data, patient_id=None):
        """Context authorized to read one patient's records."""
        context = cls.identify(user_data)

        if context.role == "PATIENT":
            if patient_id is not None and patient_id != context.patient_id:
                raise PermissionError("Patients may only access their own records.")
            return context

        if context.role == "DOCTOR":
            if patient_id is None:
                raise PermissionError("Select a patient first.")
            with get_session() as session:
                related = session.scalar(
                    select(Appointment.appointment_id)
                    .where(Appointment.provider_id == context.provider_id,
                           Appointment.patient_id == patient_id,
                           Appointment.status.in_(CARE_STATUSES),
                           consent_given(patient_id, context.provider_id))
                    .limit(1))
            if related is None:
                cls._log_denial(context.user_id, patient_id)
                raise PermissionError(
                    "This patient is not under your care or has not given consent.")
            return AccessContext(
                user_id=context.user_id, role=context.role,
                provider_id=context.provider_id, patient_id=patient_id)

        raise PermissionError("Organizations cannot access patient records.")

    @staticmethod
    def _log_denial(user_id, patient_id):
        try:
            AuditService.record(user_id, patient_id, "ACCESS_DENIED")
        except Exception:
            # e.g. no such patient. Access stays denied either way.
            logger.warning("Denied access could not be logged.")
