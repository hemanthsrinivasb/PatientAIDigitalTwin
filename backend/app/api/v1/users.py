"""The signed-in user's own profile, and the directory used by forms."""
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from app.api.common import Input, Phone, Text
from app.core.deps import CurrentUser, Db, audit, require
from app.core.security import utcnow
from app.models.web import PatientDetails, ProviderVerification, StaffProfile
from app.services import twin
from models.doctor import Doctor
from models.patient import Patient
from models.repository_entities import Department, Specialty
from repository.appointment_repository import AppointmentRepository
from repository.availability_repository import (
    ALL_SLOTS, AvailabilityRepository, defaults, works_on)

router = APIRouter(tags=["Users and directory"])


class ProfileUpdate(Input):
    first_name: Text(80) | None = None
    last_name: Text(80) | None = None
    phone: Phone = None
    # patients
    date_of_birth: date | None = None
    gender: Literal["MALE", "FEMALE", "OTHER"] | None = None
    blood_group: Literal["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"] | None = None
    marital_status: Text(40, 0) | None = None
    allergies: Text(1000, 0) | None = None
    medical_history: Text(4000, 0) | None = None
    emergency_contact_name: Text(120, 0) | None = None
    emergency_contact_phone: Phone = None
    email_notifications: bool | None = None
    # doctors
    years_of_experience: Annotated[int, Query(ge=0, le=70)] | None = None


class Availability(Input):
    days: list[Annotated[int, Query(ge=0, le=6)]]
    slots: list[str]
    leave: list[date] = []


@router.get("/users/me/profile")
def my_profile(user: CurrentUser, db: Db):
    if user.patient_id:
        details = db.get(PatientDetails, user.patient_id)
        return {**twin.profile(db, user.patient_id), "email": user.email,
                "email_notifications": details.email_notifications if details else True}
    if user.provider_id:
        return {**db.get(Doctor, user.provider_id).to_dict(), "email": user.email}
    person = db.get(StaffProfile, user.user_id)
    return {"first_name": person.first_name if person else "", "email": user.email,
            "last_name": person.last_name if person else "", "phone": person and person.phone}


@router.patch("/users/me/profile")
def update_profile(form: ProfileUpdate, user: CurrentUser, db: Db):
    changes = form.model_dump(exclude_unset=True)
    for name in ("first_name", "last_name"):
        if name in changes and not changes[name]:
            raise HTTPException(422, "A name is required.")
    if user.patient_id:
        target = db.get(Patient, user.patient_id)
        details = db.get(PatientDetails, user.patient_id)
        if details is None:
            details = PatientDetails(patient_id=user.patient_id)
            db.add(details)
        born = changes.get("date_of_birth")
        if born and (born > date.today() or born.year < 1900):
            raise HTTPException(422, "Enter a valid date of birth.")
        for name in ("date_of_birth", "email_notifications"):
            if changes.get(name) is not None:
                setattr(details, name, changes[name])
        allowed = ("first_name", "last_name", "phone", "gender", "blood_group", "marital_status",
                   "allergies", "medical_history", "emergency_contact_name",
                   "emergency_contact_phone")
        target.updated_at = utcnow()
    elif user.provider_id:
        target, allowed = db.get(Doctor, user.provider_id), ("phone", "years_of_experience")
    else:
        target, allowed = db.get(StaffProfile, user.user_id), ("first_name", "last_name", "phone")
        if target is None:
            target = StaffProfile(user_id=user.user_id, first_name="", last_name="")
            db.add(target)
    changed = [name for name in allowed if name in changes and getattr(target, name) != changes[name]]
    for name in changed:
        setattr(target, name, changes[name])
    # Field names only: the values can be health information.
    audit(db, user, "PROFILE_UPDATE", patient_id=user.patient_id, new=", ".join(changed) or None)
    db.flush()
    return my_profile(user, db)


@router.get("/directory/specialties")
def specialties(db: Db):
    return [{"id": s.specialty_id, "name": s.specialty_name}
            for s in db.scalars(select(Specialty).order_by(Specialty.specialty_name))]


@router.get("/directory/departments")
def departments(user: CurrentUser, db: Db):
    return [{"id": d.department_id, "name": d.department_name}
            for d in db.scalars(select(Department).order_by(Department.department_name))]


@router.get("/directory/providers")
def providers(user: CurrentUser, db: Db, specialty_id: int | None = None,
              q: Annotated[str | None, Query(max_length=80)] = None):
    """Verified doctors only."""
    query = (select(Doctor, Specialty.specialty_name)
             .join(ProviderVerification, ProviderVerification.provider_id == Doctor.provider_id)
             .outerjoin(Specialty, Specialty.specialty_id == Doctor.specialty_id)
             .where(ProviderVerification.status == "VERIFIED").order_by(Doctor.last_name).limit(100))
    if specialty_id:
        query = query.where(Doctor.specialty_id == specialty_id)
    if q:
        query = query.where((Doctor.first_name + " " + Doctor.last_name).icontains(q, autoescape=True))
    return [{"provider_id": d.provider_id, "name": d.full_name(), "specialty": name,
             "specialty_id": d.specialty_id, "years_of_experience": d.years_of_experience}
            for d, name in db.execute(query)]


@router.get("/directory/providers/{provider_id}/slots")
def slots(provider_id: int, day: date, user: CurrentUser):
    availability = AvailabilityRepository.get(provider_id)
    if day <= date.today() or not works_on(availability, day):
        return {"works": False, "slots": []}
    booked = AppointmentRepository.get_booked_slots(provider_id, day.isoformat())
    return {"works": True, "slots": [s for s in availability["slots"] if s not in booked]}


@router.get("/providers/me/availability")
def my_availability(user=require("appointment.manage")):
    return {**defaults(), **AvailabilityRepository.get(user.provider_id),
            "all_slots": list(ALL_SLOTS)}


@router.put("/providers/me/availability")
def set_availability(form: Availability, db: Db, user=require("appointment.manage")):
    if not form.days or not form.slots or not set(form.slots) <= set(ALL_SLOTS):
        raise HTTPException(422, "Choose at least one day and one listed time.")
    AvailabilityRepository.save(user.provider_id, {
        "days": sorted(set(form.days)), "slots": [s for s in ALL_SLOTS if s in form.slots],
        "leave": sorted({d.isoformat() for d in form.leave})})
    audit(db, user, "AVAILABILITY_CHANGE")
    return {"conflicting_appointments": AvailabilityRepository.conflicts(user.provider_id)}
