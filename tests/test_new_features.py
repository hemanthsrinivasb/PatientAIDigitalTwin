"""Prescription safety check, pre-visit brief and waitlist, on a temporary database."""
import builtins
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from database import get_session
from models.clinical_entities import PrescriptionMedication
from models.document_entities import AuditLog
from models.patient import Patient
from models.repository_entities import Appointment
from models.user import User
from repository.appointment_repository import AppointmentRepository as Appointments
from repository.availability_repository import ALL_SLOTS, AvailabilityRepository
from repository.consultation_workbench_repository import (
    ConsultationWorkbenchRepository as Workbench)
from repository.notification_repository import NotificationRepository
from repository.waitlist_repository import WaitlistRepository
from services.access_control import AccessControl
from services.appointment_service import AppointmentService
from services.auth_service import AuthService
from services.consultation_workbench_service import ConsultationWorkbenchService
from services.doctor_service import DoctorService
from services.prescription_safety_service import PrescriptionSafetyService as Safety
from services.visit_brief_service import VisitBriefService
from test_followup_features import (  # noqa: F401  (world is a fixture)
    add_extraction, answer, book, lab, later, make_history, revoke, world)
from utils import drug_safety
from utils.helpers import Helpers


def set_allergies(world, text):
    with get_session() as session, session.begin():
        session.get(Patient, world["pid"]).allergies = text


def overrides():
    with get_session() as session:
        return session.scalars(select(AuditLog.new_value).where(
            AuditLog.action == "SAFETY_OVERRIDE")).all()


# --------------------------------------------------------------- safety check

def test_allergy_family_and_duplicate_matching():
    allergy = [("Penicillin", "profile")]
    assert "same family" in drug_safety.warnings("Amoxicillin 500 mg", allergy)[0]
    assert "matches" in drug_safety.warnings("Tab. Penicillin", allergy)[0]
    assert drug_safety.warnings("Ibuprofen", [("aspirin", "profile")])
    assert not drug_safety.warnings("Metformin", allergy)
    assert drug_safety.warnings("Metformin", current=[("Tab. Metformin 500 mg", "current")])
    assert drug_safety.warnings("Metformin", draft=["metformin"])
    assert drug_safety.allergy_terms("None known") == []
    assert drug_safety.allergy_terms("Penicillin, peanuts and dust") == [
        "Penicillin", "peanuts", "dust"]


def test_doctor_is_warned_and_can_decline_or_override(world, monkeypatch, capsys):
    set_allergies(world, "Penicillin")
    appointment = book(world)
    Appointments.update_appointment_status(appointment, world["doc_id"], "APPROVED")
    answer(monkeypatch,
           "2", "Amoxicillin", "n",                                  # declined
           "2", "Cefixime", "200 mg", "daily", "5", "",              # no warning
           "2", "Ampicillin", "y", "250 mg", "daily", "3", "",       # override
           "4", "Synthetic infection", "7", "y")
    ConsultationWorkbenchService.start_consultation(world["doctor"], appointment)
    out = capsys.readouterr().out
    assert out.count("SAFETY WARNING") == 2 and "Medicine not added" in out
    with get_session() as session:
        saved = session.scalars(select(PrescriptionMedication.medicine_name)).all()
    assert saved == ["Cefixime", "Ampicillin"]
    assert overrides() == ["Ampicillin"]


def test_current_and_document_data_are_checked(world):
    make_history(world)                                    # current: Testol
    add_extraction(world, lab("8.2", "2026-03-01"))
    assert "already on" in Safety.check(world["pid"], "Testol")[0]
    assert not Safety.check(world["pid"], "Testol", replacing="Testol")
    assert not Safety.check(world["other_pid"], "Testol")


def test_prescription_update_runs_the_check(world, monkeypatch, capsys):
    prescription_id, _ = make_history(world)
    set_allergies(world, "aspirin")
    with get_session() as session:
        medication_id = session.scalar(select(PrescriptionMedication.medication_id))
    answer(monkeypatch, str(prescription_id), str(medication_id), "Ibuprofen", "n")
    DoctorService.update_prescription(world["doctor"])
    out = capsys.readouterr().out
    assert "SAFETY WARNING" in out and "Prescription not changed" in out
    with get_session() as session:
        assert session.scalar(select(PrescriptionMedication.medicine_name)) == "Testol"


