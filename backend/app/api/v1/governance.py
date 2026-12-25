"""Notifications, consent, caregiver and care-team access, and the patient's access log."""
from datetime import datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import func, select, update

from app.api.common import Email, Input, Page, Text, found, page_params, paged, utc
from app.core.deps import CurrentUser, Db, audit, is_verified, patient_access, require
from app.core.ratelimit import check
from app.core.security import utcnow
from app.models.web import CareLink, PatientDetails, StaffProfile, UserNotice
from app.services import notify
from models.appointment_entities import Consent
from models.doctor import Doctor
from models.document_entities import AuditLog
from models.ehr_entities import Referral
from models.notification import Notification
from models.patient import Patient
from models.repository_entities import Specialty
from models.user import User
from rag.llm_client import LLMClient
from repository.appointment_repository import AppointmentRepository
from repository.consent_repository import ConsentRepository

router = APIRouter(tags=["Notifications and consent"])
Scope = Literal["VIEW", "UPLOAD", "COPILOT"]


class Grant(Input):
    provider_id: int
    days: Annotated[int, Field(ge=1, le=3650)] | None = None


class CaregiverInvite(Input):
    email: Email
    relationship: Text(80)
    scopes: Annotated[list[Scope], Field(min_length=1)]
    # The patient confirms this is their own decision.
    confirm: Literal[True]


class TeamRequest(Input):
    email: Email


class LinkDecision(Input):
    accept: bool


class Preferences(Input):
    allow_external_ai: bool


class ReadList(Input):
    ids: Annotated[list[int], Field(max_length=200)] | None = None


# ---- notifications ----

def _notices(user):
    """(model, id column, condition, columns) for this kind of user."""
    if user.patient_id:
        return Notification, Notification.notification_id, Notification.patient_id == user.patient_id
    if user.provider_id:
        return Notification, Notification.notification_id, Notification.provider_id == user.provider_id
    return UserNotice, UserNotice.notice_id, UserNotice.user_id == user.user_id


@router.get("/notifications")
def notifications(user: CurrentUser, db: Db, page: Annotated[Page, Depends(page_params)],
                  unread: bool = False):
    model, key, mine = _notices(user)
    query = select(model).where(mine).order_by(key.desc())
    if unread:
        query = query.where(model.status == "UNREAD")
    local = model is Notification
    result = paged(db, query, page, lambda r: {
        "id": r[0].notification_id if local else r[0].notice_id,
        "kind": r[0].notification_type if local else r[0].kind, "title": r[0].title,
        "message": r[0].message, "status": r[0].status,
        "created_at": r[0].created_at if local else utc(r[0].created_at)})
    result["unread"] = db.scalar(select(func.count()).select_from(model).where(
        mine, model.status == "UNREAD"))
    return result


@router.post("/notifications/read", status_code=204)
def mark_read(form: ReadList, user: CurrentUser, db: Db):
    model, key, mine = _notices(user)
    query = update(model).where(mine, model.status == "UNREAD").values(status="READ")
    db.execute(query.where(key.in_(form.ids)) if form.ids is not None else query)


# ---- consent ----

