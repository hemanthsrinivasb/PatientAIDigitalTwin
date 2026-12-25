import hashlib
import secrets
import hmac
import logging
from sqlalchemy.exc import IntegrityError
from repository.auth_repository import AuthRepository


logger = logging.getLogger(__name__)


class AuthService:
    SALT_LENGTH = 32

    @staticmethod
    def generate_salt():
        return secrets.token_hex(AuthService.SALT_LENGTH)

    @staticmethod
    def hash_password(password, salt):
        # Preserve existing PBKDF2 format and iteration count for stored hashes.
        return hashlib.pbkdf2_hmac(
            'sha256', password.encode('utf-8'), salt.encode('utf-8'), 100000
        ).hex()

    @staticmethod
    def create_password_hash(password):
        salt = AuthService.generate_salt()
        return f'{salt}${AuthService.hash_password(password, salt)}'

    @staticmethod
    def verify_password(password, stored_hash):
        try:
            salt, password_hash = stored_hash.split('$')
            candidate_hash = AuthService.hash_password(password, salt)
            return hmac.compare_digest(candidate_hash, password_hash)
        except (ValueError, TypeError, AttributeError):
            return False

    @staticmethod
    def register_patient(username, email, password, mrn, first_name, last_name,
                         phone, allergies, medical_history, marital_status,
                         emergency_contact_name, emergency_contact_phone, gender, blood_group):
        try:
            user_data = AuthRepository.register_patient(
                username, email, AuthService.create_password_hash(password), mrn,
                first_name, last_name, phone, allergies, medical_history,
                marital_status, emergency_contact_name, emergency_contact_phone,
                gender, blood_group)
            return True, user_data
        except IntegrityError:
            return False, 'Registration failed. Username, email, or MRN may already exist.'
        except ValueError as ex:
            return False, str(ex)
        except Exception:
            logger.exception('Account operation failed.')
            return False, 'Something went wrong. Please try again.'

    @staticmethod
    def register_doctor(username, email, password, first_name, last_name,
                        specialty, license_number, department, phone, years_of_experience):
        try:
            user_data = AuthRepository.register_doctor(
                username, email, AuthService.create_password_hash(password),
                first_name, last_name, specialty, license_number, department,
                phone, years_of_experience)
            return True, user_data
        except IntegrityError:
            return False, 'Registration failed. Duplicate or invalid doctor information.'
        except ValueError as ex:
            return False, str(ex)
        except Exception:
            logger.exception('Account operation failed.')
            return False, 'Something went wrong. Please try again.'

    @staticmethod
    def register_organization(username, email, password, organization_name,
                              contact_person, phone, address):
        try:
            user_data = AuthRepository.register_organization(
                username, email, AuthService.create_password_hash(password),
                organization_name, contact_person, phone, address)
            return True, user_data
        except IntegrityError:
            return False, 'Registration failed. Organization information may already exist.'
        except ValueError as ex:
            return False, str(ex)
        except Exception:
            logger.exception('Account operation failed.')
            return False, 'Something went wrong. Please try again.'

    @staticmethod
    def account_exists(email):
        return AuthRepository.get_login_credentials(email) is not None

    @staticmethod
    def login(email, password):
        try:
            credentials = AuthRepository.get_login_credentials(email)
            if credentials is None:
                return False, 'Account not found.'
            user_id, password_hash, status = credentials
            if not AuthService.verify_password(password, password_hash):
                return False, 'Invalid email or password.'
            if status != 'ACTIVE':
                return False, 'Your account is not active.'
            user_data, error = AuthRepository.finish_login(user_id)
            if error:
                return False, error
            return True, user_data
        except Exception:
            logger.exception('Account operation failed.')
            return False, 'Something went wrong. Please try again.'

    @staticmethod
    def change_password(user_id, current_password, new_password):
        try:
            current_hash = AuthRepository.get_password_hash(user_id)
            if current_hash is None:
                return False, 'User not found.'
            if not AuthService.verify_password(current_password, current_hash):
                return False, 'Current password incorrect.'
            new_hash = AuthService.create_password_hash(new_password)
            if not AuthRepository.change_password_if_current_hash(user_id, current_hash, new_hash):
                return False, 'Password was changed concurrently. Please try again.'
            return True, 'Password changed successfully.'
        except Exception:
            logger.exception('Account operation failed.')
            return False, 'Something went wrong. Please try again.'
