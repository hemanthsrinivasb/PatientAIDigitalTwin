"""
Patient Digital Twin Timeline Service.

SQLAlchemy 2.x ORM implementation.

Features:
- Consultation timeline
- Prescription timeline
- Laboratory report timeline
- Follow-up timeline
- Referral timeline
- Care plan timeline
- Risk assessment timeline
- Specialist recommendation timeline
- Document upload timeline events
"""

"""Patient Digital Twin timeline presentation and date normalization."""
import logging
from datetime import date, datetime, time, timezone
from repository.patient_repository import PatientRepository
from repository.timeline_repository import TimelineRepository
from services.audit_service import AuditService

logger = logging.getLogger(__name__)


class TimelineService:
    @staticmethod
    def normalize_date(value):
        if value is None:
            return None
        if isinstance(value, datetime):
            return value
        if isinstance(value, date):
            return datetime.combine(value, time.min)
        if isinstance(value, str):
            try:
                return datetime.fromisoformat(value.replace('Z', '+00:00'))
            except ValueError:
                return None
        return None

    @staticmethod
    def _sort_date(value):
        """Normalize aware/naive datetimes to a comparable UTC timestamp."""
        normalized = TimelineService.normalize_date(value)
        if normalized is None:
            return datetime.min.replace(tzinfo=timezone.utc)
        if normalized.tzinfo is None:
            # Preserve the existing naive UTC convention used by document uploads.
            normalized = normalized.replace(tzinfo=timezone.utc)
        return normalized.astimezone(timezone.utc)

    @staticmethod
    def view_timeline(user_data):
        patient = PatientRepository.get_patient_by_user(user_data['user_id'])
        if patient is None:
            print('\n❌ Patient record not found.')
            return
        try:
            AuditService.record(
                user_data['user_id'], patient.patient_id, 'VIEW_TIMELINE')
            timeline = TimelineRepository.get_patient_timeline(patient.patient_id)
            if not timeline:
                print('\nNo healthcare journey events found.')
                return
            timeline.sort(key=lambda item: TimelineService._sort_date(item['date']), reverse=True)
            icon_map = {
                'DOCUMENT_UPLOAD': '📄', 'CONSULTATION': '🩺', 'PRESCRIPTION': '💊', 'LAB_REPORT': '🧪',
                'FOLLOWUP': '📅', 'REFERRAL': '📋', 'CARE_PLAN': '🎯',
                'RISK': '⚠️', 'SPECIALIST': '👨⚕️'
            }
            print('\n' + '=' * 90)
            print('PATIENT JOURNEY TIMELINE')
            print('=' * 90)
            for item in timeline:
                icon = icon_map.get(item['type'], '•')
                print(f"\n{icon} {item['date']}")
                print(item['description'])
                print('-' * 90)
        except Exception:
            logger.exception('Timeline failed.')
            print('\n❌ Unable to load the timeline.')
        finally:
            input('\nPress ENTER to continue...')

    @staticmethod
    def add_document_event(patient_id, document_id, uploaded_date):
        event_date = TimelineService.normalize_date(uploaded_date)
        if event_date is None:
            raise ValueError('Invalid document upload date.')
        return TimelineRepository.add_document_event(patient_id, document_id, event_date)
