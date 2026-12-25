"""
Unified Electronic Health Record Service.

AI Patient Digital Twin Platform.

SQLAlchemy ORM implementation.

Features:
- Patient demographics
- Consultation history
- Prescription history
- Laboratory reports
- Healthcare documents
- Document version information
- Follow-ups
- Referrals
- Care plans
- Risk assessments
"""
from sqlalchemy import select, func
from database import get_session
from utils.clinical_status import (
    followup_status, medication_end, medication_status)
from models.patient import Patient
from models.consultation import Consultation
from models.clinical_entities import MedicationHistory
from models.doctor import Doctor
from models.repository_entities import Appointment
from models.clinical_entities import Prescription, PrescriptionMedication, Followup
from models.healthcare_document import HealthcareDocument
from models.document_entities import DocumentVersion
from models.ehr_entities import LabReport, Referral, CarePlan, RiskAssessment


class EhrRepository:
    @staticmethod
    def get_patient_profile(patient_id):
        with get_session() as session:
            patient = session.get(Patient, patient_id)
            if patient is None:
                return None
            fields = ('patient_id', 'mrn', 'first_name', 'last_name', 'phone',
                      'gender', 'blood_group', 'allergies', 'medical_history',
                      'emergency_contact_name', 'emergency_contact_phone')
            return {key: getattr(patient, key) for key in fields}

    @staticmethod
    def get_appointments(patient_id):
        with get_session() as session:
            rows = session.execute(
                select(Appointment, Doctor.first_name, Doctor.last_name)
                .outerjoin(Doctor, Doctor.provider_id == Appointment.provider_id)
                .where(Appointment.patient_id == patient_id)
                .order_by(Appointment.appointment_date.desc())).all()
            return [{'appointment_date': a.appointment_date, 'status': a.status,
                     'reason': a.appointment_reason,
                     'doctor': f'Dr. {first} {last}' if first else None}
                    for a, first, last in rows]

    @staticmethod
    def get_medication_history(patient_id):
        with get_session() as session:
            rows = session.scalars(
                select(MedicationHistory)
                .where(MedicationHistory.patient_id == patient_id)
                .order_by(MedicationHistory.medication_history_id.desc())).all()
            return [{'medicine_name': m.medicine_name, 'dosage': m.dosage,
                     'frequency': m.frequency, 'start_date': m.start_date,
                     'duration_days': m.duration_days,
                     'end_date': medication_end(m.start_date, m.duration_days, m.end_date),
                     'status': medication_status(
                         m.status, m.start_date, m.duration_days, m.end_date)}
                    for m in rows]

    @staticmethod
    def get_consultations(patient_id):
        with get_session() as session:
            records = session.scalars(
                select(Consultation).where(Consultation.patient_id == patient_id)
                .order_by(Consultation.consultation_datetime.desc()).limit(10)
            ).all()
            return [{'consultation_id': c.consultation_id,
                     'consultation_datetime': c.consultation_datetime,
                     'symptoms': c.symptoms, 'diagnosis': c.diagnosis} for c in records]

    @staticmethod
    def get_prescriptions(patient_id):
        with get_session() as session:
            stmt = (select(Prescription.prescription_id, Prescription.issued_date,
                           PrescriptionMedication.medicine_name, PrescriptionMedication.dosage,
                           PrescriptionMedication.frequency, PrescriptionMedication.duration_days)
                    .join(PrescriptionMedication,
                          Prescription.prescription_id == PrescriptionMedication.prescription_id)
                    .where(Prescription.patient_id == patient_id))
            return session.execute(stmt).all()

    @staticmethod
    def get_lab_reports(patient_id):
        with get_session() as session:
            rows = session.scalars(select(LabReport).where(LabReport.patient_id == patient_id)).all()
            return [{'report_id': r.report_id, 'report_name': r.report_name,
                     'report_date': r.report_date, 'result_summary': r.result_summary} for r in rows]

    @staticmethod
    def get_documents(patient_id):
        with get_session() as session:
            # One query obtains the latest version for each document.
            max_version = (select(func.max(DocumentVersion.version_number))
                           .where(DocumentVersion.document_id == HealthcareDocument.document_id)
                           .correlate(HealthcareDocument).scalar_subquery())
            stmt = (select(HealthcareDocument.document_id, HealthcareDocument.document_type,
                           HealthcareDocument.file_name, HealthcareDocument.mime_type,
                           HealthcareDocument.file_size, HealthcareDocument.status,
                           HealthcareDocument.uploaded_at, max_version.label('latest_version'))
                    .where(HealthcareDocument.patient_id == patient_id,
                           HealthcareDocument.status == 'ACTIVE')
                    .order_by(HealthcareDocument.uploaded_at.desc()))
            return session.execute(stmt).all()

    @staticmethod
    def get_followups(patient_id):
        with get_session() as session:
            rows = session.scalars(select(Followup).where(Followup.patient_id == patient_id)).all()
            return [{'followup_date': r.followup_date,
                     'status': followup_status(r.status, r.followup_date),
                     'remarks': r.remarks} for r in rows]

    @staticmethod
    def get_referrals(patient_id):
        with get_session() as session:
            rows = session.scalars(select(Referral).where(Referral.patient_id == patient_id)).all()
            return [{'referral_reason': r.referral_reason, 'priority': r.priority,
                     'status': r.status} for r in rows]

    @staticmethod
    def get_care_plans(patient_id):
        with get_session() as session:
            rows = session.scalars(select(CarePlan).where(CarePlan.patient_id == patient_id)).all()
            return [{'title': r.title, 'goal': r.goal, 'status': r.status} for r in rows]

    @staticmethod
    def get_risk_assessments(patient_id):
        with get_session() as session:
            rows = session.scalars(
                select(RiskAssessment).where(RiskAssessment.patient_id == patient_id)
                .order_by(RiskAssessment.generated_at.desc())
            ).all()
            return [{'risk_type': r.risk_type, 'score': r.score,
                     'severity': r.severity, 'rationale': r.rationale} for r in rows]
