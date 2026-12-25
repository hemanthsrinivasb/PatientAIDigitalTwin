"""Consultations, clinical notes, voice documentation and prescriptions."""
import re
from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import Field, field_validator
from sqlalchemy import or_, select

from app.agents import voice
from app.api.common import Input, Text, found, utc
from app.core.deps import (
    CurrentUser, Db, audit, authorize_patient, patient_access, require, visible_patients)
from app.core.ratelimit import check
from app.core.security import utcnow
from app.integrations import speech, storage
from app.models.web import ClinicalNote, PrescriptionDraft
from app.services import notify, twin
from app.workers import jobs
from data_processing.clinical_extractor import _rules
from models.clinical_entities import MedicationHistory, Prescription, PrescriptionMedication
from models.consultation import Consultation
from models.doctor import Doctor
from models.patient import Patient
from models.repository_entities import Appointment
from repository.consultation_workbench_repository import ConsultationWorkbenchRepository
from services.prescription_safety_service import PrescriptionSafetyService

Day = date  # a field named "date" would hide the type
router = APIRouter(tags=["Consultations, notes and prescriptions"])
DOSE = re.compile(r"^\d+(?:[.,]\d+)?(?:\s*/\s*\d+(?:[.,]\d+)?)?\s*"
                  r"(?:mg|mcg|µg|g|ml|iu|units?|%|puffs?|drops?|tablets?|capsules?)\b", re.I)


class Medicine(Input):
    medicine: Text(200)
    dosage: Text(80)
    frequency: Text(120)
    duration_days: Annotated[int, Field(ge=1, le=365)]
    instructions: Text(500, 0) | None = None

    @field_validator("dosage")
    @classmethod
    def has_unit(cls, value):
        if not DOSE.match(value):
            raise ValueError("Write the dose as a number and a unit, such as 500 mg.")
        return value


class Symptom(Input):
    symptom_name: Text(200)
    severity: Text(40, 0) | None = None
    duration: Annotated[int, Field(ge=0, le=36500)] = 0


class FollowupItem(Input):
    date: Day
    remarks: Text(1000, 0) = ""


class Completion(Input):
    diagnosis: Text(1000)
    symptoms: list[Symptom] = []
    notes: Text(10000, 0) = ""
    followups: list[FollowupItem] = []
    medications: Annotated[list[Medicine], Field(max_length=20)] = []


class NoteContent(Input):
    subjective: Text(10000, 0) = ""
    objective: Text(10000, 0) = ""
    assessment: Text(10000, 0) = ""
    plan: Text(10000, 0) = ""


class NoteInput(Input):
    content: NoteContent
    consultation_id: int | None = None


class Transcript(Input):
    transcript: Text(50000)


class DraftInput(Input):
    items: Annotated[list[Medicine], Field(min_length=1, max_length=20)]
    provider_id: int | None = None
    consultation_id: int | None = None


class Approval(Input):
    override_reason: Text(1000, 0) | None = None


class Rejection(Input):
    reason: Text(1000)


# ---- consultations ----

@router.post("/consultations/start/{appointment_id}")
def start(appointment_id: int, db: Db, user=require("consultation.manage")):
    context = ConsultationWorkbenchRepository.start_consultation(appointment_id, user.provider_id)
    if context is None:
        raise HTTPException(409, "This appointment is not approved, or the patient withdrew "
                                 "consent. The patient can grant it again from their own account.")
    audit(db, user, "START_CONSULTATION", context["patient_id"], "appointments", appointment_id)
    return {"appointment_id": appointment_id, "patient_id": context["patient_id"],
            "reason": context["patient_remarks"]}


@router.post("/consultations/{appointment_id}/leave", status_code=204)
def leave(appointment_id: int, user=require("consultation.manage")):
    if not ConsultationWorkbenchRepository.leave_consultation(appointment_id, user.provider_id):
        raise HTTPException(409, "This consultation is not in progress.")


@router.post("/consultations/{appointment_id}/complete", status_code=201)
def complete(appointment_id: int, form: Completion, db: Db, user=require("consultation.manage")):
    """Medicines become a prescription draft: issuing them is a separate approval."""
    for f in form.followups:
        if not date.today() <= f.date <= date.today() + timedelta(days=730):
            raise HTTPException(422, "Choose follow-up dates from today up to two years ahead.")
    result = ConsultationWorkbenchRepository.complete_consultation(
        appointment_id, user.provider_id, [s.model_dump() for s in form.symptoms], [],
        [{"date": f.date.isoformat(), "remarks": f.remarks} for f in form.followups],
        form.diagnosis, form.notes)
    if result is None:
        raise HTTPException(409, "Not saved: the consultation is not in progress, or the patient "
                                 "withdrew consent.")
    consultation_id = result[0]
    patient_id = db.scalar(select(Consultation.patient_id).where(
        Consultation.consultation_id == consultation_id))
    draft_id = None
    if form.medications:
        draft = PrescriptionDraft(
            patient_id=patient_id, provider_id=user.provider_id, consultation_id=consultation_id,
            items=[m.model_dump() for m in form.medications], created_by=user.user_id)
        db.add(draft)
        db.flush()
        draft_id = draft.draft_id
    audit(db, user, "COMPLETE_CONSULTATION", patient_id, "consultations", consultation_id)
    return {"consultation_id": consultation_id, "prescription_draft_id": draft_id}


