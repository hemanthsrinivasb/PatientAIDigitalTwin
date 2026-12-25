"""Administration. No endpoint here returns clinical content."""
import shutil
import time
from datetime import date, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select, text, update

from app.api.common import Input, Page, Phone, Text, found, order, page_params, paged, utc
from app.api.v1.auth import Account, DoctorAccount, create_doctor, create_user
from app.core import config, permissions
from app.core.deps import Db, audit, require, role_permissions
from app.core.security import utcnow
from app.integrations import email, speech
from app.models.web import (
    AiJob, AuthSession, CareLink, EmailMessage, ErrorEvent, PatientDetails, ProviderVerification,
    RolePermission, StaffProfile, UserSecurity)
from app.services import models, notify
from app.workers import jobs
from models.appointment_entities import Consent
from models.doctor import Doctor
from models.document_entities import AuditLog
from models.ehr_entities import Referral
from models.healthcare_document import HealthcareDocument
from models.patient import Patient
from models.repository_entities import Appointment, Laboratory, Specialty
from models.user import User
from rag.llm_client import LLMClient
from utils import config as shared

router = APIRouter(prefix="/admin", tags=["Administration"])


class StaffAccount(Account):
    role: Literal["NURSE", "CARE_COORDINATOR", "PHARMACIST", "ADMIN"]


class UserStatus(Input):
    status: Literal["ACTIVE", "INACTIVE"]


class Verification(Input):
    status: Literal["VERIFIED", "REJECTED"]
    note: Text(1000, 0) | None = None


class PermissionChange(Input):
    role: Literal[permissions.ROLES]
    permission: Literal[tuple(permissions.DESCRIPTIONS)]
    allowed: bool


class LabInput(Input):
    laboratory_name: Text(200)
    license_number: Text(80, 0) | None = None
    contact_person: Text(120, 0) | None = None
    phone: Phone = None
    email: Text(200, 0) | None = None
    address: Text(500, 0) | None = None
    status: Literal["ACTIVE", "INACTIVE"] = "ACTIVE"


class SpecialtyInput(Input):
    name: Text(80)


# ---- users ----

@router.get("/users")
def users(db: Db, page: Annotated[Page, Depends(page_params)], user=require("admin.users"),
          q: Annotated[str | None, Query(max_length=100)] = None, role: str | None = None,
          status: str | None = None, verification: str | None = None, sort: str = "-created_at"):
    first = func.coalesce(Patient.first_name, Doctor.first_name, StaffProfile.first_name)
    last = func.coalesce(Patient.last_name, Doctor.last_name, StaffProfile.last_name)
    query = (select(User, first.label("first"), last.label("last"), Doctor.license_number,
                    Specialty.specialty_name, ProviderVerification, UserSecurity.mfa_enabled)
             .outerjoin(Patient, Patient.user_id == User.user_id)
             .outerjoin(Doctor, Doctor.user_id == User.user_id)
             .outerjoin(Specialty, Specialty.specialty_id == Doctor.specialty_id)
             .outerjoin(ProviderVerification, ProviderVerification.provider_id == Doctor.provider_id)
             .outerjoin(StaffProfile, StaffProfile.user_id == User.user_id)
             .outerjoin(UserSecurity, UserSecurity.user_id == User.user_id)
             .order_by(order(sort, {"created_at": User.created_at, "email": User.email,
                                    "role": User.role, "last_login_at": User.last_login_at}),
                       User.user_id))
    if q:
        query = query.where(or_(User.email.icontains(q, autoescape=True),
                                (first + " " + last).icontains(q, autoescape=True)))
    if role:
        query = query.where(User.role == role)
    if status:
        query = query.where(User.status == status)
    if verification:
        query = query.where(ProviderVerification.status == verification)
    return paged(db, query, page, lambda r: {
        "user_id": r.User.user_id, "email": r.User.email, "role": r.User.role,
        "status": r.User.status, "name": f"{r.first or ''} {r.last or ''}".strip() or r.User.username,
        "created_at": utc(r.User.created_at), "last_login_at": utc(r.User.last_login_at),
        "mfa_enabled": bool(r.mfa_enabled), "license_number": r.license_number,
        "specialty": r.specialty_name, "verification": r.ProviderVerification.status
        if r.ProviderVerification else None})


@router.post("/users", status_code=201)
def create_staff(form: StaffAccount, db: Db, user=require("admin.users")):
    account = create_user(db, form, form.role)
    db.add(StaffProfile(user_id=account.user_id, first_name=form.first_name,
                        last_name=form.last_name, phone=form.phone))
    audit(db, user, "USER_CREATED", entity="users", entity_id=account.user_id, new=form.role)
    return {"user_id": account.user_id}