@router.get("/consents")
def consents(db: Db, user=require("consent.manage")):
    details = db.get(PatientDetails, user.patient_id)
    now = datetime.now()
    rows = db.execute(
        select(Consent, Doctor, Specialty.specialty_name)
        .join(Doctor, Doctor.provider_id == Consent.provider_id)
        .outerjoin(Specialty, Specialty.specialty_id == Doctor.specialty_id)
        .where(Consent.patient_id == user.patient_id).order_by(Consent.consent_id.desc())).all()
    asked = db.execute(
        select(Doctor, Specialty.specialty_name).distinct()
        .join(Referral, Referral.to_provider_id == Doctor.provider_id)
        .outerjoin(Specialty, Specialty.specialty_id == Doctor.specialty_id)
        .where(Referral.patient_id == user.patient_id,
               Referral.status.in_(("PENDING", "ACCEPTED")))).all()
    active = {c.provider_id for c, _, _ in rows if c.status == "GRANTED"
              and (not c.effective_until or c.effective_until > now)}
    links = db.execute(
        select(CareLink, User, StaffProfile).join(User, User.user_id == CareLink.user_id)
        .outerjoin(StaffProfile, StaffProfile.user_id == CareLink.user_id)
        .where(CareLink.patient_id == user.patient_id).order_by(CareLink.link_id.desc())).all()
    return {
        "doctors": [{"consent_id": c.consent_id, "provider_id": d.provider_id,
                     "doctor": d.full_name(), "specialty": s, "purpose": c.purpose,
                     "status": "EXPIRED" if c.status == "GRANTED" and c.effective_until
                     and c.effective_until <= now else c.status,
                     "granted_on": c.granted_on, "effective_until": c.effective_until}
                    for c, d, s in rows],
        "requested": [{"provider_id": d.provider_id, "doctor": d.full_name(), "specialty": s}
                      for d, s in asked if d.provider_id not in active],
        "people": [{"link_id": link.link_id, "kind": link.kind, "role": account.role,
                    "name": f"{person.first_name} {person.last_name}" if person else account.email,
                    "relationship": link.relationship, "scopes": link.scopes,
                    "status": link.status, "created_at": utc(link.created_at),
                    "asked_by_you": link.requested_by == user.user_id}
                   for link, account, person in links],
        "allow_external_ai": bool(details and details.allow_external_ai),
        "ai_configured": LLMClient.is_configured()}


@router.post("/consents", status_code=201)
def grant(form: Grant, db: Db, user=require("consent.manage")):
    if not is_verified(db, form.provider_id):
        raise HTTPException(404, "Doctor not found.")
    AppointmentRepository._grant_consent(db, user.patient_id, form.provider_id)
    db.flush()
    consent = db.scalar(select(Consent).where(
        Consent.patient_id == user.patient_id, Consent.provider_id == form.provider_id).limit(1))
    consent.effective_until = datetime.now() + timedelta(days=form.days) if form.days else None
    notify.provider(db, form.provider_id, "CONSENT", "Access granted",
                    "A patient gave you access to their record.")
    return {"consent_id": consent.consent_id, "status": "GRANTED"}


@router.post("/consents/{consent_id}/revoke")
def revoke(consent_id: int, db: Db, user=require("consent.manage")):
    """Takes effect on the doctor's next request."""
    if not ConsentRepository.update_consent(
            consent_id, user.patient_id, "REVOKED", user.user_id, None):
        raise HTTPException(404, "Consent not found.")
    return {"status": "REVOKED"}


@router.put("/consents/preferences")
def set_preferences(form: Preferences, db: Db, user=require("consent.manage")):
    details = db.get(PatientDetails, user.patient_id)
    if details is None:
        details = PatientDetails(patient_id=user.patient_id)
        db.add(details)
    old = details.allow_external_ai
    details.allow_external_ai = form.allow_external_ai
    audit(db, user, "CONSENT_CHANGE", user.patient_id, "external_ai", old=str(bool(old)),
          new=str(form.allow_external_ai))
    return form


def _link(db, patient_id, account, kind, **values):
    link = db.scalar(select(CareLink).where(CareLink.patient_id == patient_id,
                                            CareLink.user_id == account.user_id))
    if link and link.status in ("ACTIVE", "PENDING"):
        raise HTTPException(409, "This person already has access or a pending request.")
    if link is None:
        link = CareLink(patient_id=patient_id, user_id=account.user_id)
        db.add(link)
    link.kind, link.created_at, link.decided_at = kind, utcnow(), None
    for name, value in values.items():
        setattr(link, name, value)
    db.flush()
    return link