# ---- clinical notes ----

def _note(note, doctor=None):
    return {"note_id": note.note_id, "patient_id": note.patient_id, "source": note.source,
            "consultation_id": note.consultation_id, "content": note.content,
            "transcript": note.transcript, "status": note.status, "detail": note.status_detail,
            "doctor": doctor, "created_at": utc(note.created_at), "signed_at": utc(note.signed_at),
            "has_audio": bool(note.audio_path)}


def _own_note(db, user, note_id, lock=True):
    query = select(ClinicalNote).where(ClinicalNote.note_id == note_id,
                                       ClinicalNote.provider_id == user.provider_id)
    note = found(db.scalar(query.with_for_update() if lock else query), "Note")
    authorize_patient(db, user, note.patient_id, "consultation.manage")
    return note


@router.get("/patients/{patient_id}/notes")
def notes(patient_id: int, user: CurrentUser, db: Db, access=patient_access("records.read")):
    """Drafts are visible only to the doctor writing them."""
    rows = db.execute(
        select(ClinicalNote, Doctor).join(Doctor, Doctor.provider_id == ClinicalNote.provider_id)
        .where(ClinicalNote.patient_id == patient_id,
               or_(ClinicalNote.status == "SIGNED", ClinicalNote.provider_id == user.provider_id))
        .order_by(ClinicalNote.note_id.desc())).all()
    audit(db, user, "VIEW_NOTES", patient_id=patient_id)
    result = [_note(n, d.full_name()) for n, d in rows]
    if user.provider_id is None:
        for note in result:
            note["transcript"] = None
    return result


@router.post("/patients/{patient_id}/notes", status_code=201)
def write_note(patient_id: int, form: NoteInput, user: CurrentUser, db: Db,
               access=patient_access("consultation.manage")):
    if form.consultation_id and not db.scalar(select(Consultation.consultation_id).where(
            Consultation.consultation_id == form.consultation_id,
            Consultation.patient_id == patient_id, Consultation.provider_id == user.provider_id)):
        raise HTTPException(404, "Consultation not found.")
    note = ClinicalNote(patient_id=patient_id, provider_id=user.provider_id,
                        consultation_id=form.consultation_id, content=form.content.model_dump())
    db.add(note)
    db.flush()
    audit(db, user, "NOTE_CREATED", patient_id, "clinical_notes", note.note_id)
    return _note(note)


@router.post("/patients/{patient_id}/notes/voice", status_code=202)
def voice_note(patient_id: int, user: CurrentUser, db: Db,
               audio: Annotated[UploadFile | None, File()] = None,
               transcript: Annotated[str | None, Form(max_length=50000)] = None,
               access=patient_access("consultation.manage")):
    """Audio, a typed transcript, or both. The draft is prepared in the background."""
    check(("voice", user.user_id), 30, 3600)
    transcript = (transcript or "").strip() or None
    if audio is None and transcript is None:
        raise HTTPException(422, "Record, upload or type a dictation.")
    path = None
    if audio is not None:
        try:
            _, suffix, data = storage.read_upload(audio, storage.AUDIO_TYPES)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        path = str(storage.save(patient_id, suffix, data, "audio"))
    note = ClinicalNote(patient_id=patient_id, provider_id=user.provider_id, source="VOICE",
                        audio_path=path, transcript=transcript, status="PROCESSING", content={})
    db.add(note)
    db.flush()
    jobs.enqueue(db, "VOICE_NOTE", user, patient_id, note_id=note.note_id)
    audit(db, user, "VOICE_NOTE_CREATED", patient_id, "clinical_notes", note.note_id)
    db.commit()
    jobs.wake.set()
    return {**_note(note), "speech_configured": speech.provider() is not None}


@router.get("/notes/{note_id}")
def get_note(note_id: int, db: Db, user=require("consultation.manage")):
    return _note(_own_note(db, user, note_id, lock=False))


@router.put("/notes/{note_id}/transcript", status_code=202)
def set_transcript(note_id: int, form: Transcript, db: Db, user=require("consultation.manage")):
    note = _own_note(db, user, note_id)
    if note.status not in ("NEEDS_TRANSCRIPT", "DRAFT"):
        raise HTTPException(409, "This note cannot be changed now.")
    note.transcript, note.status = form.transcript, "PROCESSING"
    jobs.enqueue(db, "VOICE_NOTE", user, note.patient_id, note_id=note_id)
    db.commit()
    jobs.wake.set()
    return _note(note)