@router.post("/doctors", status_code=201)
def add_doctor(form: DoctorAccount, db: Db, user=require("admin.users")):
    """Doctors cannot sign up themselves. They see no patients until the licence is verified."""
    doctor = create_doctor(db, form)
    audit(db, user, "USER_CREATED", entity="users", entity_id=doctor.user_id, new="DOCTOR")
    return {"user_id": doctor.user_id, "provider_id": doctor.provider_id}


@router.patch("/users/{user_id}")
def set_status(user_id: int, form: UserStatus, db: Db, user=require("admin.users")):
    if user_id == user.user_id:
        raise HTTPException(409, "You cannot change your own account.")
    account = found(db.get(User, user_id), "User")
    if account.role == "ORGANIZATION":
        raise HTTPException(409, "Organization accounts are retired and stay inactive.")
    old, account.status = account.status, form.status
    if form.status == "INACTIVE":
        db.execute(update(AuthSession).where(AuthSession.user_id == user_id,
                                             AuthSession.revoked_at.is_(None))
                   .values(revoked_at=utcnow()))
    audit(db, user, "USER_STATUS", entity="users", entity_id=user_id, old=old, new=form.status)
    return {"status": form.status}


@router.post("/users/{user_id}/verification")
def verify_doctor(user_id: int, form: Verification, db: Db, user=require("admin.users")):
    doctor = found(db.scalar(select(Doctor).where(Doctor.user_id == user_id)), "Doctor")
    record = db.get(ProviderVerification, doctor.provider_id) or ProviderVerification(
        provider_id=doctor.provider_id, status="PENDING")
    old = record.status
    record.status, record.note = form.status, form.note
    record.decided_by, record.decided_at = user.user_id, utcnow()
    db.add(record)
    notify.provider(db, doctor.provider_id, "VERIFICATION", f"Licence {form.status.lower()}",
                    "You can now see patients." if form.status == "VERIFIED"
                    else "Your licence could not be verified. Contact the administrator.")
    audit(db, user, "DOCTOR_VERIFICATION", entity="providers", entity_id=doctor.provider_id,
          old=old, new=form.status)
    return {"status": form.status}


# ---- roles ----

@router.get("/roles")
def roles(db: Db, user=require("admin.roles")):
    return {"permissions": [{"name": n, "description": d}
                            for n, d in permissions.DESCRIPTIONS.items()],
            "roles": [{"role": role, "available": sorted(permissions.CEILING[role]),
                       "allowed": sorted(role_permissions(db, role)),
                       "locked": sorted(p for r, p in permissions.LOCKED if r == role)}
                      for role in permissions.ROLES]}


@router.put("/roles")
def change_permission(form: PermissionChange, db: Db, user=require("admin.roles")):
    if form.permission not in permissions.CEILING[form.role]:
        raise HTTPException(409, "This role can never hold that permission.")
    if (form.role, form.permission) in permissions.LOCKED and not form.allowed:
        raise HTTPException(409, "This permission cannot be switched off.")
    db.merge(RolePermission(role=form.role, permission=form.permission, allowed=form.allowed))
    audit(db, user, "PERMISSION_CHANGE", entity="role_permissions",
          new=f"{form.role} {form.permission} {'on' if form.allowed else 'off'}")
    return form


# ---- governance ----

@router.get("/audit")
def audit_log(db: Db, page: Annotated[Page, Depends(page_params)], user=require("admin.audit"),
              action: str | None = None, user_id: int | None = None, patient_id: int | None = None,
              q: Annotated[str | None, Query(max_length=100)] = None,
              date_from: date | None = None, date_to: date | None = None):
    query = (select(AuditLog, User.email, User.role)
             .outerjoin(User, User.user_id == AuditLog.user_id).order_by(AuditLog.audit_id.desc()))
    for value, column in ((action, AuditLog.action), (user_id, AuditLog.user_id),
                          (patient_id, AuditLog.patient_id)):
        if value is not None:
            query = query.where(column == value)
    if q:
        query = query.where(User.email.icontains(q, autoescape=True))
    if date_from:
        query = query.where(AuditLog.performed_at >= date_from)
    if date_to:
        query = query.where(AuditLog.performed_at < date_to + timedelta(days=1))
    result = paged(db, query, page, lambda r: {
        "audit_id": r.AuditLog.audit_id, "at": utc(r.AuditLog.performed_at), "email": r.email,
        "role": r.role, "action": r.AuditLog.action, "patient_id": r.AuditLog.patient_id,
        "entity": r.AuditLog.entity_name, "entity_id": r.AuditLog.entity_id,
        "old": r.AuditLog.old_value, "new": r.AuditLog.new_value, "ip": r.AuditLog.ip_address})
    result["actions"] = list(db.scalars(select(AuditLog.action).distinct().order_by(AuditLog.action)))
    return result


