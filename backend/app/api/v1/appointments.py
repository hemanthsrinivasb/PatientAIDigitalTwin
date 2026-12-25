"""Booking, approval, waitlist and follow-ups."""
from datetime import date, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.common import Input, Page, Text, found, page_params, paged
from app.core.deps import (
    CurrentUser, Db, audit, authorize_patient, is_verified, patient_access, require,
    visible_patients)
from app.services import notify
from models.clinical_entities import Followup
from models.doctor import Doctor
from models.patient import Patient
from models.repository_entities import Appointment, Specialty
from repository.appointment_repository import AppointmentRepository, BookingError
from repository.availability_repository import AvailabilityRepository
from repository.waitlist_repository import WaitlistRepository
from services.access_control import consent_given
from utils.clinical_status import followup_status

Day = date  # a field named "date" would hide the type
router = APIRouter(tags=["Appointments and follow-ups"])
TAKEN = "This time has just been booked. Choose another."


class Slot(Input):
    day: date
    time: Text(5)

    def moment(self):
        try:
            moment = datetime.strptime(f"{self.day} {self.time}", "%Y-%m-%d %H:%M")
        except ValueError as error:
            raise HTTPException(422, "Choose a time from the list.") from error
        if not date.today() < self.day <= date.today() + timedelta(days=90):
            raise HTTPException(422, "Choose a day between tomorrow and 90 days from now.")
        return moment


class Booking(Slot):
    provider_id: int
    reason: Text(1000)
    # Booking shares the record with this doctor, so the patient must say so.
    consent: Literal[True]


class Decision(Input):
    status: Literal["APPROVED", "REJECTED"]


class WaitlistEntry(Input):
    provider_id: int
    day: date


class FollowupInput(Input):
    date: Day
    remarks: Text(1000, 0) | None = None


class FollowupUpdate(Input):
    status: Literal["COMPLETED", "CANCELLED"] | None = None
    date: Day | None = None


@router.get("/appointments")
def appointments(user: CurrentUser, db: Db, page: Annotated[Page, Depends(page_params)],
                 status: str | None = None, upcoming: bool = False):
    query = (select(Appointment, Patient, Doctor, Specialty.specialty_name,
                    consent_given(Appointment.patient_id, Appointment.provider_id).label("consent"))
             .join(Patient, Patient.patient_id == Appointment.patient_id)
             .join(Doctor, Doctor.provider_id == Appointment.provider_id)
             .outerjoin(Specialty, Specialty.specialty_id == Doctor.specialty_id))
    if user.role == "DOCTOR":
        query = query.where(Appointment.provider_id == user.provider_id)
    elif user.role in ("PATIENT", "NURSE", "CARE_COORDINATOR", "CAREGIVER"):
        query = query.where(visible_patients(user))
    else:
        raise HTTPException(403, "Your role does not allow this action.")
    if status:
        query = query.where(Appointment.status.in_(status.upper().split(",")))
    if upcoming:
        query = query.where(Appointment.appointment_date > datetime.now()).order_by(
            Appointment.appointment_date)
    else:
        query = query.order_by(Appointment.appointment_date.desc())
    affected = (AvailabilityRepository.affected_appointments(user.patient_id)
                if user.patient_id else set())

    def convert(r):
        a = r.Appointment
        # A doctor without consent sees only enough to recognise the visit.
        hidden = user.role == "DOCTOR" and not r.consent
        return {"appointment_id": a.appointment_id, "patient_id": a.patient_id,
                "patient": r.Patient.full_name(), "provider_id": a.provider_id,
                "doctor": r.Doctor.full_name(), "specialty": r.specialty_name,
                "date": a.appointment_date, "reason": None if hidden else a.appointment_reason,
                "status": a.status, "consent": r.consent,
                "needs_rebooking": a.appointment_id in affected}
    return paged(db, query, page, convert)


@router.post("/appointments", status_code=201)
def book(form: Booking, db: Db, user=require("appointment.book")):
    if not is_verified(db, form.provider_id):
        raise HTTPException(404, "Doctor not found.")
    try:
        appointment_id = AppointmentRepository.create_appointment_with_consent(
            user.patient_id, form.provider_id, form.moment(), form.reason)
    except BookingError as error:
        raise HTTPException(409, str(error)) from error
    except IntegrityError as error:
        raise HTTPException(409, TAKEN) from error
    if appointment_id is None:
        raise HTTPException(409, TAKEN)
    audit(db, user, "BOOK_APPOINTMENT", user.patient_id, "appointments", appointment_id)
    return {"appointment_id": appointment_id, "status": "PENDING"}


@router.post("/appointments/{appointment_id}/reschedule")
def reschedule(appointment_id: int, form: Slot, db: Db, user=require("appointment.book")):
    try:
        moved = AppointmentRepository.reschedule_appointment(
            appointment_id, user.patient_id, form.moment())
    except BookingError as error:
        raise HTTPException(409, str(error)) from error
    except IntegrityError as error:
        raise HTTPException(409, TAKEN) from error
    if moved is None:
        raise HTTPException(409, TAKEN)
    if not moved:
        raise HTTPException(409, "This appointment can no longer be changed.")
    audit(db, user, "RESCHEDULE_APPOINTMENT", user.patient_id, "appointments", appointment_id)
    return {"status": "PENDING"}


