"""Symptom analysis, specialist suggestions and referrals."""
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import Field, StringConstraints
from sqlalchemy import or_, select

from app.agents import symptoms as symptom_agent
from app.api.common import Input, Text, found, utc
from app.core.deps import (
    CurrentUser, Db, audit, authorize_patient, is_verified, patient_access, require,
    visible_patients)
from app.core.security import utcnow
from app.models.web import ReferralDetails, ReferralEvent, SymptomAnalysis
from app.services import notify, twin
from models.doctor import Doctor
from models.ehr_entities import Referral
from models.repository_entities import Specialty
from models.specialist_recommendation import SpecialistRecommendation
from models.user import User
from services.access_control import consent_given

router = APIRouter(tags=["Specialists and referrals"])


class Spot(Input):
    """A place the patient marked. bone and at put the mark back on the 3D figure."""
    region: Literal[tuple(symptom_agent.PLACES)]
    side: Literal["LEFT", "RIGHT"] | None = None
    severity: Literal["MILD", "MODERATE", "SEVERE"] = "MODERATE"
    bone: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.-]{1,40}$")] | None = None
    at: Annotated[list[Annotated[float, Field(ge=-3, le=3, allow_inf_nan=False)]],
                  Field(min_length=3, max_length=3)] | None = None


class SymptomInput(Input):
    symptoms: Text(2000, 0) = ""
    places: Annotated[list[Spot], Field(max_length=10)] = []


class ReferralInput(Input):
    specialty_id: int
    to_provider_id: int | None = None
    reason: Text(2000)
    priority: Literal["LOW", "MEDIUM", "HIGH", "URGENT"] = "MEDIUM"
    clinical_summary: Text(5000, 0) | None = None


class ReferralUpdate(Input):
    status: Literal["ACCEPTED", "COMPLETED", "REJECTED"] | None = None
    to_provider_id: int | None = None
    note: Text(2000, 0) | None = None


@router.post("/patients/{patient_id}/symptom-analysis", status_code=201)
def analyze(patient_id: int, form: SymptomInput, user: CurrentUser, db: Db,
            access=patient_access("symptoms.analyze")):
    if len(form.symptoms) < 5 and not form.places:
        raise HTTPException(422, "Describe the symptoms or mark where they are.")
    spots = [p.model_dump() for p in form.places]
    who = twin.profile(db, patient_id)
    record = twin.build(db, patient_id)
    history = [(who["medical_history"], "patient profile")] if who["medical_history"] else []
    history += [(d["name"], d["source"]["label"]) for d in record["diagnoses"]]
    result = symptom_agent.analyze(form.symptoms, who["age"], history, spots)
    result["places"] = [{**p, "name": symptom_agent.place_name(p)} for p in spots]
    ids = dict(db.execute(select(Specialty.specialty_name, Specialty.specialty_id)).all())
    for option in result["recommendations"]:
        option["specialty_id"] = ids.get(option["specialty"])
        if option["specialty_id"]:
            db.add(SpecialistRecommendation(
                patient_id=patient_id, specialty_id=option["specialty_id"],
                confidence_score=option["match"], rationale=option["rationale"],
                generated_at=utcnow()))
    analysis = SymptomAnalysis(patient_id=patient_id, requested_by=user.user_id,
                               symptoms=form.symptoms, result=result)
    db.add(analysis)
    db.flush()
    audit(db, user, "SYMPTOM_ANALYSIS", patient_id, "symptom_analyses", analysis.analysis_id)
    return {"analysis_id": analysis.analysis_id, **result}


@router.get("/patients/{patient_id}/symptom-analysis")
def past_analyses(patient_id: int, user: CurrentUser, db: Db,
                  access=patient_access("symptoms.analyze")):
    return [{"analysis_id": a.analysis_id, "symptoms": a.symptoms,
             "created_at": utc(a.created_at), **a.result}
            for a in db.scalars(select(SymptomAnalysis).where(
                SymptomAnalysis.patient_id == patient_id)
                .order_by(SymptomAnalysis.analysis_id.desc()).limit(20))]


@router.get("/referrals")
def list_referrals(user: CurrentUser, db: Db, status: str | None = None,
                   patient_id: int | None = None):
    if user.role == "DOCTOR":
        if not user.verified:
            return []
        mine = or_(Referral.from_provider_id == user.provider_id,
                   Referral.to_provider_id == user.provider_id)
    elif user.role == "ADMIN":
        raise HTTPException(403, "Your role does not allow this action.")
    else:
        from models.patient import Patient
        mine = Referral.patient_id.in_(select(Patient.patient_id).where(visible_patients(user)))
    conditions = [mine]
    if status:
        conditions.append(Referral.status.in_(status.upper().split(",")))
    if patient_id:
        conditions.append(Referral.patient_id == patient_id)
    items = twin.referrals(db, *conditions)
    events = {}
    for event, name in db.execute(
            select(ReferralEvent, User.username).join(User, User.user_id == ReferralEvent.user_id)
            .where(ReferralEvent.referral_id.in_([i["referral_id"] for i in items]))
            .order_by(ReferralEvent.event_id)):
        events.setdefault(event.referral_id, []).append(
            {"status": event.status, "note": event.note, "by": name, "at": utc(event.created_at)})
    for item in items:
        item["events"] = events.get(item["referral_id"], [])
        item["direction"] = ("INCOMING" if user.provider_id
                             and item["to_provider_id"] == user.provider_id else "OUTGOING")
        item["consent"] = bool(item["to_provider_id"] and db.scalar(
            select(consent_given(item["patient_id"], item["to_provider_id"]))))
    return items


