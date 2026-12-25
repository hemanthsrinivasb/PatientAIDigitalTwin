"""Patient list, digital twin, timeline, corrections and summaries."""
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, or_, select

from app.api.common import Input, Page, Text, found, order, page_params, paged
from app.core.deps import (
    CurrentUser, Db, audit, patient_access, visible_patients)
from app.core.security import utcnow
from app.models.web import ClinicalFact, ConflictResolution, PatientDetails
from app.services import models, notify, twin
from app.workers.jobs import allows_external_ai
from models.appointment_entities import Consent
from models.ehr_entities import CarePlan
from models.patient import Patient
from models.repository_entities import Appointment
from rag.llm_client import LLMClient, external_ai_allowed
from services.health_summary_service import HealthSummaryService
from services.visit_brief_service import VisitBriefService

router = APIRouter(prefix="/patients", tags=["Patients and digital twin"])


class FactInput(Input):
    category: Literal["diagnosis", "medication", "lab", "vital", "allergy", "finding", "history"]
    name: Text(500)
    details: dict[Text(40), Text(500, 0)] = {}
    observed_on: date | None = None


class FactCorrection(Input):
    reason: Text(500)
    name: Text(500) | None = None
    details: dict[Text(40), Text(500, 0)] | None = None
    observed_on: date | None = None
    status: Literal["ACTIVE", "RESOLVED", "ENTERED_IN_ERROR"] = "ACTIVE"


class Resolution(Input):
    resolution: Text(1000)


class CarePlanInput(Input):
    title: Text(200)
    goal: Text(2000)


@router.get("")
def list_patients(user: CurrentUser, db: Db, page: Annotated[Page, Depends(page_params)],
                  q: Annotated[str | None, Query(max_length=80)] = None, sort: str = "last_name"):
    """Only patients this user may open."""
    next_visit = (select(func.min(Appointment.appointment_date)).where(
        Appointment.patient_id == Patient.patient_id, Appointment.status == "APPROVED",
        Appointment.provider_id == user.provider_id,
        Appointment.appointment_date > func.localtimestamp()).scalar_subquery())
    query = (select(Patient, PatientDetails.date_of_birth, next_visit.label("next_visit"))
             .outerjoin(PatientDetails, PatientDetails.patient_id == Patient.patient_id)
             .where(visible_patients(user))
             .order_by(order(sort, {"last_name": Patient.last_name, "mrn": Patient.mrn,
                                    "next_visit": next_visit}), Patient.patient_id))
    if q:
        query = query.where(or_(
            (Patient.first_name + " " + Patient.last_name).icontains(q, autoescape=True),
            Patient.mrn.icontains(q, autoescape=True)))
    return paged(db, query, page, lambda r: {
        "patient_id": r.Patient.patient_id, "mrn": r.Patient.mrn,
        "name": f"{r.Patient.first_name} {r.Patient.last_name}", "gender": r.Patient.gender,
        "blood_group": r.Patient.blood_group, "age": twin.age_on(r.date_of_birth, date.today()),
        "allergies": r.Patient.allergies, "next_visit": r.next_visit})


@router.get("/{patient_id}/twin")
def digital_twin(patient_id: int, user: CurrentUser, db: Db, access=patient_access("twin.read")):
    audit(db, user, "VIEW_TWIN", patient_id=patient_id)
    result = twin.build(db, patient_id)
    result["care_gaps"] = twin.care_gaps(db, patient_id, result)
    return result


@router.get("/{patient_id}/changes")
def changes_since_visit(patient_id: int, user: CurrentUser, db: Db,
                        access=patient_access("twin.read")):
    audit(db, user, "VIEW_CHANGES", patient_id=patient_id)
    return twin.changes(db, patient_id)


