"""Notifications for patients (patient_id) and doctors (provider_id)."""
from datetime import datetime

from sqlalchemy import func, select, update

from database import get_session
from models.notification import Notification


class NotificationRepository:

    @staticmethod
    def add(session, patient_id, notification_type, title, message, provider_id=None):
        """Add within the caller's transaction, so it matches the change it reports."""
        session.add(Notification(
            patient_id=patient_id, provider_id=provider_id,
            notification_type=notification_type,
            title=title, message=message, status="UNREAD",
            created_at=datetime.now()))

    @staticmethod
    def add_for_provider(session, provider_id, notification_type, title, message):
        NotificationRepository.add(
            session, None, notification_type, title, message, provider_id=provider_id)

    @staticmethod
    def _count_unread(owner):
        with get_session() as session:
            return session.scalar(
                select(func.count(Notification.notification_id))
                .where(owner, Notification.status == "UNREAD")) or 0

    @staticmethod
    def _list(owner, limit):
        with get_session() as session:
            rows = session.scalars(
                select(Notification).where(owner)
                .order_by(Notification.notification_id.desc())
                .limit(limit)).all()
            return [(n.notification_id, n.status, n.title, n.message, n.created_at)
                    for n in rows]

    @staticmethod
    def _mark_read(owner, notification_ids):
        with get_session() as session, session.begin():
            session.execute(
                update(Notification)
                .where(owner, Notification.notification_id.in_(notification_ids))
                .values(status="READ"))

    @staticmethod
    def count_unread(patient_id):
        return NotificationRepository._count_unread(Notification.patient_id == patient_id)

    @staticmethod
    def list_for_patient(patient_id, limit=20):
        return NotificationRepository._list(Notification.patient_id == patient_id, limit)

    @staticmethod
    def mark_read(patient_id, notification_ids):
        NotificationRepository._mark_read(
            Notification.patient_id == patient_id, notification_ids)

    @staticmethod
    def count_unread_for_provider(provider_id):
        return NotificationRepository._count_unread(Notification.provider_id == provider_id)

    @staticmethod
    def list_for_provider(provider_id, limit=20):
        return NotificationRepository._list(Notification.provider_id == provider_id, limit)

    @staticmethod
    def mark_read_for_provider(provider_id, notification_ids):
        NotificationRepository._mark_read(
            Notification.provider_id == provider_id, notification_ids)
