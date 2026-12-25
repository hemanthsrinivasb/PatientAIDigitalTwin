"""Insert demo accounts: 5 patients and 5 doctors.

Run:  python seed_data.py

Logins: patient1@gmail.com .. patient5@gmail.com
        doctor1@gmail.com  .. doctor5@gmail.com
Password for all of them: Password@123

All data is made up. Safe to run again: existing emails are skipped and
never modified. For local development only.
"""
import sys

from sqlalchemy import select, text

from database import get_session, initialize_system
from models.user import User
from repository.auth_repository import AuthRepository
from services.auth_service import AuthService

PASSWORD = "Password@123"

# first, last, gender, blood group, marital status, allergies, medical history
PATIENTS = [
    ("Aarav", "Sharma", "MALE", "O+", "Single", "None known", "No major illness"),
    ("Diya", "Reddy", "FEMALE", "A+", "Married", "Penicillin", "Asthma"),
    ("Rohan", "Verma", "MALE", "B+", "Married", "Dust", "Hypertension"),
    ("Ananya", "Iyer", "FEMALE", "AB+", "Single", "Peanuts", "Migraine"),
    ("Kabir", "Khan", "MALE", "O-", "Married", "None known", "Type 2 diabetes"),
]

# first, last, specialty, department, years of experience
DOCTORS = [
    ("Meera", "Nair", "PHYSICIAN", "General Medicine", 8),
    ("Arjun", "Rao", "CARDIOLOGIST", "Cardiology", 12),
    ("Sneha", "Gupta", "DERMATOLOGIST", "Dermatology", 6),
    ("Vikram", "Singh", "NEUROLOGIST", "Neurology", 15),
    ("Priya", "Menon", "ORTHOPEDIC SURGEON", "Orthopedics", 10),
]


def account(email):
    """Return (email exists, free username for a new account)."""
    name = email.split("@")[0]
    with get_session() as session:
        exists = session.scalar(select(User.user_id).where(User.email == email)) is not None
        taken = session.scalar(select(User.user_id).where(User.username == name)) is not None
    return exists, email if taken else name


def lookup_id(table, id_column, name_column, value):
    """Id of a specialty or department. Arguments other than value are constants."""
    with get_session() as session:
        row_id = session.execute(
            text(f"SELECT {id_column} FROM {table} WHERE {name_column} = :value"),
            {"value": value},
        ).scalar()
    if row_id is None:
        raise ValueError(f"'{value}' is missing from the {table} table.")
    return row_id


def add_patient(number, username, email):
    first, last, gender, blood_group, marital, allergies, history = PATIENTS[number - 1]
    return AuthService.register_patient(
        username, email, PASSWORD,
        None,  # MRN is generated
        first, last, f"900000000{number}", allergies, history, marital,
        f"{last} Family Contact", f"910000000{number}", gender, blood_group,
    )


def add_doctor(number, username, email):
    first, last, specialty, department, years = DOCTORS[number - 1]
    return AuthService.register_doctor(
        username, email, PASSWORD, first, last,
        lookup_id("specialties", "specialty_id", "specialty_name", specialty),
        f"SEED-LIC-{number:03d}",
        lookup_id("departments", "department_id", "department_name", department),
        f"920000000{number}", years,
    )


def seed(role, count, add):
    failures = 0
    for number in range(1, count + 1):
        email = f"{role}{number}@gmail.com"
        exists, username = account(email)
        if exists:
            _, stored_hash = AuthRepository.get_login_credentials(email)[:2]
            note = ("password is already " + PASSWORD
                    if AuthService.verify_password(PASSWORD, stored_hash)
                    else "it has a DIFFERENT password, left unchanged")
            print(f"  SKIPPED  {email}: already exists, {note}")
            continue
        ok, result = add(number, username, email)
        if ok:
            print(f"  ADDED    {email}")
        else:
            failures += 1
            print(f"  FAILED   {email}: {result}")
    return failures


def main():
    initialize_system()  # creates the database from schema.sql if it is missing

    print("\nPatients")
    failures = seed("patient", len(PATIENTS), add_patient)
    print("\nDoctors")
    failures += seed("doctor", len(DOCTORS), add_doctor)

    print(f"\nDone. New accounts use the password {PASSWORD}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
