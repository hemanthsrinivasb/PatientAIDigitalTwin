"""Registration, login, sessions and two-step verification."""
import time
from datetime import date, timedelta
from typing import Literal

import pyotp
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from sqlalchemy import select, update

from app.api.common import Email, Input, Password, Phone, Text, utc
from app.core import config, security
from app.core.deps import CurrentUser, Db, audit, audit_now
from app.core.ratelimit import check, clear, limit
from app.models.web import (
    AuthSession, PatientDetails, ProviderVerification, StaffProfile, UserNotice, UserSecurity)
from models.doctor import Doctor
from models.patient import Patient
from models.repository_entities import Specialty
from models.user import User
from repository.auth_repository import AuthRepository

router = APIRouter(prefix="/auth", tags=["Authentication"])
COOKIE = "refresh_token"
WRONG = "The email or password is incorrect."
MAX_FAILURES, LOCK_MINUTES, GRACE_SECONDS = 5, 15, 20
BloodGroup = Literal["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]


class Account(Input):
    email: Email
    password: Password
    first_name: Text(80)
    last_name: Text(80)
    phone: Phone = None


class PatientAccount(Account):
    date_of_birth: date
    gender: Literal["MALE", "FEMALE", "OTHER"]
    blood_group: BloodGroup | None = None
    allergies: Text(1000, 0) | None = None
    medical_history: Text(4000, 0) | None = None
    marital_status: Text(40, 0) | None = None
    emergency_contact_name: Text(120, 0) | None = None
    emergency_contact_phone: Phone = None


class DoctorAccount(Account):
    specialty_id: int
    license_number: Text(60, 4)
    years_of_experience: int | None = None


class Login(Input):
    email: Email
    password: Text(200)


class MfaLogin(Input):
    challenge: str
    code: Text(10)


class Code(Input):
    code: Text(10)


class PasswordAndCode(Input):
    password: Text(200)


class PasswordChange(Input):
    current_password: Text(200)
    new_password: Password


def create_user(db, account, role):
    """Email is also the username. ValueError when it is taken."""
    if db.scalar(select(User.user_id).where(User.email == account.email)):
        raise HTTPException(409, "This email cannot be used to register.")
    user = User(username=account.email, email=account.email, role=role, status="ACTIVE",
                password_hash=security.hash_password(account.password))
    db.add(user)
    db.flush()
    return user


def create_patient(db, account):
    if account.date_of_birth > date.today() or account.date_of_birth.year < 1900:
        raise HTTPException(422, "Enter a valid date of birth.")
    user = create_user(db, account, "PATIENT")
    patient = Patient(user_id=user.user_id, mrn=AuthRepository._next_mrn(db), **account.model_dump(
        exclude={"email", "password", "date_of_birth"}))
    db.add(patient)
    db.flush()
    db.add(PatientDetails(patient_id=patient.patient_id, date_of_birth=account.date_of_birth))
    return patient


def create_doctor(db, account):
    if db.get(Specialty, account.specialty_id) is None:
        raise HTTPException(422, "Choose a specialty from the list.")
    if db.scalar(select(Doctor.provider_id).where(Doctor.license_number == account.license_number)):
        raise HTTPException(409, "This licence number is already registered.")
    user = create_user(db, account, "DOCTOR")
    doctor = Doctor(user_id=user.user_id, **account.model_dump(exclude={"email", "password"}))
    db.add(doctor)
    db.flush()
    db.add(ProviderVerification(provider_id=doctor.provider_id))
    for admin_id in db.scalars(select(User.user_id).where(User.role == "ADMIN",
                                                          User.status == "ACTIVE")):
        db.add(UserNotice(user_id=admin_id, kind="VERIFICATION", title="Doctor to verify",
                          message=f"{doctor.full_name()} was added and needs licence verification."))
    return doctor


def _set_cookie(response, token, days=config.SESSION_DAYS):
    response.set_cookie(COOKIE, token, max_age=days * 86400, httponly=True, samesite="strict",
                        secure=config.PRODUCTION, path="/api/v1/auth")


def _tokens(user, session_id):
    return {"access_token": security.make_token(
        "access", user.user_id, config.ACCESS_MINUTES, sid=session_id),
        "token_type": "bearer", "expires_in": config.ACCESS_MINUTES * 60, "role": user.role}


def _open_session(db, user, request, response):
    token = security.new_refresh_token()
    session = AuthSession(
        user_id=user.user_id, refresh_hash=security.token_hash(token),
        expires_at=security.utcnow() + timedelta(days=config.SESSION_DAYS),
        ip_address=request.client.host if request.client else None,
        user_agent=(request.headers.get("user-agent") or "")[:200])
    db.add(session)
    user.last_login_at = security.utcnow()
    db.flush()
    _set_cookie(response, token)
    return _tokens(user, session.session_id)


class _Visitor:
    """Stands in for a signed-in user in the audit log."""

    def __init__(self, user_id, request):
        self.user_id, self.ip = user_id, request.client.host if request.client else None


def _record_failure(user_id, request):
    """In its own transaction, because the request itself ends in an error."""
    from database import SessionLocal
    with SessionLocal() as db, db.begin():
        state = db.scalar(select(UserSecurity).where(UserSecurity.user_id == user_id)
                          .with_for_update())
        if state is None:
            state = UserSecurity(user_id=user_id, failed_attempts=0)
            db.add(state)
        state.failed_attempts += 1
        if state.failed_attempts >= MAX_FAILURES:
            state.failed_attempts = 0
            state.locked_until = security.utcnow() + timedelta(minutes=LOCK_MINUTES)
        audit(db, _Visitor(user_id, request), "LOGIN_FAILED")


@router.post("/register/patient", status_code=201,
             dependencies=[Depends(limit("register", 10, 3600))])
def register_patient(account: PatientAccount, request: Request, response: Response, db: Db):
    patient = create_patient(db, account)
    user = db.get(User, patient.user_id)
    audit(db, _Visitor(user.user_id, request), "REGISTER", patient_id=patient.patient_id)
    return _open_session(db, user, request, response)


@router.post("/register/caregiver", status_code=201,
             dependencies=[Depends(limit("register", 10, 3600))])
def register_caregiver(account: Account, request: Request, response: Response, db: Db):
    """Sees nothing until a patient gives this account access."""
    user = create_user(db, account, "CAREGIVER")
    db.add(StaffProfile(user_id=user.user_id, first_name=account.first_name,
                        last_name=account.last_name, phone=account.phone))
    audit(db, _Visitor(user.user_id, request), "REGISTER")
    return _open_session(db, user, request, response)


@router.post("/login", dependencies=[Depends(limit("login", 100, 300))])
def login(form: Login, request: Request, response: Response, db: Db):
    check(("login-email", form.email), 10, 900)
    user = db.scalar(select(User).where(User.email == form.email))
    if user is None:
        security.verify_password(form.password, security.DUMMY_HASH)
        raise HTTPException(401, WRONG)
    state = db.get(UserSecurity, user.user_id)
    if state and state.locked_until and state.locked_until > security.utcnow():
        security.verify_password(form.password, security.DUMMY_HASH)
        raise HTTPException(401, WRONG)
    matches, rehash = security.verify_password(form.password, user.password_hash)
    if not matches:
        _record_failure(user.user_id, request)
        raise HTTPException(401, WRONG)
    clear(("login-email", form.email))  # only failures count
    if user.status != "ACTIVE" or user.role == "ORGANIZATION":
        raise HTTPException(403, "This account is not active. Contact an administrator.")
    if rehash:
        user.password_hash = security.hash_password(form.password)
    if state and state.mfa_enabled:
        return {"mfa_required": True,
                "challenge": security.make_token("mfa", user.user_id, 5)}
    if state:
        state.failed_attempts, state.locked_until = 0, None
    audit(db, _Visitor(user.user_id, request), "LOGIN")
    return _open_session(db, user, request, response)


def _check_code(state, code):
    """Accept each 30-second code once."""
    totp = pyotp.TOTP(security.decrypt_field(state.mfa_secret))
    now = int(time.time()) // 30
    for step in (now, now - 1, now + 1):
        if totp.verify(code.replace(" ", ""), for_time=step * 30) and step > (state.mfa_last_step or 0):
            state.mfa_last_step = step
            return True
    return False


@router.post("/login/verify", dependencies=[Depends(limit("mfa", 10, 300))])
def login_verify(form: MfaLogin, request: Request, response: Response, db: Db):
    claims = security.read_token(form.challenge, "mfa")
    if claims is None:
        raise HTTPException(401, "This sign-in has expired. Start again.")
    user_id = int(claims["sub"])
    check(("mfa-user", user_id), 5, 300)
    user, state = db.get(User, user_id), db.get(UserSecurity, user_id)
    if user.status != "ACTIVE" or not state.mfa_enabled or not _check_code(state, form.code):
        audit_now(_Visitor(user_id, request), "LOGIN_FAILED", entity="mfa")
        raise HTTPException(401, "The code is incorrect.")
    state.failed_attempts, state.locked_until = 0, None
    audit(db, _Visitor(user_id, request), "LOGIN", entity="mfa")
    return _open_session(db, user, request, response)


@router.post("/refresh", dependencies=[Depends(limit("refresh", 120, 60))])
def refresh(request: Request, response: Response, db: Db,
            refresh_token: str | None = Cookie(default=None)):
    """Swap the cookie for a new one. Re-using an old cookie ends the session."""
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") != config.FRONTEND_ORIGIN:
        raise HTTPException(403, "Request from an unknown website.")
    if not refresh_token:
        raise HTTPException(401, "Sign in to continue.")
    digest, now = security.token_hash(refresh_token), security.utcnow()
    session = db.scalar(select(AuthSession).where(
        (AuthSession.refresh_hash == digest) | (AuthSession.previous_hash == digest))
        .with_for_update())
    user = db.get(User, session.user_id) if session else None
    if (session is None or session.revoked_at or session.expires_at < now
            or user.status != "ACTIVE"):
        response.delete_cookie(COOKIE, path="/api/v1/auth")
        raise HTTPException(401, "Your session has ended. Sign in again.")
    if session.previous_hash == digest:
        if (now - session.rotated_at).total_seconds() > GRACE_SECONDS:
            from database import SessionLocal
            session_id = session.session_id
            db.rollback()
            with SessionLocal() as other, other.begin():
                other.get(AuthSession, session_id).revoked_at = now
                audit(other, _Visitor(user.user_id, request), "SESSION_REUSE_BLOCKED")
            raise HTTPException(401, "Your session has ended. Sign in again.")
        # Two tabs refreshed together: the newer cookie is already set.
        return _tokens(user, session.session_id)
    token = security.new_refresh_token()
    session.previous_hash, session.refresh_hash = digest, security.token_hash(token)
    session.rotated_at = session.last_used_at = now
    _set_cookie(response, token)
    return _tokens(user, session.session_id)


@router.post("/logout", status_code=204)
def logout(user: CurrentUser, response: Response, db: Db):
    db.get(AuthSession, user.session_id).revoked_at = security.utcnow()
    audit(db, user, "LOGOUT")
    response.delete_cookie(COOKIE, path="/api/v1/auth")


@router.get("/me")
def me(user: CurrentUser, db: Db):
    state = db.get(UserSecurity, user.user_id)
    person = (db.get(Patient, user.patient_id) if user.patient_id
              else db.get(Doctor, user.provider_id) if user.provider_id
              else db.get(StaffProfile, user.user_id))
    specialty = (db.scalar(select(Specialty.specialty_name).where(
        Specialty.specialty_id == person.specialty_id)) if user.provider_id else None)
    return {"user_id": user.user_id, "email": user.email, "role": user.role,
            "first_name": person.first_name if person else user.username,
            "last_name": person.last_name if person else "", "patient_id": user.patient_id,
            "provider_id": user.provider_id, "specialty": specialty, "verified": user.verified,
            "permissions": sorted(user.permissions),
            "mfa_enabled": bool(state and state.mfa_enabled)}


@router.post("/password", status_code=204)
def change_password(form: PasswordChange, user: CurrentUser, db: Db):
    account = db.get(User, user.user_id)
    check(("password", user.user_id), 5, 900)
    if not security.verify_password(form.current_password, account.password_hash)[0]:
        raise HTTPException(400, "The current password is incorrect.")
    account.password_hash = security.hash_password(form.new_password)
    db.execute(update(AuthSession).where(
        AuthSession.user_id == user.user_id, AuthSession.session_id != user.session_id,
        AuthSession.revoked_at.is_(None)).values(revoked_at=security.utcnow()))
    audit(db, user, "PASSWORD_CHANGE")


@router.get("/sessions")
def sessions(user: CurrentUser, db: Db):
    rows = db.scalars(select(AuthSession).where(
        AuthSession.user_id == user.user_id, AuthSession.revoked_at.is_(None),
        AuthSession.expires_at > security.utcnow()).order_by(AuthSession.last_used_at.desc()))
    return [{"session_id": s.session_id, "current": s.session_id == user.session_id,
             "device": s.user_agent, "ip_address": s.ip_address,
             "created_at": utc(s.created_at), "last_used_at": utc(s.last_used_at)} for s in rows]


@router.delete("/sessions/{session_id}", status_code=204)
def end_session(session_id: int, user: CurrentUser, db: Db):
    session = db.get(AuthSession, session_id)
    if session is None or session.user_id != user.user_id:
        raise HTTPException(404, "Session not found.")
    session.revoked_at = security.utcnow()
    audit(db, user, "SESSION_ENDED")


@router.post("/mfa/setup")
def mfa_setup(user: CurrentUser, db: Db):
    state = db.get(UserSecurity, user.user_id) or UserSecurity(user_id=user.user_id)
    if state.mfa_enabled:
        raise HTTPException(409, "Two-step verification is already on.")
    secret = pyotp.random_base32()
    state.mfa_secret = security.encrypt_field(secret)
    db.add(state)
    return {"secret": secret, "uri": pyotp.TOTP(secret).provisioning_uri(
        name=user.email, issuer_name="Meridian")}


@router.post("/mfa/enable", status_code=204)
def mfa_enable(form: Code, user: CurrentUser, db: Db):
    check(("mfa-user", user.user_id), 5, 300)
    state = db.get(UserSecurity, user.user_id)
    if state is None or not state.mfa_secret or not _check_code(state, form.code):
        raise HTTPException(400, "The code is incorrect.")
    state.mfa_enabled = True
    audit(db, user, "MFA_ENABLED")


@router.post("/mfa/disable", status_code=204)
def mfa_disable(form: PasswordAndCode, user: CurrentUser, db: Db):
    check(("password", user.user_id), 5, 900)
    if not security.verify_password(form.password, db.get(User, user.user_id).password_hash)[0]:
        raise HTTPException(400, "The password is incorrect.")
    state = db.get(UserSecurity, user.user_id)
    if state:
        state.mfa_enabled, state.mfa_secret = False, None
    audit(db, user, "MFA_DISABLED")