@router.post("/consents/caregivers", status_code=201)
def add_caregiver(form: CaregiverInvite, db: Db, user=require("consent.manage")):
    check(("invite", user.user_id), 10, 3600)
    account = db.scalar(select(User).where(User.email == form.email, User.role == "CAREGIVER",
                                           User.status == "ACTIVE"))
    if account is None:
        raise HTTPException(404, "No caregiver account uses this email. Ask them to register as a "
                                 "caregiver first.")
    link = _link(db, user.patient_id, account, "CAREGIVER", relationship=form.relationship,
                 scopes=sorted({"VIEW", *form.scopes}), status="ACTIVE",
                 requested_by=user.user_id)
    link.decided_at = utcnow()
    notify.user(db, account.user_id, "CONSENT", "Access granted",
                "A patient gave you access as their caregiver.")
    audit(db, user, "CONSENT_CHANGE", user.patient_id, "care_links", link.link_id,
          new="ACTIVE " + ",".join(link.scopes))
    return {"link_id": link.link_id}


@router.post("/patients/{patient_id}/care-team", status_code=201)
def request_team_access(patient_id: int, form: TeamRequest, user: CurrentUser, db: Db,
                        access=patient_access("consultation.manage")):
    """A doctor proposes a nurse or coordinator; the patient decides."""
    account = db.scalar(select(User).where(
        User.email == form.email, User.role.in_(("NURSE", "CARE_COORDINATOR")),
        User.status == "ACTIVE"))
    if account is None:
        raise HTTPException(404, "No nurse or care coordinator uses this email.")
    link = _link(db, patient_id, account, "CARE_TEAM", relationship=None, scopes=[],
                 status="PENDING", requested_by=user.user_id)
    notify.patient(db, patient_id, "CONSENT", "Access request",
                   "Your doctor asks to add someone to your care team. Answer under Consent.")
    audit(db, user, "CARE_TEAM_REQUEST", patient_id, "care_links", link.link_id)
    return {"link_id": link.link_id, "status": "PENDING"}


@router.post("/consents/people/{link_id}/decision")
def decide_link(link_id: int, form: LinkDecision, db: Db, user=require("consent.manage")):
    link = found(db.scalar(select(CareLink).where(
        CareLink.link_id == link_id, CareLink.patient_id == user.patient_id,
        CareLink.status == "PENDING")), "Request")
    link.status, link.decided_at = "ACTIVE" if form.accept else "DECLINED", utcnow()
    notify.user(db, link.user_id, "CONSENT", "Access " + link.status.lower(),
                "A patient answered a request for access to their record.")
    audit(db, user, "CONSENT_CHANGE", user.patient_id, "care_links", link_id,
          old="PENDING", new=link.status)
    return {"status": link.status}


@router.post("/consents/people/{link_id}/revoke")
def revoke_link(link_id: int, db: Db, user=require("consent.manage")):
    link = found(db.scalar(select(CareLink).where(
        CareLink.link_id == link_id, CareLink.patient_id == user.patient_id,
        CareLink.status == "ACTIVE")), "Access")
    link.status, link.decided_at = "REVOKED", utcnow()
    audit(db, user, "CONSENT_CHANGE", user.patient_id, "care_links", link_id,
          old="ACTIVE", new="REVOKED")
    return {"status": "REVOKED"}


@router.get("/access-log")
def access_log(db: Db, page: Annotated[Page, Depends(page_params)], user=require("consent.manage")):
    """Who opened this patient's record, and every refused attempt."""
    query = (select(AuditLog, User, Doctor, StaffProfile)
             .outerjoin(User, User.user_id == AuditLog.user_id)
             .outerjoin(Doctor, Doctor.user_id == AuditLog.user_id)
             .outerjoin(StaffProfile, StaffProfile.user_id == AuditLog.user_id)
             .where(AuditLog.patient_id == user.patient_id).order_by(AuditLog.audit_id.desc()))

    def convert(r):
        person = r.Doctor or r.StaffProfile
        name = ("You" if r.User and r.User.user_id == user.user_id
                else r.Doctor.full_name() if r.Doctor
                else f"{person.first_name} {person.last_name}" if person else "Another account")
        return {"at": utc(r.AuditLog.performed_at), "who": name,
                "role": r.User.role if r.User else None, "action": r.AuditLog.action}
    return paged(db, query, page, convert)
