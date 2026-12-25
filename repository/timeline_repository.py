"""SQLAlchemy persistence for the Patient Digital Twin timeline."""
from datetime import datetime
from sqlalchemy import select
from database import get_session
from utils.clinical_status import followup_status
from models.consultation import Consultation
from models.clinical_entities import Prescription, Followup
from models.ehr_entities import LabReport, Referral, CarePlan, RiskAssessment
from models.repository_entities import Specialty
from models.specialist_recommendation import SpecialistRecommendation
from models.appointment_entities import TimelineEvent
from models.healthcare_document import HealthcareDocument


class TimelineRepository:
    @staticmethod
    def get_patient_timeline(patient_id):
        """Return independent event dictionaries for sorting and presentation."""
        timeline = []
        with get_session() as session:
            for row in session.execute(select(Consultation.consultation_datetime, Consultation.diagnosis)
                                       .where(Consultation.patient_id == patient_id)):
                timeline.append({'date': row.consultation_datetime, 'type': 'CONSULTATION',
                                 'description': f"Consultation completed - {row.diagnosis or 'No diagnosis'}"})

            for row in session.execute(select(Prescription.issued_date, Prescription.prescription_id)
                                       .where(Prescription.patient_id == patient_id)):
                timeline.append({'date': row.issued_date, 'type': 'PRESCRIPTION',
                                 'description': f'Prescription issued (ID: {row.prescription_id})'})

            for row in session.execute(select(LabReport.report_date, LabReport.report_name)
                                       .where(LabReport.patient_id == patient_id)):
                timeline.append({'date': row.report_date, 'type': 'LAB_REPORT',
                                 'description': f'Lab Report Uploaded - {row.report_name}'})

            for row in session.execute(select(Followup.followup_date, Followup.status)
                                       .where(Followup.patient_id == patient_id)):
                timeline.append({'date': row.followup_date, 'type': 'FOLLOWUP',
                                 'description': f'Follow-up ({followup_status(row.status, row.followup_date)})'})

            for row in session.execute(select(Referral.created_at, Referral.referral_reason, Referral.status)
                                       .where(Referral.patient_id == patient_id)):
                timeline.append({'date': row.created_at, 'type': 'REFERRAL',
                                 'description': f'Referral - {row.referral_reason} [{row.status}]'})

            for row in session.execute(select(CarePlan.created_at, CarePlan.title, CarePlan.status)
                                       .where(CarePlan.patient_id == patient_id)):
                timeline.append({'date': row.created_at, 'type': 'CARE_PLAN',
                                 'description': f'Care Plan - {row.title} [{row.status}]'})

            for row in session.execute(select(RiskAssessment.generated_at, RiskAssessment.risk_type,
                                              RiskAssessment.severity)
                                       .where(RiskAssessment.patient_id == patient_id)):
                timeline.append({'date': row.generated_at, 'type': 'RISK',
                                 'description': f'Risk Assessment - {row.risk_type} ({row.severity})'})

            for row in session.execute(
                select(SpecialistRecommendation.generated_at, Specialty.specialty_name)
                .join(Specialty, SpecialistRecommendation.specialty_id == Specialty.specialty_id)
                .where(SpecialistRecommendation.patient_id == patient_id)
            ):
                timeline.append({'date': row.generated_at, 'type': 'SPECIALIST',
                                 'description': f'Specialist Recommended - {row.specialty_name}'})
            for row in session.execute(
                select(TimelineEvent.event_date, HealthcareDocument.file_name)
                .join(HealthcareDocument,
                      HealthcareDocument.document_id == TimelineEvent.reference_id)
                .where(TimelineEvent.patient_id == patient_id,
                       TimelineEvent.event_type == 'DOCUMENT_UPLOAD',
                       HealthcareDocument.patient_id == patient_id,
                       HealthcareDocument.status == 'ACTIVE')
            ):
                timeline.append({'date': row.event_date, 'type': 'DOCUMENT_UPLOAD',
                                 'description': f'Document uploaded - {row.file_name}'})
        return timeline

    @staticmethod
    def add_document_event(patient_id, document_id, event_date):
        """Insert one document upload event, or return True if already present."""
        with get_session() as session:
            with session.begin():
                existing = session.scalar(
                    select(TimelineEvent.event_id).where(
                        TimelineEvent.patient_id == patient_id,
                        TimelineEvent.event_type == 'DOCUMENT_UPLOAD',
                        TimelineEvent.reference_id == document_id
                    ).limit(1))
                if existing is not None:
                    return True
                session.add(TimelineEvent(
                    patient_id=patient_id, event_type='DOCUMENT_UPLOAD',
                    reference_id=document_id, event_date=event_date,
                    description='Healthcare document uploaded', created_at=datetime.now()))
        return True
