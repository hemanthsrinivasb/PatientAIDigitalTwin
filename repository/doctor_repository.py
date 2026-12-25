from datetime import datetime, timezone

from sqlalchemy import select, update

from database import get_session

from models.doctor import Doctor
from models.patient import Patient
from models.document_entities import AuditLog

from models.repository_entities import (
    Specialty,
    Appointment
)

from repository.notification_repository import NotificationRepository
from services.access_control import CARE_STATUSES, consent_given

from models.clinical_entities import (
    Prescription,
    PrescriptionMedication, MedicationHistory
)


class DoctorRepository:

    # =====================================
    # VIEW DOCTOR PRESCRIPTIONS
    # =====================================

    @staticmethod
    def get_doctor_prescriptions(provider_id):

        with get_session() as session:

            stmt = (
                select(
                    Prescription.prescription_id,
                    Prescription.patient_id,
                    Prescription.issued_date,
                    PrescriptionMedication.medicine_name,
                    PrescriptionMedication.dosage,
                    PrescriptionMedication.frequency,
                    PrescriptionMedication.duration_days
                )
                .join(
                    PrescriptionMedication,
                    Prescription.prescription_id
                    == PrescriptionMedication.prescription_id
                )
                .where(
                    Prescription.provider_id == provider_id,
                    consent_given(Prescription.patient_id, provider_id)
                )
                .order_by(
                    Prescription.issued_date.desc()
                )
            )

            return session.execute(stmt).all()

    # =====================================
    # VERIFY PRESCRIPTION OWNERSHIP
    # =====================================

    @staticmethod
    def get_prescription_by_provider(
        prescription_id,
        provider_id
    ):

        with get_session() as session:

            stmt = (
                select(
                    Prescription.prescription_id
                )
                .where(
                    Prescription.prescription_id == prescription_id,
                    Prescription.provider_id == provider_id,
                    consent_given(Prescription.patient_id, provider_id)
                )
            )

            return session.scalar(stmt)

    @staticmethod
    def get_prescription_patient(prescription_id, provider_id):
        with get_session() as session:
            return session.scalar(
                select(Prescription.patient_id).where(
                    Prescription.prescription_id == prescription_id,
                    Prescription.provider_id == provider_id,
                    consent_given(Prescription.patient_id, provider_id)))

    # =====================================
    # GET PRESCRIPTION MEDICATIONS
    # =====================================

    @staticmethod
    def get_prescription_medications(
        prescription_id,
        provider_id
    ):

        with get_session() as session:

            stmt = (
                select(
                    PrescriptionMedication.medication_id,
                    PrescriptionMedication.medicine_name,
                    PrescriptionMedication.dosage
                )
                .join(
                    Prescription,
                    Prescription.prescription_id
                    == PrescriptionMedication.prescription_id
                )
                .where(
                    PrescriptionMedication.prescription_id
                    == prescription_id,

                    Prescription.provider_id == provider_id,
                    consent_given(Prescription.patient_id, provider_id)
                )
                .order_by(
                    PrescriptionMedication.medication_id
                )
            )

            return session.execute(stmt).all()

    # =====================================
    # UPDATE PRESCRIPTION MEDICATION
    # =====================================

    @staticmethod
    def update_prescription_medication(
        prescription_id,
        medication_id,
        provider_id,
        medicine_name,
        dosage,
        frequency,
        duration_days,
        instructions
    ):

        with get_session() as session:

            previous = session.execute(
                select(PrescriptionMedication.medicine_name, PrescriptionMedication.dosage)
                .where(PrescriptionMedication.medication_id == medication_id)).first()

            stmt = (
                update(PrescriptionMedication)
                .where(
                    PrescriptionMedication.medication_id
                    == medication_id,

                    PrescriptionMedication.prescription_id
                    == prescription_id,

                    PrescriptionMedication.prescription_id.in_(
                        select(
                            Prescription.prescription_id
                        )
                        .where(
                            Prescription.prescription_id
                            == prescription_id,

                            Prescription.provider_id
                            == provider_id,

                            consent_given(
                                Prescription.patient_id, provider_id)
                        )
                    )
                )
                .values(
                    medicine_name=medicine_name,
                    dosage=dosage,
                    frequency=frequency,
                    duration_days=duration_days,
                    instructions=instructions
                )
            )

            result = session.execute(stmt)

            if result.rowcount:
                patient_id = session.scalar(
                    select(Prescription.patient_id).where(
                        Prescription.prescription_id == prescription_id))
                # The history row the patient, EHR and assistant read.
                history = session.scalar(
                    select(MedicationHistory).where(
                        MedicationHistory.prescription_id == prescription_id,
                        MedicationHistory.medicine_name == previous.medicine_name,
                        MedicationHistory.dosage == previous.dosage).limit(1))
                if history is not None:
                    history.medicine_name = medicine_name
                    history.dosage = dosage
                    history.frequency = frequency
                    history.duration_days = duration_days
                session.add(AuditLog(
                    user_id=session.scalar(
                        select(Doctor.user_id).where(
                            Doctor.provider_id == provider_id)),
                    patient_id=patient_id, action="UPDATE_PRESCRIPTION",
                    entity_name="prescriptions", entity_id=prescription_id,
                    performed_at=datetime.now(timezone.utc).replace(tzinfo=None)))
                NotificationRepository.add(
                    session, patient_id,
                    "PRESCRIPTION", "Prescription updated",
                    f"Your doctor updated prescription {prescription_id}.")

            session.commit()

            return result.rowcount > 0

    # =====================================
    # PATIENT PRESCRIPTION HISTORY
    # =====================================

    @staticmethod
    def get_patient_prescription_history(patient_id):

        with get_session() as session:

            stmt = (
                select(
                    Prescription.prescription_id,
                    Prescription.issued_date,
                    PrescriptionMedication.medicine_name,
                    PrescriptionMedication.dosage,
                    PrescriptionMedication.frequency,
                    PrescriptionMedication.duration_days
                )
                .join(
                    PrescriptionMedication,
                    Prescription.prescription_id
                    == PrescriptionMedication.prescription_id
                )
                .where(
                    Prescription.patient_id == patient_id
                )
                .order_by(
                    Prescription.issued_date.desc()
                )
            )

            return session.execute(stmt).all()

    # =====================================
    # GET OR CREATE SPECIALTY
    # =====================================

    @staticmethod
    def get_or_create_specialty(specialty_name):

        with get_session() as session:

            specialty = session.scalar(
                select(Specialty).where(
                    Specialty.specialty_name == specialty_name
                )
            )

            if specialty:
                return specialty.specialty_id

            specialty = Specialty(
                specialty_name=specialty_name
            )

            session.add(specialty)
            session.flush()

            specialty_id = specialty.specialty_id

            session.commit()

            return specialty_id

    # =====================================
    # GET DOCTOR BY LICENSE NUMBER
    # =====================================

    @staticmethod
    def get_doctor_by_license_number(license_number):

        with get_session() as session:

            return session.scalar(
                select(Doctor).where(
                    Doctor.license_number == license_number
                )
            )

    # =====================================
    # GET DOCTOR BY USER ID
    # =====================================

    @staticmethod
    def get_doctor_by_user(user_id):

        with get_session() as session:

            return session.scalar(
                select(Doctor).where(
                    Doctor.user_id == user_id
                )
            )

    # =====================================
    # CREATE DOCTOR
    # =====================================

    @staticmethod
    def create_doctor(
        user_id,
        first_name,
        last_name,
        specialty_id,
        license_number,
        department_id,
        phone,
        years_of_experience
    ):

        with get_session() as session:

            doctor = Doctor(
                user_id=user_id,
                first_name=first_name,
                last_name=last_name,
                specialty_id=specialty_id,
                license_number=license_number,
                department_id=department_id,
                phone=phone,
                years_of_experience=years_of_experience
            )

            session.add(doctor)

            session.flush()

            provider_id = doctor.provider_id

            session.commit()

            return provider_id

    # =====================================
    # CHECK PROVIDER EXISTS
    # =====================================

    @staticmethod
    def provider_exists(provider_id):

        with get_session() as session:

            return session.get(
                Doctor,
                provider_id
            ) is not None

    # =====================================
    # GET DOCTOR PATIENTS
    # =====================================

    @staticmethod
    def get_doctor_patients(provider_id):

        with get_session() as session:

            stmt = (
                select(
                    Patient.patient_id,
                    Patient.first_name,
                    Patient.last_name,
                    Patient.mrn
                )
                .join(
                    Appointment,
                    Patient.patient_id == Appointment.patient_id
                )
                .where(
                    Appointment.provider_id == provider_id,
                    Appointment.status.in_(CARE_STATUSES),
                    consent_given(Patient.patient_id, provider_id)
                )
                .distinct()
                .order_by(
                    Patient.first_name
                )
            )

            return [
                tuple(row)
                for row in session.execute(stmt).all()
            ]

    # =====================================
    # UPDATE DOCTOR PHONE
    # =====================================

    @staticmethod
    def update_phone(user_id, phone):

        with get_session() as session:

            session.execute(
                update(Doctor)
                .where(
                    Doctor.user_id == user_id
                )
                .values(
                    phone=phone
                )
            )

            session.commit()

    # =====================================
    # UPDATE DOCTOR EXPERIENCE
    # =====================================

    @staticmethod
    def update_experience(user_id, experience):

        with get_session() as session:

            session.execute(
                update(Doctor)
                .where(
                    Doctor.user_id == user_id
                )
                .values(
                    years_of_experience=experience
                )
            )

            session.commit()