def _check_target(db, provider_id, specialty_id, sender_id):
    doctor = db.get(Doctor, provider_id)
    if doctor is None or not is_verified(db, provider_id) or doctor.specialty_id != specialty_id:
        raise HTTPException(422, "Choose a verified doctor of the selected specialty.")
    if provider_id == sender_id:
        raise HTTPException(422, "You cannot refer a patient to yourself.")


@router.post("/patients/{patient_id}/referrals", status_code=201)
def create_referral(patient_id: int, form: ReferralInput, user: CurrentUser, db: Db,
                    access=patient_access("referral.create")):
    specialty = found(db.get(Specialty, form.specialty_id), "Specialty")
    if form.to_provider_id:
        _check_target(db, form.to_provider_id, form.specialty_id, user.provider_id)
    referral = Referral(patient_id=patient_id, from_provider_id=user.provider_id,
                        to_provider_id=form.to_provider_id, referral_reason=form.reason,
                        priority=form.priority, status="PENDING", created_at=utcnow())
    db.add(referral)
    db.flush()
    db.add(ReferralDetails(referral_id=referral.referral_id, specialty_id=form.specialty_id,
                           clinical_summary=form.clinical_summary))
    db.add(ReferralEvent(referral_id=referral.referral_id, status="PENDING", user_id=user.user_id))
    notify.patient(db, patient_id, "REFERRAL", "New referral",
                   f"You were referred to a {specialty.specialty_name.lower()}. To share your "
                   "record with the specialist, allow access under Referrals.")
    if form.to_provider_id:
        notify.provider(db, form.to_provider_id, "REFERRAL", "New referral received",
                        f"A {form.priority.lower()} priority referral is waiting for your answer.")
    audit(db, user, "REFERRAL_CREATED", patient_id, "referrals", referral.referral_id)
    return {"referral_id": referral.referral_id}


@router.patch("/referrals/{referral_id}")
def update_referral(referral_id: int, form: ReferralUpdate, db: Db,
                    user=require("referral.manage")):
    """The receiving doctor answers; the sender or coordinator may assign a doctor or withdraw."""
    referral = found(db.scalar(select(Referral).where(
        Referral.referral_id == referral_id).with_for_update()), "Referral")
    receiving = user.provider_id and referral.to_provider_id == user.provider_id
    sending = user.provider_id and referral.from_provider_id == user.provider_id
    if not receiving and not sending:
        if user.role != "CARE_COORDINATOR":
            raise HTTPException(404, "Referral not found.")
        authorize_patient(db, user, referral.patient_id, "referral.manage")
    old = referral.status
    if form.to_provider_id:
        if receiving or old != "PENDING":
            raise HTTPException(409, "A doctor can be assigned only while the referral is pending.")
        details = db.get(ReferralDetails, referral_id)
        _check_target(db, form.to_provider_id, details.specialty_id, referral.from_provider_id)
        referral.to_provider_id = form.to_provider_id
        notify.provider(db, form.to_provider_id, "REFERRAL", "New referral received",
                        "A referral is waiting for your answer.")
    if form.status:
        allowed = {"PENDING": {"ACCEPTED", "REJECTED"}, "ACCEPTED": {"COMPLETED", "REJECTED"}}
        if form.status not in allowed.get(old, ()):
            raise HTTPException(409, f"A {old.lower()} referral cannot become "
                                     f"{form.status.lower()}.")
        if form.status in ("ACCEPTED", "COMPLETED") and not receiving:
            raise HTTPException(403, "Only the receiving doctor can accept or complete it.")
        referral.status = form.status
        notify.patient(db, referral.patient_id, "REFERRAL", f"Referral {form.status.lower()}",
                       "The status of your referral changed. See it under Referrals.")
        if referral.from_provider_id and not sending:
            notify.provider(db, referral.from_provider_id, "REFERRAL",
                            f"Referral {form.status.lower()}",
                            f"Referral {referral_id} is now {form.status.lower()}.")
    elif not form.to_provider_id and not form.note:
        raise HTTPException(422, "Nothing to change.")
    db.add(ReferralEvent(referral_id=referral_id, status=referral.status, note=form.note or None,
                         user_id=user.user_id))
    audit(db, user, "REFERRAL_UPDATED", referral.patient_id, "referrals", referral_id,
          old=old, new=referral.status)
    return {"status": referral.status}