@router.put("/notes/{note_id}")
def edit_note(note_id: int, form: NoteContent, db: Db, user=require("consultation.manage")):
    note = _own_note(db, user, note_id)
    if note.status != "DRAFT":
        raise HTTPException(409, "Only a draft can be edited.")
    note.content = form.model_dump()
    audit(db, user, "NOTE_EDITED", note.patient_id, "clinical_notes", note_id)
    return _note(note)


@router.post("/notes/{note_id}/sign")
def sign_note(note_id: int, db: Db, user=require("consultation.manage")):
    note = _own_note(db, user, note_id)
    if note.status != "DRAFT" or not any((note.content or {}).values()):
        raise HTTPException(409, "Only a completed draft can be signed.")
    patient_id = note.patient_id
    audit(db, user, "NOTE_SIGNED", patient_id, "clinical_notes", note_id)
    db.commit()  # the workflow updates the note in its own transaction
    voice.sign(note_id)
    return _note(db.get(ClinicalNote, note_id, populate_existing=True))


# ---- prescriptions ----

def _warnings(patient_id, items):
    return {str(i): PrescriptionSafetyService.check(
        patient_id, item["medicine"], [o["medicine"] for o in items[:i]])
        for i, item in enumerate(items)}


def _draft(draft, patient=None, author=None):
    warnings = _warnings(draft.patient_id, draft.items) if draft.status == "DRAFT" else {}
    return {"draft_id": draft.draft_id, "patient_id": draft.patient_id, "patient": patient,
            "items": draft.items, "status": draft.status, "warnings": warnings,
            "needs_override": any(warnings.values()), "reason": draft.override_reason,
            "created_by": author, "provider_id": draft.provider_id,
            "from_note": draft.note_id is not None, "created_at": utc(draft.created_at),
            "decided_at": utc(draft.decided_at), "prescription_id": draft.prescription_id}


@router.get("/patients/{patient_id}/prescriptions")
def prescription_history(patient_id: int, user: CurrentUser, db: Db,
                         access=patient_access("records.read")):
    audit(db, user, "VIEW_PRESCRIPTIONS", patient_id=patient_id)
    return twin.prescriptions(db, patient_id)


@router.get("/prescription-drafts")
def drafts(db: Db, user=require("prescription.draft"), patient_id: int | None = None,
           status: str = "DRAFT"):
    query = (select(PrescriptionDraft, Patient)
             .join(Patient, Patient.patient_id == PrescriptionDraft.patient_id)
             .where(visible_patients(user), PrescriptionDraft.status == status.upper())
             .order_by(PrescriptionDraft.draft_id.desc()).limit(100))
    query = query.where(PrescriptionDraft.provider_id == user.provider_id if user.provider_id
                        else PrescriptionDraft.created_by == user.user_id)
    if patient_id:
        query = query.where(PrescriptionDraft.patient_id == patient_id)
    return [_draft(d, p.full_name(), "You" if d.created_by == user.user_id else "Care team")
            for d, p in db.execute(query)]


@router.post("/patients/{patient_id}/prescription-drafts", status_code=201)
def create_draft(patient_id: int, form: DraftInput, user: CurrentUser, db: Db,
                 access=patient_access("prescription.draft")):
    provider_id = user.provider_id or form.provider_id
    allowed = provider_id and db.scalar(select(Doctor.provider_id).join(
        Appointment, Appointment.provider_id == Doctor.provider_id).where(
            Doctor.provider_id == provider_id, Appointment.patient_id == patient_id).limit(1))
    if not user.provider_id and not allowed:
        raise HTTPException(422, "Choose one of this patient's doctors to approve the draft.")
    draft = PrescriptionDraft(
        patient_id=patient_id, provider_id=provider_id, consultation_id=form.consultation_id,
        items=[m.model_dump() for m in form.items], created_by=user.user_id)
    db.add(draft)
    db.flush()
    if not user.provider_id:
        notify.provider(db, provider_id, "PRESCRIPTION", "Prescription draft to review",
                        "A nurse prepared a prescription draft for your approval.")
    audit(db, user, "PRESCRIPTION_DRAFTED", patient_id, "prescription_drafts", draft.draft_id)
    return _draft(draft)


