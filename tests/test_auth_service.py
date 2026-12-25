"""Authentication against a real temporary database."""
from sqlalchemy import select

from database import get_session
from models.patient import Patient
from models.user import User
from services.auth_service import AuthService

PASSWORD = "Synthetic@123"


def register_patient(email="p1@test.local", username="p1"):
    return AuthService.register_patient(
        username, email, PASSWORD, None, "Test", "Patient", "9000000001",
        None, None, "Single", "Contact", "9000000002", "OTHER", "O+")


def register_doctor(email="d1@test.local", username="d1", license_number="L-1"):
    return AuthService.register_doctor(
        username, email, PASSWORD, "Test", "Doctor", 1, license_number, 1,
        "9100000001", 4)


def register_organization(email="o1@test.local", username="o1"):
    return AuthService.register_organization(
        username, email, PASSWORD, "Test Hospital", "Contact", "9200000001", "Street")


def test_generate_salt():
    first, second = AuthService.generate_salt(), AuthService.generate_salt()
    assert len(first) == AuthService.SALT_LENGTH * 2 and first != second


def test_password_hash_round_trip():
    stored = AuthService.create_password_hash(PASSWORD)
    assert PASSWORD not in stored
    assert AuthService.verify_password(PASSWORD, stored)
    assert not AuthService.verify_password("wrong", stored)


def test_verify_password_invalid_hash():
    assert not AuthService.verify_password(PASSWORD, "invalid_hash")
    assert not AuthService.verify_password(PASSWORD, None)


def test_register_patient_success(db):
    success, data = register_patient()
    assert success and data["role"] == "PATIENT"
    with get_session() as session:
        assert session.scalar(select(Patient.mrn)) == "MRN000001"
        assert session.scalar(select(User.password_hash)) != PASSWORD


def test_register_patient_existing_email(db):
    register_patient()
    success, message = register_patient(username="other")
    assert not success and "Email already exists" in message


def test_register_patient_existing_username(db):
    register_patient()
    success, message = register_patient(email="other@test.local")
    assert not success and "Username already exists" in message


def test_register_doctor_success_and_duplicates(db):
    success, data = register_doctor()
    assert success and data["role"] == "DOCTOR"
    success, message = register_doctor(username="d2")
    assert not success and "Email already exists" in message
    success, message = register_doctor("d2@test.local", "d2")
    assert not success and "License number" in message
    with get_session() as session:        # the failed user was rolled back
        assert len(session.scalars(select(User)).all()) == 1


def test_register_organization_success_and_duplicate(db):
    success, data = register_organization()
    assert success and data["role"] == "ORGANIZATION"
    success, message = register_organization(username="o2")
    assert not success and "Email already exists" in message


def test_login_success(db):
    register_patient()
    success, data = AuthService.login("p1@test.local", PASSWORD)
    assert success and data["role"] == "PATIENT" and data["username"] == "p1"


def test_login_unknown_email(db):
    success, message = AuthService.login("nobody@test.local", PASSWORD)
    assert not success and message == "Account not found."
    assert not AuthService.account_exists("nobody@test.local")


def test_login_invalid_password(db):
    register_patient()
    assert AuthService.account_exists("p1@test.local")
    success, message = AuthService.login("p1@test.local", "wrong")
    assert not success and message == "Invalid email or password."


def test_login_inactive_account(db):
    register_patient()
    with get_session() as session, session.begin():
        session.scalar(select(User)).status = "LOCKED"
    success, message = AuthService.login("p1@test.local", PASSWORD)
    assert not success and "not active" in message


def test_change_password(db):
    _, data = register_patient()
    success, _ = AuthService.change_password(data["user_id"], PASSWORD, "Changed@123")
    assert success
    assert AuthService.login("p1@test.local", "Changed@123")[0]
    assert not AuthService.login("p1@test.local", PASSWORD)[0]


def test_change_password_user_not_found(db):
    assert AuthService.change_password(999, PASSWORD, "Changed@123") == (False, "User not found.")


def test_change_password_wrong_current_password(db):
    _, data = register_patient()
    success, message = AuthService.change_password(data["user_id"], "nope", "Changed@123")
    assert not success and message == "Current password incorrect."
