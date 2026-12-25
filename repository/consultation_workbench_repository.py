from datetime import datetime, date

from sqlalchemy import literal, select, update
from database import get_session
from models.patient import Patient
from models.user import User
from repository.appointment_repository import AppointmentRepository
from repository.notification_repository import NotificationRepository
from services.access_control import consent_given
from models.consultation import Consultation
from models.repository_entities import Appointment
from models.clinical_entities import (
    Prescription, PrescriptionMedication, MedicationHistory, Followup
)


class ConsultationWorkbenchRepository:
    @staticmethod
    def start_consultation(appointment_id, provider_id):
        """Move an approved appointment to CONSULTING and return a detached data snapshot."""
        with get_session() as session:
            with session.begin():
                result = session.execute(
                    update(Appointment)
                    .where(Appointment.appointment_id == appointment_id,
                           Appointment.provider_id == provider_id,
                           Appointment.status.in_(('APPROVED', 'CONSULTING')),
                           consent_given(Appointment.patient_id, provider_id))
                    .values(status='CONSULTING')
                )
                if result.rowcount != 1:
                    return None
                row = session.execute(
                    select(Appointment, Patient)
                    .join(Patient, Appointment.patient_id == Patient.patient_id)
                    .where(Appointment.appointment_id == appointment_id)
                ).first()
                if row is None:
                    raise ValueError('Patient record not found for appointment.')
                appointment, patient = row
                return {
                    'appointment_id': appointment.appointment_id,
                    'patient_id': patient.patient_id,
                    'patient_remarks': appointment.patient_remarks,
                    'first_name': patient.first_name,
                    'last_name': patient.last_name,
                    'mrn': patient.mrn,
                    'gender': patient.gender,
                    'blood_group': patient.blood_group,
                    'allergies': patient.allergies,
                    'medical_history': patient.medical_history,
                }

    @staticmethod
    def has_consent(patient_id, provider_id):
        with get_session() as session:
            return session.scalar(
                select(literal(1)).where(consent_given(patient_id, provider_id))) is not None

    @staticmethod
    def consulting_patient(appointment_id, provider_id):
        """Patient of this doctor's unfinished consultation, or None."""
        with get_session() as session:
            return session.scalar(select(Appointment.patient_id).where(
                Appointment.appointment_id == appointment_id,
                Appointment.provider_id == provider_id,
                Appointment.status == 'CONSULTING'))

    @staticmethod
    def patient_login(patient_id):
        """(user_id, password_hash) of the patient, for confirming consent in person."""
        with get_session() as session:
            return session.execute(
                select(User.user_id, User.password_hash)
                .join(Patient, Patient.user_id == User.user_id)
                .where(Patient.patient_id == patient_id)).first()

    @staticmethod
    def grant_consent_again(patient_id, provider_id):
        with get_session() as session, session.begin():
            AppointmentRepository._grant_consent(session, patient_id, provider_id)
            NotificationRepository.add(
                session, patient_id, 'CONSENT', 'Consent granted again',
                'You gave your doctor access again during a consultation.')

    @staticmethod
    def leave_consultation(appointment_id, provider_id):
        """Put an unfinished consultation back in the queue."""
        with get_session() as session, session.begin():
            result = session.execute(
                update(Appointment)
                .where(Appointment.appointment_id == appointment_id,
                       Appointment.provider_id == provider_id,
                       Appointment.status == 'CONSULTING')
                .values(status='APPROVED'))
            return result.rowcount == 1

    @staticmethod
    def describe_symptoms(symptoms):
        """'Fever (severity: high, 3 days); Cough (2 days)', or None."""
        parts = []
        for symptom in symptoms:
            if not symptom['symptom_name']:
                continue
            details = [f"severity: {symptom['severity']}"] if symptom['severity'] else []
            details.append(f"{symptom['duration']} days")
            parts.append(f"{symptom['symptom_name']} ({', '.join(details)})")
        return '; '.join(parts) or None

    @staticmethod
    def complete_consultation(appointment_id, provider_id, symptoms, medications,
                              followups, diagnosis, notes):
        """Persist the entire consultation atomically; return (consultation_id, prescription_id).

        Returns None when the appointment is not in CONSULTING state or the
        patient's consent has been withdrawn.
        """
        with get_session() as session:
            with session.begin():
                # Conditional update ensures only one completion succeeds.
                result = session.execute(
                    update(Appointment)
                    .where(Appointment.appointment_id == appointment_id,
                           Appointment.provider_id == provider_id,
                           Appointment.status == 'CONSULTING',
                           consent_given(Appointment.patient_id, provider_id))
                    .values(status='COMPLETED', completed_at=datetime.now())
                )
                if result.rowcount != 1:
                    return None
                patient_id = session.scalar(
                    select(Appointment.patient_id)
                    .where(Appointment.appointment_id == appointment_id)
                )
                consultation = Consultation(
                    appointment_id=appointment_id,
                    patient_id=patient_id,
                    provider_id=provider_id,
                    consultation_datetime=datetime.now(),
                    consultation_summary=(f'Diagnosis: {diagnosis}\n'
                                          f'Medications: {len(medications)}\n'
                                          f'Followups: {len(followups)}'),
                    diagnosis=diagnosis, notes=notes,
                    symptoms=ConsultationWorkbenchRepository.describe_symptoms(symptoms)
                )
                session.add(consultation)
                session.flush()
                consultation_id = consultation.consultation_id
                prescription_id = None
                if medications:
                    prescription = Prescription(
                        consultation_id=consultation_id, patient_id=patient_id,
                        provider_id=provider_id, issued_date=date.today()
                    )
                    session.add(prescription)
                    session.flush()
                    prescription_id = prescription.prescription_id
                    for med in medications:
                        session.add(PrescriptionMedication(
                            prescription_id=prescription_id,
                            medicine_name=med['medicine'], dosage=med['dosage'],
                            frequency=med['frequency'], duration_days=med['duration'],
                            instructions=med['instructions']
                        ))
                        session.add(MedicationHistory(
                            patient_id=patient_id, prescription_id=prescription_id,
                            medicine_name=med['medicine'], dosage=med['dosage'],
                            frequency=med['frequency'], duration_days=med['duration'],
                            start_date=date.today(), status='ACTIVE'
                        ))
                for followup in followups:
                    session.add(Followup(
                        patient_id=patient_id, consultation_id=consultation_id,
                        provider_id=provider_id,
                        followup_date=date.fromisoformat(followup['date']),
                        remarks=followup['remarks'], status='SCHEDULED'
                    ))
                    NotificationRepository.add(
                        session, patient_id, 'FOLLOWUP', 'Follow-up scheduled',
                        f"Follow-up on {followup['date']}.")
                NotificationRepository.add(
                    session, patient_id, 'CONSULTATION', 'Consultation completed',
                    'Your consultation summary is in your health record.'
                    + (f' Prescription {prescription_id} was issued.'
                       if prescription_id else ''))
            return consultation_id, prescription_id