@router.post("/notes/{note_id}/prescription-draft", status_code=201)
def draft_from_note(note_id: int, db: Db, user=require("prescription.approve")):
    """Only medicines written with a dose in the note's plan. Missing details stay blank."""
    note = _own_note(db, user, note_id)
    text = re.sub(r"(?<=[.;])\s+|\b(?:prescribe|start|give|take|continue)\s+(?:on\s+)?", "\n",
                  (note.content or {}).get("plan", ""), flags=re.I)
    text = re.sub(r"(?m)^\s*([a-z])", lambda m: m[1].upper(), text)
    items = []
    for m in _rules("\n".join("Tab " + line for line in text.splitlines()))["medications"]:
        days = re.match(r"(\d+)\s*(day|week|month)", m["duration"] or "", re.I)
        items.append({"medicine": m["name"], "dosage": m["dosage"],
                      "frequency": m["frequency"] or "", "instructions": "", "duration_days":
                      int(days[1]) * {"day": 1, "week": 7, "month": 30}[days[2].lower()]
                      if days else None})
    if not items:
        raise HTTPException(422, "No medicine with a dose was found in the plan.")
    draft = PrescriptionDraft(patient_id=note.patient_id, provider_id=user.provider_id,
                              consultation_id=note.consultation_id, note_id=note_id, items=items,
                              created_by=user.user_id)
    db.add(draft)
    db.flush()
    audit(db, user, "PRESCRIPTION_DRAFTED", note.patient_id, "prescription_drafts", draft.draft_id)
    return _draft(draft)


def _open_draft(db, user, draft_id, permission):
    draft = found(db.scalar(select(PrescriptionDraft).where(
        PrescriptionDraft.draft_id == draft_id).with_for_update()), "Draft")
    authorize_patient(db, user, draft.patient_id, permission)
    owner = (draft.provider_id == user.provider_id if user.provider_id
             else draft.created_by == user.user_id)
    if not owner:
        raise HTTPException(404, "Draft not found.")
    if draft.status != "DRAFT":
        raise HTTPException(409, "This draft has already been decided.")
    return draft


@router.put("/prescription-drafts/{draft_id}")
def edit_draft(draft_id: int, form: DraftInput, user: CurrentUser, db: Db):
    draft = _open_draft(db, user, draft_id, "prescription.draft")
    draft.items = [m.model_dump() for m in form.items]
    audit(db, user, "PRESCRIPTION_DRAFT_EDITED", draft.patient_id, "prescription_drafts", draft_id)
    return _draft(draft)


@router.post("/prescription-drafts/{draft_id}/approve", status_code=201)
def approve(draft_id: int, form: Approval, user: CurrentUser, db: Db):
    """The only way a prescription is issued."""
    draft = _open_draft(db, user, draft_id, "prescription.approve")
    try:
        items = [Medicine(**item) for item in draft.items]
    except ValueError as error:
        raise HTTPException(422, "Complete the dose, frequency and duration of every medicine "
                                 "first.") from error
    warnings = [w for found_ in _warnings(draft.patient_id, draft.items).values() for w in found_]
    if warnings and not form.override_reason:
        raise HTTPException(409, "Give a reason to continue despite the safety warnings: "
                                 + " ".join(warnings))
    prescription = Prescription(consultation_id=draft.consultation_id, patient_id=draft.patient_id,
                                provider_id=user.provider_id, issued_date=date.today())
    db.add(prescription)
    db.flush()
    for item in items:
        db.add(PrescriptionMedication(
            prescription_id=prescription.prescription_id, medicine_name=item.medicine,
            dosage=item.dosage, frequency=item.frequency, duration_days=item.duration_days,
            instructions=item.instructions))
        db.add(MedicationHistory(
            patient_id=draft.patient_id, prescription_id=prescription.prescription_id,
            medicine_name=item.medicine, dosage=item.dosage, frequency=item.frequency,
            duration_days=item.duration_days, start_date=date.today(), status="ACTIVE"))
    draft.status, draft.decided_at = "APPROVED", utcnow()
    draft.prescription_id = prescription.prescription_id
    draft.override_reason = form.override_reason or None
    if warnings:
        audit(db, user, "SAFETY_OVERRIDE", draft.patient_id, "prescription_drafts", draft_id)
    audit(db, user, "PRESCRIPTION_ISSUED", draft.patient_id, "prescriptions",
          prescription.prescription_id)
    notify.patient(db, draft.patient_id, "PRESCRIPTION", "New prescription",
                   "Your doctor issued a prescription. See it under Prescriptions.")
    return {"prescription_id": prescription.prescription_id}


@router.post("/prescription-drafts/{draft_id}/reject")
def reject(draft_id: int, form: Rejection, user: CurrentUser, db: Db):
    draft = _open_draft(db, user, draft_id, "prescription.draft")
    draft.status, draft.decided_at, draft.override_reason = "REJECTED", utcnow(), form.reason
    if draft.created_by != user.user_id:
        notify.user(db, draft.created_by, "PRESCRIPTION", "Prescription draft declined",
                    "The doctor declined a prescription draft you prepared.")
    audit(db, user, "PRESCRIPTION_DRAFT_REJECTED", draft.patient_id, "prescription_drafts", draft_id)
    return {"status": "REJECTED"}
