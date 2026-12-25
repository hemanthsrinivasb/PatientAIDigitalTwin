"""
Audit log of access to patient records (existing audit_logs table).

Callers record the access BEFORE showing anything: if it cannot be logged,
record() raises and nothing is shown. No record content is stored.
"""
from datetime import datetime, timezone

from sqlalchemy import select

from database import get_session
from models.doctor import Doctor
from models.document_entities import AuditLog
from models.user import User


class AuditService:

    @staticmethod
    def record(user_id, patient_id, action, entity=None, entity_id=None,
               old=None, new=None):
        with get_session() as session, session.begin():
            session.add(AuditLog(
                user_id=user_id, patient_id=patient_id, action=action,
                entity_name=entity, entity_id=entity_id,
                old_value=old, new_value=new,
                performed_at=datetime.now(timezone.utc).replace(tzinfo=None)))

    @classmethod
    def record_each(cls, user_id, patient_ids, action):
        for patient_id in sorted(set(patient_ids)):
            cls.record(user_id, patient_id, action)

    @staticmethod
    def for_patient(patient_id, limit=50):
        """[(when, who, role, action)] newest first."""
        with get_session() as session:
            rows = session.execute(
                select(AuditLog.performed_at, User.username, User.role,
                       Doctor.first_name, Doctor.last_name, AuditLog.action)
                .outerjoin(User, User.user_id == AuditLog.user_id)
                .outerjoin(Doctor, Doctor.user_id == AuditLog.user_id)
                .where(AuditLog.patient_id == patient_id)
                .order_by(AuditLog.audit_id.desc())
                .limit(limit)).all()
        return [(row.performed_at,
                 f"Dr. {row.first_name} {row.last_name}" if row.first_name
                 else row.username or "Unknown",
                 row.role, row.action)
                for row in rows]