@router.post("/appointments/{appointment_id}/cancel")
def cancel(appointment_id: int, db: Db, user=require("appointment.book")):
    if not AppointmentRepository.cancel_appointment(appointment_id, user.patient_id):
        raise HTTPException(409, "This appointment can no longer be cancelled.")
    audit(db, user, "CANCEL_APPOINTMENT", user.patient_id, "appointments", appointment_id)
    return {"status": "CANCELLED"}


@router.post("/appointments/{appointment_id}/decision")
def decide(appointment_id: int, form: Decision, db: Db, user=require("appointment.manage")):
    if not AppointmentRepository.update_appointment_status(
            appointment_id, user.provider_id, form.status):
        raise HTTPException(409, "This request was already answered, its time has passed, or the "
                                 "patient withdrew consent.")
    patient_id = db.scalar(select(Appointment.patient_id).where(
        Appointment.appointment_id == appointment_id))
    audit(db, user, "APPOINTMENT_" + form.status, patient_id, "appointments", appointment_id)
    return {"status": form.status}


@router.get("/waitlist")
def waitlist(user=require("appointment.book")):
    return [{"waitlist_id": i, "day": day, "doctor": doctor}
            for i, day, doctor in WaitlistRepository.list_for_patient(user.patient_id)]


@router.post("/waitlist", status_code=201)
def join_waitlist(form: WaitlistEntry, db: Db, user=require("appointment.book")):
    if form.day <= date.today() or not is_verified(db, form.provider_id):
        raise HTTPException(422, "Choose a verified doctor and a future day.")
    if WaitlistRepository.has_free_slot(db, form.provider_id, form.day):
        raise HTTPException(409, "This day still has free times. Book one instead.")
    if not WaitlistRepository.join(user.patient_id, form.provider_id, form.day):
        raise HTTPException(409, "You are already on this waitlist.")
    return {"status": "WAITING"}


@router.delete("/waitlist/{waitlist_id}", status_code=204)
def leave_waitlist(waitlist_id: int, user=require("appointment.book")):
    if not WaitlistRepository.leave(waitlist_id, user.patient_id):
        raise HTTPException(404, "Waitlist entry not found.")


@router.get("/followups")
def all_followups(db: Db, page: Annotated[Page, Depends(page_params)],
                  user=require("followup.manage")):
    """Open follow-ups of every patient this user looks after, soonest first."""
    query = (select(Followup, Patient).join(Patient, Patient.patient_id == Followup.patient_id)
             .where(visible_patients(user), Followup.status == "SCHEDULED")
             .order_by(Followup.followup_date))
    return paged(db, query, page, lambda r: {
        "followup_id": r.Followup.followup_id, "patient_id": r.Patient.patient_id,
        "patient": r.Patient.full_name(), "date": r.Followup.followup_date,
        "remarks": r.Followup.remarks,
        "status": followup_status(r.Followup.status, r.Followup.followup_date)})


@router.post("/patients/{patient_id}/followups", status_code=201)
def add_followup(patient_id: int, form: FollowupInput, user: CurrentUser, db: Db,
                 access=patient_access("followup.manage")):
    if not date.today() <= form.date <= date.today() + timedelta(days=730):
        raise HTTPException(422, "Choose a date from today up to two years ahead.")
    followup = Followup(patient_id=patient_id, provider_id=user.provider_id,
                        followup_date=form.date, remarks=form.remarks, status="SCHEDULED")
    db.add(followup)
    db.flush()
    notify.patient(db, patient_id, "FOLLOWUP", "Follow-up scheduled", f"Follow-up on {form.date}.")
    audit(db, user, "FOLLOWUP_ADDED", patient_id, "followups", followup.followup_id)
    return {"followup_id": followup.followup_id}


@router.patch("/followups/{followup_id}")
def update_followup(followup_id: int, form: FollowupUpdate, user: CurrentUser, db: Db):
    followup = found(db.get(Followup, followup_id), "Follow-up")
    authorize_patient(db, user, followup.patient_id, "followup.manage")
    if followup.status != "SCHEDULED":
        raise HTTPException(409, "This follow-up is already closed.")
    old = followup.status
    if form.date:
        if form.date < date.today():
            raise HTTPException(422, "Choose a date from today onwards.")
        followup.followup_date = form.date
    if form.status:
        followup.status = form.status
    notify.patient(db, followup.patient_id, "FOLLOWUP", "Follow-up updated",
                   f"Your follow-up on {followup.followup_date} is {followup.status.lower()}.")
    audit(db, user, "FOLLOWUP_UPDATED", followup.patient_id, "followups", followup_id,
          old=old, new=followup.status)
    return {"status": followup.status}
