from datetime import datetime

from sqlalchemy import select, update, func

from database import get_session
from models.patient import Patient


class PatientRepository:

    @staticmethod
    def create_patient(
        user_id,
        mrn,
        first_name,
        last_name,
        phone,
        allergies,
        medical_history,
        marital_status,
        emergency_contact_name,
        emergency_contact_phone,
        gender,
        blood_group
    ):

        with get_session() as session:
            patient = Patient(
                user_id=user_id,
                mrn=mrn,
                first_name=first_name,
                last_name=last_name,
                phone=phone,
                allergies=allergies,
                medical_history=medical_history,
                marital_status=marital_status,
                emergency_contact_name=emergency_contact_name,
                emergency_contact_phone=emergency_contact_phone,
                gender=gender,
                blood_group=blood_group
            )

            session.add(patient)
            session.commit()

            return patient.patient_id

    @staticmethod
    def get_patient_by_user(user_id):

        with get_session() as session:
            return session.scalar(
                select(Patient).where(
                    Patient.user_id == user_id
                )
            )

    @staticmethod
    def generate_mrn():

        with get_session() as session:
            last_mrn = session.scalar(
                select(Patient.mrn)
                .where(Patient.mrn.like("MRN%"))
                .order_by(Patient.patient_id.desc())
                .limit(1)
            )

            if last_mrn:
                try:
                    next_number = int(last_mrn[3:]) + 1
                except ValueError:
                    next_number = 1
            else:
                next_number = 1

            return f"MRN{next_number:06d}"

    @staticmethod
    def update_emergency_name(user_id, emergency_name):

        with get_session() as session:
            session.execute(
                update(Patient)
                .where(Patient.user_id == user_id)
                .values(
                    emergency_contact_name=emergency_name,
                    updated_at=datetime.now()
                )
            )

            session.commit()

    @staticmethod
    def update_emergency_phone(user_id, emergency_phone):

        with get_session() as session:
            session.execute(
                update(Patient)
                .where(Patient.user_id == user_id)
                .values(
                    emergency_contact_phone=emergency_phone,
                    updated_at=datetime.now()
                )
            )

            session.commit()

    @staticmethod
    def update_phone(user_id, phone):

        with get_session() as session:
            session.execute(
                update(Patient)
                .where(Patient.user_id == user_id)
                .values(
                    phone=phone,
                    updated_at=datetime.now()
                )
            )

            session.commit()