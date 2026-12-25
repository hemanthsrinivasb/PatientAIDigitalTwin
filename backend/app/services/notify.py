"""
Notifications. Shared code adds rows to the notifications table; the listener
below also queues an email and tells the patient's caregivers.
"""
from sqlalchemy import event, insert, select

from app.core import config
from app.core.security import utcnow
from app.integrations import email
from app.models.web import CareLink, EmailMessage, PatientDetails, UserNotice
from models.doctor import Doctor
from models.notification import Notification
from models.patient import Patient
from repository.notification_repository import NotificationRepository


def _queue_email(connection, user_id, title):
    # No clinical detail: email is not a private channel.
    connection.execute(insert(EmailMessage).values(
        user_id=user_id, subject=f"Meridian: {title}",
        body=f"{title}.\n\nSign in to read it: {config.FRONTEND_ORIGIN}/login\n",
        status="PENDING" if email.configured() else "NOT_CONFIGURED",
        attempts=0, created_at=utcnow()))


@event.listens_for(Notification, "after_insert")
def fan_out(mapper, connection, target):
    if target.patient_id:
        row = connection.execute(
            select(Patient.user_id, PatientDetails.email_notifications)
            .outerjoin(PatientDetails, PatientDetails.patient_id == Patient.patient_id)
            .where(Patient.patient_id == target.patient_id)).first()
        if row and row.user_id and row.email_notifications is not False:
            _queue_email(connection, row.user_id, target.title)
        if target.notification_type in ("FOLLOWUP", "APPOINTMENT", "REFERRAL"):
            caregivers = connection.scalars(select(CareLink.user_id).where(
                CareLink.patient_id == target.patient_id, CareLink.kind == "CAREGIVER",
                CareLink.status == "ACTIVE")).all()
            for user_id in caregivers:
                connection.execute(insert(UserNotice).values(
                    user_id=user_id, kind=target.notification_type, title=target.title,
                    message=target.message, status="UNREAD", created_at=utcnow()))
    elif target.provider_id:
        user_id = connection.scalar(
            select(Doctor.user_id).where(Doctor.provider_id == target.provider_id))
        if user_id:
            _queue_email(connection, user_id, target.title)


def patient(db, patient_id, kind, title, message):
    NotificationRepository.add(db, patient_id, kind, title, message)


def provider(db, provider_id, kind, title, message):
    NotificationRepository.add_for_provider(db, provider_id, kind, title, message)


def user(db, user_id, kind, title, message):
    db.add(UserNotice(user_id=user_id, kind=kind, title=title, message=message))
