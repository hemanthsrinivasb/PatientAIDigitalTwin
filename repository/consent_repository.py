"""SQLAlchemy persistence for patient consent management."""
from datetime import datetime, timezone

from sqlalchemy import select, update
from database import get_session
from models.patient import Patient
from models.appointment_entities import Consent
from models.document_entities import AuditLog
from models.doctor import Doctor
from repository.notification_repository import NotificationRepository


class ConsentRepository:
    @staticmethod
    def get_patient_id(user_id):
        with get_session() as session:
            return session.scalar(
                select(Patient.patient_id).where(Patient.user_id == user_id)
            )

    @staticmethod
    def get_patient_consents(patient_id):
        """Return consent details in the same field order as the original service."""
        with get_session() as session:
            stmt = (
                select(
                    Consent.consent_id,
                    Consent.consent_type,
                    Consent.purpose,
                    Consent.status,
                    Consent.granted_on,
                    Consent.effective_until,
                    (Doctor.first_name + ' ' + Doctor.last_name).label('doctor'),
                )
                .outerjoin(Doctor, Doctor.provider_id == Consent.provider_id)
                .where(Consent.patient_id == patient_id)
                .order_by(Consent.consent_id.desc())
            )
            return session.execute(stmt).all()

    @staticmethod
    def get_modifiable_consents(patient_id):
        with get_session() as session:
            stmt = (
                select(Consent.consent_id, Consent.consent_type, Consent.status,
                       (Doctor.first_name + ' ' + Doctor.last_name).label('doctor'))
                .outerjoin(Doctor, Doctor.provider_id == Consent.provider_id)
                .where(Consent.patient_id == patient_id)
                .order_by(Consent.consent_id)
            )
            return session.execute(stmt).all()

    @staticmethod
    def get_consent_by_patient(consent_id, patient_id):
        """Return a lightweight snapshot, not an ORM object tied to a closed session."""
        with get_session() as session:
            row = session.execute(
                select(Consent.consent_id, Consent.status)
                .where(
                    Consent.consent_id == consent_id,
                    Consent.patient_id == patient_id,
                )
            ).first()
            return tuple(row) if row is not None else None

    @staticmethod
    def update_consent(consent_id, patient_id, new_status, modified_by, remarks):
        """Update the consent and record the change atomically.

        Returns False when the consent does not belong to this patient.
        The old status is read inside the same transaction.
        """
        if new_status not in ('GRANTED', 'REVOKED', 'EXPIRED'):
            raise ValueError('Invalid consent status.')

        with get_session() as session:
            with session.begin():
                # The patient ownership condition prevents modifying other patients' consents.
                old_status = session.scalar(
                    select(Consent.status).where(
                        Consent.consent_id == consent_id,
                        Consent.patient_id == patient_id,
                    )
                )
                if old_status is None:
                    return False

                # Conditional update avoids overwriting a status changed after the read.
                result = session.execute(
                    update(Consent)
                    .where(
                        Consent.consent_id == consent_id,
                        Consent.patient_id == patient_id,
                        Consent.status == old_status,
                    )
                    .values(status=new_status,
                            **({'effective_until': None} if new_status == 'GRANTED' else {}))
                )
                if result.rowcount != 1:
                    raise ValueError('Consent was modified concurrently. Please try again.')

                # History of consent changes lives in audit_logs.
                session.add(AuditLog(
                    user_id=modified_by,
                    patient_id=patient_id,
                    action='CONSENT_CHANGE',
                    entity_name='consents',
                    entity_id=consent_id,
                    old_value=old_status,
                    new_value=f'{new_status} | {remarks}' if remarks else new_status,
                    performed_at=datetime.now(timezone.utc).replace(tzinfo=None),
                ))
                NotificationRepository.add(
                    session, patient_id, 'CONSENT', 'Consent changed',
                    f'Consent {consent_id} is now {new_status}.')
            return True