# ------------------------------------------------------------- pre-visit brief

def test_brief_shows_the_record_and_respects_consent(world, capsys):
    set_allergies(world, "Penicillin")
    make_history(world)
    add_extraction(world, lab("8.2", "2026-03-01"), name="march.pdf")
    add_extraction(world, lab("6.8", "2026-06-01"), name="june.pdf")
    VisitBriefService.show(world["doctor"], world["pid"], "Tired lately")
    out = capsys.readouterr().out
    for expected in ("Tired lately", "Penicillin (patient profile)", "Testol",
                     "HbA1c: 6.8 % on 2026-06-01  [HIGH vs printed range]  (was 8.2",
                     "Synthetic flu", "Review"):
        assert expected in out
    for user in (world["second"], world["patient"]):
        with pytest.raises(PermissionError):
            VisitBriefService.show(user, world["pid"])
    revoke(world)
    with pytest.raises(PermissionError):
        VisitBriefService.show(world["doctor"], world["pid"])
    assert "PRE-VISIT BRIEF" not in capsys.readouterr().out


def test_brief_from_the_appointments_menu(world, monkeypatch, capsys):
    appointment = book(world)
    Appointments.update_appointment_status(appointment, world["doc_id"], "APPROVED")
    answer(monkeypatch, str(appointment), "")
    AppointmentService.view_pre_visit_brief(world["doctor"])
    out = capsys.readouterr().out
    assert "PRE-VISIT BRIEF" in out and "Synthetic reason" in out


# -------------------------------------------------------------------- waitlist

def fill_day(world, days=2):
    """The doctor works two hours, both booked by the first patient."""
    availability = AvailabilityRepository.get(world["doc_id"])
    availability["slots"] = ["09:00", "10:00"]
    AvailabilityRepository.save(world["doc_id"], availability)
    return [book(world, days, hour=9), book(world, days, hour=10)]


def told(patient_id):
    return [row for row in NotificationRepository.list_for_patient(patient_id)
            if row[2] == "A slot has opened"]


def waiting(world, days=2):
    assert WaitlistRepository.join(world["other_pid"], world["doc_id"], later(days).date())


def test_join_from_a_full_day_once(world, monkeypatch, capsys):
    fill_day(world)
    day = later(2).date()
    for _ in range(2):
        answer(monkeypatch, "2", "y")                      # second date offered
        assert AppointmentService.choose_slot(world["doc_id"], world["other_pid"]) is None
    out = capsys.readouterr().out
    assert "You will be notified" in out and "already on the waitlist" in out
    [(entry, wanted, _)] = WaitlistRepository.list_for_patient(world["other_pid"])
    assert wanted == day
    assert not WaitlistRepository.leave(entry, world["pid"])
    answer(monkeypatch, str(entry))
    AppointmentService.show_waitlist(world["other"])
    assert WaitlistRepository.list_for_patient(world["other_pid"]) == []


@pytest.mark.parametrize("how", ["cancel", "reschedule", "reject", "hours"])
def test_opening_a_slot_notifies_the_waiting_patient(world, how):
    first, _ = fill_day(world)
    waiting(world)
    if how == "cancel":
        assert Appointments.cancel_appointment(first, world["pid"])
    elif how == "reschedule":
        assert Appointments.reschedule_appointment(first, world["pid"], later(3))
    elif how == "reject":
        assert Appointments.update_appointment_status(first, world["doc_id"], "REJECTED")
    else:
        availability = AvailabilityRepository.get(world["doc_id"])
        availability["slots"] = list(ALL_SLOTS)
        AvailabilityRepository.save(world["doc_id"], availability)
    assert len(told(world["other_pid"])) == 1
    assert told(world["pid"]) == []


def test_booking_closes_the_entry(world):
    first, _ = fill_day(world)
    waiting(world)
    Appointments.cancel_appointment(first, world["pid"])
    assert Appointments.create_appointment_with_consent(
        world["other_pid"], world["doc_id"], later(2, 9), "x")
    assert WaitlistRepository.list_for_patient(world["other_pid"]) == []


