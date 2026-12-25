"""Who is calling, what they may do, and which patients they may see."""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core import permissions, security
from app.models.web import AuthSession, CareLink, ProviderVerification, RolePermission
from database import SessionLocal
from models.document_entities import AuditLog
from models.doctor import Doctor
from models.ehr_entities import Referral
from models.patient import Patient
from models.repository_entities import Appointment
from models.user import User
from services.access_control import CARE_STATUSES, AccessContext, consent_given

bearer = HTTPBearer(auto_error=False)


def get_db():
    """One transaction per request: committed on success, rolled back on any error."""
    with SessionLocal() as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise


Db = Annotated[Session, Depends(get_db, scope="function")]


@dataclass(frozen=True)
class Principal:
    user_id: int
    role: str
    username: str
    email: str
    session_id: int
    ip: str | None
    patient_id: int | None = None
    provider_id: int | None = None
    verified: bool = True
    permissions: frozenset = field(default_factory=frozenset)

    @property
    def user_data(self):
        """The session shape the shared services expect."""
        return {"user_id": self.user_id, "role": self.role,
                "username": self.username, "email": self.email}


def role_permissions(db, role):
    allowed = set(permissions.CEILING.get(role, ()))
    for row in db.scalars(select(RolePermission).where(RolePermission.role == role)):
        if not row.allowed:
            allowed.discard(row.permission)
    return frozenset(allowed)


def is_verified(db, provider_id):
    return db.scalar(select(ProviderVerification.status).where(
        ProviderVerification.provider_id == provider_id)) == "VERIFIED"


def current_user(request: Request, db: Db,
                 token: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)] = None):
    claims = security.read_token(token.credentials, "access") if token else None
    if claims is None:
        raise HTTPException(401, "Sign in to continue.", headers={"WWW-Authenticate": "Bearer"})
    row = db.execute(
        select(User, AuthSession)
        .join(AuthSession, AuthSession.user_id == User.user_id)
        .where(User.user_id == int(claims["sub"]), User.status == "ACTIVE",
               AuthSession.session_id == claims["sid"], AuthSession.revoked_at.is_(None),
               AuthSession.expires_at > security.utcnow())).first()
    if row is None or row.User.role not in permissions.ROLES:
        raise HTTPException(401, "Your session has ended. Sign in again.")
    user = row.User
    provider_id = patient_id = None
    verified = True
    if user.role == "DOCTOR":
        provider_id = db.scalar(select(Doctor.provider_id).where(Doctor.user_id == user.user_id))
        verified = is_verified(db, provider_id)
    elif user.role == "PATIENT":
        patient_id = db.scalar(select(Patient.patient_id).where(Patient.user_id == user.user_id))
    return Principal(
        user_id=user.user_id, role=user.role, username=user.username, email=user.email,
        session_id=row.AuthSession.session_id,
        ip=request.client.host if request.client else None,
        patient_id=patient_id, provider_id=provider_id, verified=verified,
        permissions=role_permissions(db, user.role))


CurrentUser = Annotated[Principal, Depends(current_user)]


def require(permission):
    """Dependency: the caller's role holds the permission (and a doctor is verified)."""
    def dependency(user: CurrentUser):
        if not user.verified:
            raise HTTPException(
                403, "Your medical licence is waiting for an administrator to verify it.")
        if permission not in user.permissions:
            raise HTTPException(403, "Your role does not allow this action.")
        return user
    return Depends(dependency)


def audit(db, user, action, patient_id=None, entity=None, entity_id=None, old=None, new=None):
    """Added to the caller's transaction: if it cannot be stored, the action fails too."""
    db.add(AuditLog(user_id=user.user_id if user else None, patient_id=patient_id, action=action,
                    entity_name=entity, entity_id=entity_id, old_value=old, new_value=new,
                    ip_address=user.ip if user else None, performed_at=security.utcnow()))


def audit_now(user, action, **details):
    """Stored at once, for events that must survive the request being refused."""
    with SessionLocal() as session, session.begin():
        audit(session, user, action, **details)


def active_link(patient_column, user_id):
    return select(CareLink).where(
        CareLink.patient_id == patient_column, CareLink.user_id == user_id,
        CareLink.status == "ACTIVE",
        or_(CareLink.expires_at.is_(None), CareLink.expires_at > security.utcnow()))


def has_care_relationship(patient_column, provider_id):
    """SQL condition: an appointment with, or accepted referral to, this doctor."""
    return or_(
        select(Appointment.appointment_id).where(
            Appointment.patient_id == patient_column, Appointment.provider_id == provider_id,
            Appointment.status.in_(CARE_STATUSES)).exists(),
        select(Referral.referral_id).where(
            Referral.patient_id == patient_column, Referral.to_provider_id == provider_id,
            Referral.status.in_(("ACCEPTED", "COMPLETED"))).exists())


def visible_patients(user):
    """Condition limiting a patient query to those this user may open."""
    if user.role == "PATIENT":
        return Patient.patient_id == user.patient_id
    if user.role == "DOCTOR" and user.verified:
        return (consent_given(Patient.patient_id, user.provider_id)
                & has_care_relationship(Patient.patient_id, user.provider_id))
    if user.role in ("NURSE", "CARE_COORDINATOR", "CAREGIVER"):
        return active_link(Patient.patient_id, user.user_id).exists()
    return Patient.patient_id.is_(None)  # nobody, administrators included


def authorize_patient(db, user, patient_id, permission):
    """AccessContext for one patient, or 403. Refusals are audited."""
    allowed = (user.verified and permission in user.permissions
               and db.scalar(select(Patient.patient_id).where(
                   Patient.patient_id == patient_id, visible_patients(user))) is not None)
    if allowed and user.role == "CAREGIVER":
        link = db.scalar(active_link(patient_id, user.user_id))
        granted = set().union(*(permissions.CAREGIVER_SCOPES.get(s, set()) for s in link.scopes))
        allowed = permission in granted
    if not allowed:
        known = db.scalar(select(Patient.patient_id).where(Patient.patient_id == patient_id))
        audit_now(user, "ACCESS_DENIED", patient_id=known, entity=permission)
        raise HTTPException(403, "You do not have access to this patient's records.")
    return AccessContext(user_id=user.user_id, role=user.role, patient_id=patient_id,
                         provider_id=user.provider_id)


def patient_access(permission):
    """Dependency for /patients/{patient_id}/... routes."""
    def dependency(patient_id: int, user: CurrentUser, db: Db):
        return authorize_patient(db, user, patient_id, permission)
    return Depends(dependency)


def now_local():
    """Appointments and consents are stored in local time by the shared code."""
    return datetime.now()
