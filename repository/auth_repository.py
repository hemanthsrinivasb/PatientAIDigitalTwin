"""Authentication persistence and atomic account registration."""
from datetime import datetime
from sqlalchemy import select, update
from database import get_session
from models.user import User
from models.patient import Patient
from models.doctor import Doctor
from models.organization import Organization


class AuthRepository:
    @staticmethod
    def _create_user(session, username, email, password_hash, role):
        if session.scalar(select(User.user_id).where(User.email == email)) is not None:
            raise ValueError('Email already exists.')
        if session.scalar(select(User.user_id).where(User.username == username)) is not None:
            raise ValueError('Username already exists.')
        user = User(username=username, email=email, password_hash=password_hash,
                    role=role, status='ACTIVE')
        session.add(user)
        session.flush()
        return user

    @staticmethod
    def _next_mrn(session):
        existing = session.scalars(select(Patient.mrn).where(Patient.mrn.like('MRN%'))).all()
        numbers = [int(value[3:]) for value in existing
                   if value and value.startswith('MRN') and value[3:].isdigit()]
        return f'MRN{max(numbers, default=0) + 1:06d}'

    @staticmethod
    def _user_data(user, role):
        return {'user_id': user.user_id, 'username': user.username,
                'email': user.email, 'role': role}

    @staticmethod
    def register_patient(username, email, password_hash, mrn, first_name, last_name,
                         phone, allergies, medical_history, marital_status,
                         emergency_contact_name, emergency_contact_phone, gender, blood_group):
        # mrn is retained for compatibility; generated value takes precedence.
        with get_session() as session:
            with session.begin():
                user = AuthRepository._create_user(
                    session, username, email, password_hash, 'PATIENT')
                session.add(Patient(
                    user_id=user.user_id, mrn=AuthRepository._next_mrn(session),
                    first_name=first_name, last_name=last_name, phone=phone,
                    allergies=allergies, medical_history=medical_history,
                    marital_status=marital_status,
                    emergency_contact_name=emergency_contact_name,
                    emergency_contact_phone=emergency_contact_phone,
                    gender=gender, blood_group=blood_group))
                return AuthRepository._user_data(user, 'PATIENT')

    @staticmethod
    def register_doctor(username, email, password_hash, first_name, last_name,
                        specialty, license_number, department, phone, years_of_experience):
        with get_session() as session:
            with session.begin():
                user = AuthRepository._create_user(
                    session, username, email, password_hash, 'DOCTOR')
                if session.scalar(select(Doctor.provider_id).where(
                        Doctor.license_number == license_number)) is not None:
                    raise ValueError('License number already registered.')
                session.add(Doctor(
                    user_id=user.user_id, first_name=first_name, last_name=last_name,
                    specialty_id=specialty, license_number=license_number,
                    department_id=department, phone=phone,
                    years_of_experience=years_of_experience))
                return AuthRepository._user_data(user, 'DOCTOR')

    @staticmethod
    def register_organization(username, email, password_hash, organization_name,
                              contact_person, phone, address):
        with get_session() as session:
            with session.begin():
                user = AuthRepository._create_user(
                    session, username, email, password_hash, 'ORGANIZATION')
                session.add(Organization(
                    user_id=user.user_id, organization_name=organization_name,
                    contact_person=contact_person, phone=phone, email=email,
                    address=address))
                return AuthRepository._user_data(user, 'ORGANIZATION')

    @staticmethod
    def get_login_credentials(email):
        with get_session() as session:
            row = session.execute(select(User.user_id, User.password_hash, User.status)
                                  .where(User.email == email)).first()
            return tuple(row) if row else None

    @staticmethod
    def finish_login(user_id):
        """Read role and update login timestamp in a single transaction."""
        with get_session() as session:
            with session.begin():
                user = session.get(User, user_id)
                if user is None or user.status != 'ACTIVE':
                    return None, 'Your account is not active.'
                user.last_login_at = datetime.now()
                return AuthRepository._user_data(user, user.role), None

    @staticmethod
    def get_password_hash(user_id):
        with get_session() as session:
            return session.scalar(select(User.password_hash).where(User.user_id == user_id))

    @staticmethod
    def change_password_if_current_hash(user_id, old_hash, new_hash):
        """Compare-and-swap avoids overwriting a concurrent password change."""
        with get_session() as session:
            result = session.execute(update(User).where(
                User.user_id == user_id, User.password_hash == old_hash
            ).values(password_hash=new_hash, updated_at=datetime.now()))
            session.commit()
            return result.rowcount == 1