@router.get("/consents")
def consent_overview(db: Db, page: Annotated[Page, Depends(page_params)],
                     user=require("admin.audit"), status: str | None = None):
    query = (select(Consent, Patient.mrn, Doctor)
             .join(Patient, Patient.patient_id == Consent.patient_id)
             .outerjoin(Doctor, Doctor.provider_id == Consent.provider_id)
             .order_by(Consent.consent_id.desc()))
    if status:
        query = query.where(Consent.status == status)
    result = paged(db, query, page, lambda r: {
        "consent_id": r.Consent.consent_id, "mrn": r.mrn,
        "doctor": r.Doctor.full_name() if r.Doctor else None, "purpose": r.Consent.purpose,
        "status": r.Consent.status, "granted_on": r.Consent.granted_on,
        "effective_until": r.Consent.effective_until})
    result["counts"] = dict(db.execute(
        select(Consent.status, func.count()).group_by(Consent.status)).all())
    result["people"] = dict(db.execute(
        select(CareLink.status, func.count()).group_by(CareLink.status)).all())
    result["external_ai_allowed"] = db.scalar(select(func.count()).select_from(PatientDetails)
                                              .where(PatientDetails.allow_external_ai))
    return result


# ---- monitoring ----

@router.get("/health")
def health(db: Db, user=require("admin.monitor")):
    started = time.perf_counter()
    version = db.scalar(text("SHOW server_version"))
    disk = shutil.disk_usage(config.PROJECT_ROOT)
    waiting = db.scalar(select(func.count()).select_from(AiJob).where(AiJob.status == "QUEUED"))

    def item(name, state, detail):
        return {"name": name, "state": state, "detail": detail}
    return [
        item("Database", "OK", f"PostgreSQL {version}, "
                               f"{(time.perf_counter() - started) * 1000:.0f} ms"),
        item("Background worker", "OK" if jobs.alive() else "DOWN", f"{waiting} jobs waiting"),
        item("Local models", "OK" if models.ready() else "WARNING",
             "Loaded" if models.ready() else "Still loading, or not available"),
        item("Disk", "OK" if disk.free > 5e9 else "WARNING", f"{disk.free / 1e9:.0f} GB free"),
        item("Language model", "NOT_TESTED" if LLMClient.is_configured() else "NOT_CONFIGURED",
             f"{shared.LLM_MODEL}. Set up, but this check does not contact it"
             if LLMClient.is_configured() else "Answers list matching records only"),
        item("Certificate checks", "WARNING" if config.INSECURE_LLM_TLS else "OK",
             "Switched off for the language model" if config.INSECURE_LLM_TLS else "On"),
        item("Speech to text", "OK" if speech.provider() else "NOT_CONFIGURED",
             "Set up" if speech.provider() else "Doctors type or paste transcripts"),
        item("Email", "OK" if email.configured() else "NOT_CONFIGURED",
             "Set up" if email.configured() else "In-app notifications only")]


@router.get("/jobs")
def job_list(db: Db, page: Annotated[Page, Depends(page_params)], user=require("admin.monitor"),
             status: str | None = None, kind: str | None = None):
    query = select(AiJob).order_by(AiJob.job_id.desc())
    if status:
        query = query.where(AiJob.status == status)
    if kind:
        query = query.where(AiJob.kind == kind)
    result = paged(db, query, page, lambda r: {
        "job_id": r[0].job_id, "kind": r[0].kind, "status": r[0].status,
        "attempts": r[0].attempts, "error": r[0].error, "result": r[0].result,
        "created_at": utc(r[0].created_at), "finished_at": utc(r[0].finished_at),
        "seconds": (r[0].finished_at - r[0].started_at).total_seconds()
        if r[0].finished_at and r[0].started_at else None})
    result["counts"] = dict(db.execute(
        select(AiJob.status, func.count()).group_by(AiJob.status)).all())
    return result


@router.post("/jobs/{job_id}/retry", status_code=202)
def retry_job(job_id: int, db: Db, user=require("admin.monitor")):
    job = found(db.get(AiJob, job_id), "Job")
    if job.status != "FAILED" or job.kind not in jobs.HANDLERS:
        raise HTTPException(409, "Only failed document and voice jobs can be retried.")
    job.status, job.attempts, job.run_after = "QUEUED", 0, utcnow()
    audit(db, user, "JOB_RETRY", entity="ai_jobs", entity_id=job_id)
    db.commit()
    jobs.wake.set()
    return {"status": "QUEUED"}