@router.get("/{patient_id}/timeline")
def patient_timeline(patient_id: int, user: CurrentUser, db: Db,
                     page: Annotated[Page, Depends(page_params)],
                     type: Annotated[str | None, Query(max_length=40)] = None,
                     access=patient_access("twin.read")):
    if page.offset == 0:
        audit(db, user, "VIEW_TIMELINE", patient_id=patient_id)
    events = twin.timeline(db, patient_id)
    kinds = sorted({e["type"] for e in events})
    if type:
        events = [e for e in events if e["type"] == type]
    return {"items": events[page.offset:page.offset + page.limit], "total": len(events),
            "types": kinds, "limit": page.limit, "offset": page.offset}


@router.post("/{patient_id}/facts", status_code=201)
def add_fact(patient_id: int, form: FactInput, user: CurrentUser, db: Db,
             access=patient_access("twin.correct")):
    fact = ClinicalFact(patient_id=patient_id, source="CLINICIAN", recorded_by=user.user_id,
                        **form.model_dump())
    db.add(fact)
    db.flush()
    audit(db, user, "FACT_ADDED", patient_id, "clinical_facts", fact.fact_id, new=form.category)
    return {"fact_id": fact.fact_id}


@router.post("/{patient_id}/facts/{fact_id}/correct")
def correct_fact(patient_id: int, fact_id: int, form: FactCorrection, user: CurrentUser, db: Db,
                 access=patient_access("twin.correct")):
    """The old value is kept and marked as replaced; nothing is overwritten."""
    fact = found(db.scalar(select(ClinicalFact).where(
        ClinicalFact.fact_id == fact_id, ClinicalFact.patient_id == patient_id,
        ClinicalFact.status == "ACTIVE").with_for_update()), "Active fact")
    fact.correction_reason = form.reason
    new_id = None
    if form.status == "ACTIVE":
        fact.status = "SUPERSEDED"
        replacement = ClinicalFact(
            patient_id=patient_id, category=fact.category, name=form.name or fact.name,
            details=fact.details if form.details is None else form.details,
            observed_on=form.observed_on or fact.observed_on, source="CLINICIAN",
            document_id=fact.document_id, quote=fact.quote, replaces_id=fact.fact_id,
            recorded_by=user.user_id)
        db.add(replacement)
        db.flush()
        new_id = replacement.fact_id
    else:
        fact.status = form.status
    audit(db, user, "FACT_CORRECTED", patient_id, "clinical_facts", fact_id,
          old="ACTIVE", new=fact.status)
    return {"fact_id": new_id or fact_id, "status": form.status}


@router.post("/{patient_id}/conflicts/{key}/resolve", status_code=201)
def resolve_conflict(patient_id: int, key: str, form: Resolution, user: CurrentUser, db: Db,
                     access=patient_access("twin.correct")):
    if key not in {c["key"] for c in twin.build(db, patient_id)["conflicts"]}:
        raise HTTPException(404, "This conflict is already resolved or no longer exists.")
    db.add(ConflictResolution(patient_id=patient_id, conflict_key=key, resolution=form.resolution,
                              resolved_by=user.user_id))
    audit(db, user, "CONFLICT_RESOLVED", patient_id, "conflict_resolutions", new=key)
    return {"status": "RESOLVED"}


@router.post("/{patient_id}/care-plans", status_code=201)
def add_care_plan(patient_id: int, form: CarePlanInput, user: CurrentUser, db: Db,
                  access=patient_access("consultation.manage")):
    plan = CarePlan(patient_id=patient_id, created_by=user.provider_id, status="ACTIVE",
                    created_at=utcnow(), **form.model_dump())
    db.add(plan)
    db.flush()
    notify.patient(db, patient_id, "CARE_PLAN", "New care plan", f"{form.title} was added.")
    audit(db, user, "CARE_PLAN_ADDED", patient_id, "care_plans", plan.care_plan_id)
    return {"care_plan_id": plan.care_plan_id}