def test_unrelated_changes_do_not_notify(world):
    fill_day(world)
    waiting(world)
    elsewhere = book(world, 4)
    Appointments.cancel_appointment(elsewhere, world["pid"])
    availability = AvailabilityRepository.get(world["doc_id"])
    availability["leave"] = [(datetime.now() + timedelta(days=30)).date().isoformat()]
    AvailabilityRepository.save(world["doc_id"], availability)
    assert told(world["other_pid"]) == []


# ------------------------------------------------------- changed availability

def test_patient_is_asked_to_rebook(world, monkeypatch, capsys):
    appointment = book(world, 1, hour=9)
    AppointmentService.show_availability_changes(world["patient"])
    assert capsys.readouterr().out == ""
    availability = AvailabilityRepository.get(world["doc_id"])
    availability["slots"] = ["14:00"]
    AvailabilityRepository.save(world["doc_id"], availability)

    AppointmentService.view_appointments(world["patient"])
    AppointmentService.show_availability_changes(world["patient"])
    out = capsys.readouterr().out
    assert "Please rebook this appointment" in out
    assert f"Please rebook appointment {appointment}" in out
    assert AvailabilityRepository.affected_appointments(world["other_pid"]) == set()

    assert Appointments.reschedule_appointment(appointment, world["pid"], later(2, 14))
    assert AvailabilityRepository.affected_appointments(world["pid"]) == set()


# ----------------------------------------- consent revoked during a consultation

def passwords(monkeypatch, *values):
    queue = iter(values)
    monkeypatch.setattr(Helpers, "masked_input", staticmethod(lambda *_: next(queue)))


def set_password(world, value):
    with get_session() as session, session.begin():
        session.get(User, world["patient"]["user_id"]).password_hash = (
            AuthService.create_password_hash(value))


def open_then_revoke(world, monkeypatch, *answers):
    """The patient revokes while the doctor has the workbench open."""
    set_password(world, "Right@123")
    appointment = book(world)
    Appointments.update_appointment_status(appointment, world["doc_id"], "APPROVED")
    queue = iter(answers)

    def fake_input(*_):
        value = next(queue)
        if value == "REVOKE":
            revoke(world)
            value = next(queue)
        return value

    monkeypatch.setattr(builtins, "input", fake_input)
    ConsultationWorkbenchService.start_consultation(world["doctor"], appointment)
    return appointment


def status(appointment):
    with get_session() as session:
        return session.get(Appointment, appointment).status


def test_declined_consultation_cannot_be_saved(world, monkeypatch, capsys):
    passwords(monkeypatch, "wrong", "", "")
    appointment = open_then_revoke(
        world, monkeypatch, "4", "Synthetic flu", "REVOKE", "7", "8", "y")
    out = capsys.readouterr().out
    assert "CONSENT REVOKED" in out and "Incorrect password" in out
    assert "CONSULTATION SUMMARY" not in out and status(appointment) == "APPROVED"
    with pytest.raises(PermissionError):
        AccessControl.for_patient(world["doctor"], world["pid"])


def test_patient_password_restores_consent(world, monkeypatch, capsys):
    passwords(monkeypatch, "Right@123")
    appointment = open_then_revoke(
        world, monkeypatch, "4", "Synthetic flu", "REVOKE", "7", "y")
    assert "Consent granted again" in capsys.readouterr().out
    assert status(appointment) == "COMPLETED"
    assert AccessControl.for_patient(world["doctor"], world["pid"])


def test_interrupted_consultation_after_revocation(world, monkeypatch, capsys):
    set_password(world, "Right@123")
    appointment = book(world)
    Appointments.update_appointment_status(appointment, world["doc_id"], "APPROVED")
    assert Workbench.start_consultation(appointment, world["doc_id"])
    revoke(world)

    [row] = Appointments.get_consultation_queue(world["doc_id"])
    assert row[5] is None and row[6] == "CONSENT_REVOKED"
    assert Workbench.complete_consultation(
        appointment, world["doc_id"], [], [], [], "x", "") is None
    passwords(monkeypatch, "")
    ConsultationWorkbenchService.start_consultation(world["doctor"], appointment)
    out = capsys.readouterr().out
    assert "CONSENT REVOKED" in out and "PRE-VISIT BRIEF" not in out