@router.get("/errors")
def errors(db: Db, page: Annotated[Page, Depends(page_params)], user=require("admin.monitor")):
    return paged(db, select(ErrorEvent).order_by(ErrorEvent.error_id.desc()), page, lambda r: {
        "error_id": r[0].error_id, "request_id": r[0].request_id, "method": r[0].method,
        "route": r[0].route, "type": r[0].error_type, "at": utc(r[0].created_at)})


@router.get("/analytics")
def analytics(db: Db, user=require("admin.monitor"),
              days: Annotated[int, Query(ge=7, le=180)] = 30):
    """Counts only."""
    since = datetime.combine(date.today() - timedelta(days=days - 1), datetime.min.time())

    def total(model, *where):
        return db.scalar(select(func.count()).select_from(model).where(*where))

    def grouped(column, *where):
        return {k or "NONE": n for k, n in db.execute(
            select(column, func.count()).where(*where).group_by(column))}

    def daily(column, *where):
        day = func.date(column)
        counts = {k: n for k, n in db.execute(
            select(day, func.count()).where(column >= since, *where).group_by(day))}
        return [counts.get(since.date() + timedelta(days=i), 0) for i in range(days)]

    seconds = func.extract("epoch", AiJob.finished_at - AiJob.started_at)
    return {
        "totals": {"patients": total(Patient), "doctors": total(Doctor),
                   "documents": total(HealthcareDocument, HealthcareDocument.status == "ACTIVE"),
                   "active_sessions": total(AuthSession, AuthSession.revoked_at.is_(None),
                                            AuthSession.expires_at > utcnow()),
                   "pending_verifications": total(ProviderVerification,
                                                  ProviderVerification.status == "PENDING"),
                   "errors": total(ErrorEvent, ErrorEvent.created_at >= since),
                   "denied": total(AuditLog, AuditLog.action == "ACCESS_DENIED",
                                   AuditLog.performed_at >= since)},
        "users_by_role": grouped(User.role), "appointments": grouped(Appointment.status),
        "referrals": grouped(Referral.status), "email": grouped(EmailMessage.status),
        "days": [(since.date() + timedelta(days=i)).isoformat() for i in range(days)],
        "daily": {"logins": daily(AuditLog.performed_at, AuditLog.action == "LOGIN"),
                  "documents": daily(HealthcareDocument.uploaded_at),
                  "copilot": daily(AuditLog.performed_at, AuditLog.action == "ASK_ASSISTANT")},
        "ai": [{"kind": kind, "runs": runs, "failed": failed,
                "average_seconds": round(float(average or 0), 1)}
               for kind, runs, failed, average in db.execute(
                   select(AiJob.kind, func.count(),
                          func.count().filter(AiJob.status == "FAILED"), func.avg(seconds))
                   .where(AiJob.created_at >= since).group_by(AiJob.kind))]}


# ---- directory (from the retired organization portal) ----

@router.get("/laboratories")
def laboratories(db: Db, user=require("admin.directory")):
    return [{c: getattr(lab, c) for c in ("laboratory_id", "laboratory_name", "license_number",
                                          "contact_person", "phone", "email", "address", "status")}
            for lab in db.scalars(select(Laboratory).order_by(Laboratory.laboratory_name))]


@router.post("/laboratories", status_code=201)
def add_laboratory(form: LabInput, db: Db, user=require("admin.directory")):
    lab = Laboratory(**form.model_dump())
    db.add(lab)
    db.flush()
    audit(db, user, "LAB_ADDED", entity="laboratories", entity_id=lab.laboratory_id)
    return {"laboratory_id": lab.laboratory_id}


@router.put("/laboratories/{laboratory_id}")
def update_laboratory(laboratory_id: int, form: LabInput, db: Db, user=require("admin.directory")):
    lab = found(db.get(Laboratory, laboratory_id), "Laboratory")
    for name, value in form.model_dump().items():
        setattr(lab, name, value)
    audit(db, user, "LAB_UPDATED", entity="laboratories", entity_id=laboratory_id)
    return {"laboratory_id": laboratory_id}


@router.post("/specialties", status_code=201)
def add_specialty(form: SpecialtyInput, db: Db, user=require("admin.directory")):
    name = form.name.upper()
    if db.scalar(select(Specialty.specialty_id).where(Specialty.specialty_name == name)):
        raise HTTPException(409, "This specialty already exists.")
    specialty = Specialty(specialty_name=name)
    db.add(specialty)
    db.flush()
    audit(db, user, "SPECIALTY_ADDED", entity="specialties", entity_id=specialty.specialty_id)
    return {"id": specialty.specialty_id}