@router.get("/{patient_id}/brief")
def consultation_brief(patient_id: int, user: CurrentUser, db: Db,
                       appointment_id: int | None = None,
                       access=patient_access("consultation.manage")):
    """Pre-consultation summary built only from recorded data."""
    reason = None
    if appointment_id:
        reason = db.scalar(select(Appointment.patient_remarks).where(
            Appointment.appointment_id == appointment_id, Appointment.patient_id == patient_id,
            Appointment.provider_id == user.provider_id))
    audit(db, user, "VIEW_BRIEF", patient_id=patient_id)
    record = twin.build(db, patient_id)

    def lines(items, *keys):
        return [{"text": " ".join([i["name"], *(str(i["details"][k]) for k in keys
                                                 if i["details"].get(k))]),
                 "source": i["source"]["label"], "verified": i["verified"]} for i in items]

    changed = twin.changes(db, patient_id, record)
    recent = VisitBriefService.sections(patient_id, reason)[-1][1]
    return {
        "patient": record["profile"], "reason": reason, "changes": changed,
        "symptom_checks": twin.symptom_checks(db, patient_id, changed["since"]),
        "allergies": lines(record["allergies"]),
        "medications": lines([m for m in record["medications"]
                              if m["status"] in ("ACTIVE", "REPORTED")], "dosage", "frequency"),
        "labs": [{"name": s["name"], "unit": s["unit"], "latest": s["latest"],
                  "change": s["change"]} for s in record["labs"][:12]],
        "diagnoses": lines(record["diagnoses"][:10]),
        "previous": record["consultations"][:3], "recent": recent,
        "conflicts": record["conflicts"],
        "care_gaps": twin.care_gaps(db, patient_id, record)}


@router.post("/{patient_id}/summary")
def narrative_summary(patient_id: int, user: CurrentUser, db: Db,
                      access=patient_access("copilot.use")):
    """AI summary of the record, with citations. Falls back to the matching records."""
    models.prepare()
    from rag.assistant import HealthcareAssistant
    audit(db, user, "AI_SUMMARY", patient_id=patient_id)
    db.commit()
    token = external_ai_allowed.set(allows_external_ai(patient_id))
    try:
        generated = LLMClient.is_configured()
        answer = HealthcareAssistant.answer(
            access, "Summarize the medical history: diagnoses, allergies, current medications, "
                    "recent lab results and follow-ups.")
    finally:
        external_ai_allowed.reset(token)
    return {"text": answer["answer"], "generated_by": answer["generated_by"],
            "ai_available": generated, "warnings": answer["warnings"],
            "sources": [{k: s[k] for k in ("ref", "title", "date", "document_name", "document_id",
                                           "pages")} for s in answer["sources"]]}


@router.get("/{patient_id}/summary.pdf")
def summary_pdf(patient_id: int, user: CurrentUser, db: Db):
    if user.patient_id != patient_id:
        raise HTTPException(403, "Patients can export only their own record.")
    path = HealthSummaryService.export(user.user_data)
    try:
        data = path.read_bytes()
    finally:
        path.unlink(missing_ok=True)
    return Response(data, media_type="application/pdf", headers={
        "Content-Disposition": 'attachment; filename="health-summary.pdf"'})


@router.get("/{patient_id}/care-team")
def care_providers(patient_id: int, db: Db, access=patient_access("twin.read")):
    """Doctors who currently have this patient's consent."""
    from models.doctor import Doctor
    from models.repository_entities import Specialty
    from services.access_control import consent_given
    return [{"provider_id": d.provider_id, "name": d.full_name(), "specialty": s}
            for d, s in db.execute(
                select(Doctor, Specialty.specialty_name).distinct()
                .join(Consent, Consent.provider_id == Doctor.provider_id)
                .outerjoin(Specialty, Specialty.specialty_id == Doctor.specialty_id)
                .where(Consent.patient_id == patient_id,
                       consent_given(patient_id, Doctor.provider_id)))]
