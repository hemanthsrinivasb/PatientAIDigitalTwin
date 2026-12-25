from datetime import date
 
from sqlalchemy import select, func
 
from database import get_session
 
from models.repository_entities import Appointment
 
from models.consultation import Consultation
 
from models.clinical_entities import (
    Prescription,
    Followup
)
 
from repository.notification_repository import NotificationRepository
 
 
class DashboardRepository:
 
    # ======================================
    # TOTAL APPOINTMENTS
    # ======================================
 
    @staticmethod
    def get_total_appointments(patient_id):
 
        with get_session() as session:
 
            stmt = (
                select(
                    func.count(Appointment.appointment_id)
                )
                .where(
                    Appointment.patient_id == patient_id
                )
            )
 
            return session.scalar(stmt) or 0
 
    # ======================================
    # TOTAL PRESCRIPTIONS
    # ======================================
 
    @staticmethod
    def get_total_prescriptions(patient_id):
 
        with get_session() as session:
 
            stmt = (
                select(
                    func.count(Prescription.prescription_id)
                )
                .where(
                    Prescription.patient_id == patient_id
                )
            )
 
            return session.scalar(stmt) or 0
 
    # ======================================
    # UPCOMING FOLLOWUPS
    # ======================================
 
    @staticmethod
    def get_followup_count(patient_id):
 
        with get_session() as session:
 
            stmt = (
                select(
                    func.count(Followup.followup_id)
                )
                .where(
                    Followup.patient_id == patient_id,
                    Followup.status == "SCHEDULED",
                    Followup.followup_date >= date.today()
                )
            )
 
            return session.scalar(stmt) or 0
 
    # ======================================
    # UNREAD NOTIFICATIONS
    # ======================================
 
    @staticmethod
    def get_unread_notifications(patient_id):
 
        return NotificationRepository.count_unread(patient_id)
 
    # ======================================
    # LATEST CONSULTATION
    # ======================================
 
    @staticmethod
    def get_latest_consultation(patient_id):
 
        with get_session() as session:
 
            stmt = (
                select(
                    Consultation.consultation_datetime
                )
                .where(
                    Consultation.patient_id == patient_id
                )
                .order_by(
                    Consultation.consultation_datetime.desc()
                )
                .limit(1)
            )
 
            return session.scalar(stmt)
