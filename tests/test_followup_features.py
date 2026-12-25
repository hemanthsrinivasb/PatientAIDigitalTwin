"""
Consent, cancel/reschedule, notifications, audit log, value confirmation,
PDF export and lab trends, against a real temporary database.
"""
import builtins
import re
import sqlite3
from datetime import date, datetime, timedelta

import pymupdf
import pytest
from sqlalchemy import select

import database
from conftest import make_doctor, make_patient
from database import get_session
from models.appointment_entities import Consent
from models.clinical_entities import Prescription, PrescriptionMedication
from models.consultation import Consultation
from models.repository_entities import Appointment
from rag.assistant import HealthcareAssistant
from rag.knowledge_repository import KnowledgeRepository
from repository.appointment_repository import AppointmentRepository as Appointments
from repository.consent_repository import ConsentRepository
from repository.consultation_workbench_repository import (
    ConsultationWorkbenchRepository as Workbench)
from repository.dashboard_repository import DashboardRepository
from repository.doctor_repository import DoctorRepository
from repository.document_repository import DocumentRepository
from repository.extraction_repository import ExtractionRepository
from repository.notification_repository import NotificationRepository
from repository.waitlist_repository import WaitlistRepository
from repository.appointment_repository import BookingError
from repository.auth_repository import AuthRepository
from repository.availability_repository import AvailabilityRepository
from repository.ehr_repository import EhrRepository
from services.access_control import AccessControl
from services.auth_service import AuthService
from services.doctor_self_service import DoctorSelfService
from utils import config
from utils.clinical_status import followup_status, medication_status
from services.appointment_service import AppointmentService
from services.audit_service import AuditService
from services.ehr_service import EhrService
from services.health_summary_service import HealthSummaryService
from services.lab_trend_service import LabTrendService
from services.patient_record_service import PatientRecordService


def later(days, hour=9):
    return (datetime.now() + timedelta(days=days)).replace(
        hour=hour, minute=0, second=0, microsecond=0)


@pytest.fixture
def world(db):
    patient, other = make_patient("alpha", 1), make_patient("beta", 2)
    doctor, second = make_doctor("doc", 1), make_doctor("second", 2)
    return {
        "patient": patient, "other": other, "doctor": doctor, "second": second,
        "pid": AccessControl.identify(patient).patient_id,
        "other_pid": AccessControl.identify(other).patient_id,
        "doc_id": AccessControl.identify(doctor).provider_id,
        "second_id": AccessControl.identify(second).provider_id,
    }


def book(world, days=1, provider="doc_id", hour=9):
    return Appointments.create_appointment_with_consent(
        world["pid"], world[provider], later(days, hour), "Synthetic reason")


def status_of(appointment_id):
    with get_session() as session:
        return session.get(Appointment, appointment_id).status


def revoke(world, provider="doc_id"):
    with get_session() as session:
        consent_id = session.scalar(select(Consent.consent_id).where(
            Consent.provider_id == world[provider]))
    assert ConsentRepository.update_consent(
        consent_id, world["pid"], "REVOKED", world["patient"]["user_id"], "stop")


def answer(monkeypatch, *values):
    queue = iter(values)
    monkeypatch.setattr(builtins, "input", lambda *_: next(queue))


def actions(patient_id):
    return [row[3] for row in AuditService.for_patient(patient_id)]


# ---------------------------------------------------------------- consent

def make_history(world):
    """A completed consultation with a prescription, plus one approved visit."""
    first = book(world, 1)
    assert Appointments.update_appointment_status(first, world["doc_id"], "APPROVED")
    assert Workbench.start_consultation(first, world["doc_id"])
    _, prescription_id = Workbench.complete_consultation(
        first, world["doc_id"],
        [{"symptom_name": "Fever", "severity": "high", "duration": 3}],
        [{"medicine": "Testol", "dosage": "5 mg", "frequency": "daily",
          "duration": 5, "instructions": ""}],
        [{"date": later(10).date().isoformat(), "remarks": "Review"}],
        "Synthetic flu", "")
    visit = book(world, 2)
    assert Appointments.update_appointment_status(visit, world["doc_id"], "APPROVED")
    return prescription_id, visit


def test_revoked_consent_closes_every_doctor_path(world):
    prescription_id, visit = make_history(world)
    pending = book(world, 3)
    doc, pid = world["doc_id"], world["pid"]
    with get_session() as session:
        medication_id = session.scalar(select(PrescriptionMedication.medication_id))

    def visible():
        return (
            DoctorRepository.get_doctor_patients(doc),
            Appointments.get_consultation_queue(doc),
            Appointments.get_pending_appointments(doc),
            Appointments.get_completed_consultations(doc),
            DoctorRepository.get_doctor_prescriptions(doc),
            DoctorRepository.get_prescription_by_provider(prescription_id, doc),
            DoctorRepository.get_prescription_medications(prescription_id, doc),
        )

    assert all(visible())
    assert AccessControl.for_patient(world["doctor"], pid).patient_id == pid

    revoke(world)

    assert not any(visible())
    assert not Appointments.is_approved_appointment(visit, doc)
    assert Workbench.start_consultation(visit, doc) is None
    assert status_of(visit) == "APPROVED"
    assert not Appointments.update_appointment_status(pending, doc, "APPROVED")
    assert not DoctorRepository.update_prescription_medication(
        prescription_id, medication_id, doc, "Changed", "1", "1", 1, "")
    for call in (lambda: AccessControl.for_patient(world["doctor"], pid),
                 lambda: HealthcareAssistant.ask(world["doctor"], "medications?", pid)):
        with pytest.raises(PermissionError):
            call()
    assert "ACCESS_DENIED" in actions(pid)
    # the patient keeps their own record
    assert AccessControl.for_patient(world["patient"]).patient_id == pid


def test_consent_is_per_doctor_and_booking_grants_it_again(world):
    for provider, hour in (("doc_id", 9), ("second_id", 10)):
        appointment = book(world, 1, provider, hour)
        assert Appointments.update_appointment_status(appointment, world[provider], "APPROVED")
    revoke(world)
    with pytest.raises(PermissionError):
        AccessControl.for_patient(world["doctor"], world["pid"])
    assert AccessControl.for_patient(world["second"], world["pid"])

    book(world, 4)
    assert AccessControl.for_patient(world["doctor"], world["pid"])
    with get_session() as session:
        assert len(session.scalars(select(Consent)).all()) == 2   # one per doctor


def test_expired_consent_denies_access(world):
    appointment = book(world)
    Appointments.update_appointment_status(appointment, world["doc_id"], "APPROVED")
    with get_session() as session, session.begin():
        session.scalar(select(Consent)).effective_until = datetime.now() - timedelta(1)
    with pytest.raises(PermissionError):
        AccessControl.for_patient(world["doctor"], world["pid"])


def test_symptoms_are_kept_with_severity_and_duration(world):
    make_history(world)
    with get_session() as session:
        assert session.scalar(select(Consultation.symptoms)) == (
            "Fever (severity: high, 3 days)")


# ------------------------------------------------------ cancel, reschedule

def test_cancel_frees_the_slot(world, monkeypatch):
    appointment = book(world)
    day = later(1).date().isoformat()
    assert "09:00" in Appointments.get_booked_slots(world["doc_id"], day)

    answer(monkeypatch, str(appointment), "Y")
    AppointmentService.cancel_appointment(world["patient"])

    assert status_of(appointment) == "CANCELLED"
    assert Appointments.get_booked_slots(world["doc_id"], day) == set()
    assert book(world) is not None


def test_reschedule_needs_new_approval(world, monkeypatch):
    appointment = book(world)
    Appointments.update_appointment_status(appointment, world["doc_id"], "APPROVED")

    answer(monkeypatch, str(appointment), "3", "1")     # third day from today, first slot
    AppointmentService.reschedule_appointment(world["patient"])

    with get_session() as session:
        row = session.get(Appointment, appointment)
        assert row.status == "PENDING" and row.approved_at is None
        assert row.appointment_date.date() == later(3).date()
    with pytest.raises(PermissionError):
        AccessControl.for_patient(world["doctor"], world["pid"])


def test_cannot_move_into_a_taken_slot(world):
    first, second = book(world, 1), book(world, 2)
    assert Appointments.reschedule_appointment(second, world["pid"], later(1)) is None
    assert status_of(first) == status_of(second) == "PENDING"


def test_only_own_future_open_appointments_can_change(world, monkeypatch):
    appointment = book(world)
    other = world["other_pid"]
    assert not Appointments.cancel_appointment(appointment, other)
    assert Appointments.reschedule_appointment(appointment, other, later(5)) is False
    answer(monkeypatch)                                   # nothing to choose from
    AppointmentService.cancel_appointment(world["other"])

    with get_session() as session, session.begin():
        session.get(Appointment, appointment).appointment_date = (
            datetime.now() - timedelta(1))
    assert not Appointments.cancel_appointment(appointment, world["pid"])
    assert Appointments.get_changeable_appointments(world["pid"]) == []


# ----------------------------------------------------------- notifications

def test_notifications_count_only_unread(world, monkeypatch, capsys):
    pid = world["pid"]
    assert DashboardRepository.get_unread_notifications(pid) == 0
    first = book(world, 1)
    second = book(world, 2)
    Appointments.update_appointment_status(first, world["doc_id"], "APPROVED")
    Appointments.update_appointment_status(second, world["doc_id"], "REJECTED")
    Appointments.cancel_appointment(first, pid)
    revoke(world)
    assert DashboardRepository.get_unread_notifications(pid) == 6
    assert DashboardRepository.get_unread_notifications(world["other_pid"]) == 0

    answer(monkeypatch, "")
    PatientRecordService.show_notifications(world["patient"])
    out = capsys.readouterr().out
    for title in ("Appointment requested", "Appointment approved",
                  "Appointment rejected", "Appointment cancelled", "Consent changed"):
        assert title in out
    assert DashboardRepository.get_unread_notifications(pid) == 0
    assert len(NotificationRepository.list_for_patient(pid)) == 6


def test_consultation_notifies_followup_and_completion(world):
    make_history(world)
    titles = [row[2] for row in NotificationRepository.list_for_patient(world["pid"])]
    assert "Follow-up scheduled" in titles and "Consultation completed" in titles


# ------------------------------------------------------------------- audit

def test_access_is_logged_and_shown_to_the_patient(world, monkeypatch, capsys):
    appointment = book(world)
    Appointments.update_appointment_status(appointment, world["doc_id"], "APPROVED")
    answer(monkeypatch, "", "", "")
    EhrService.view_ehr(world["doctor"], world["pid"])
    HealthcareAssistant.ask(world["doctor"], "SECRETWORD medications?", world["pid"])
    LabTrendService.show(world["doctor"], world["pid"])
    capsys.readouterr()

    PatientRecordService.show_access_history(world["patient"])
    out = capsys.readouterr().out
    for action in ("VIEW_EHR", "ASK_ASSISTANT", "VIEW_LAB_TRENDS", "CONSENT_CHANGE"):
        assert action in out
    assert "Dr. Doc Synthetic" in out and "SECRETWORD" not in out
    with pytest.raises(PermissionError):
        PatientRecordService.show_access_history(world["doctor"])


def test_record_is_not_shown_when_it_cannot_be_logged(world, monkeypatch, capsys):
    def fail(*args, **kwargs):
        raise RuntimeError("log unavailable")

    monkeypatch.setattr(AuditService, "record", staticmethod(fail))
    EhrService.view_ehr(world["patient"])
    out = capsys.readouterr().out
    assert "Unable to open" in out and "DEMOGRAPHICS" not in out
    with pytest.raises(RuntimeError):
        HealthcareAssistant.ask(world["patient"], "my blood group?")


# ------------------------------------------- confirmation, trends, export

def lab(value, day, name="HbA1c", quote=None):
    return {"name": name, "value": value, "unit": "%", "reference_range": "4.0 - 5.6",
            "date": day, "quote": quote or f"{name}: {value} %", "chunk_id": 1}


def add_extraction(world, *labs, name="report.pdf"):
    document_id = DocumentRepository.create_document(
        world["pid"], world["patient"]["user_id"], "LAB_REPORT", name,
        f"data/input/{name}", "application/pdf", 1, datetime(2026, 1, 1))
    ExtractionRepository.save(document_id, world["pid"], {
        "labs": list(labs), "method": "rules",
        "diagnoses": [{"name": "Synthetic anaemia", "quote": "Diagnosis: x"}]})
    return document_id


def decide(world, monkeypatch, *answers):
    answer(monkeypatch, *answers)
    PatientRecordService.review_values(world["patient"])


def test_patient_confirms_and_rejects_values(world, monkeypatch, capsys):
    document_id = add_extraction(world, lab("8.2", "2026-03-01"), lab("9.9", "2026-04-01"))
    # items are listed: diagnosis, lab 8.2, lab 9.9
    decide(world, monkeypatch, "2", "C", "2", "R", "")

    stored = ExtractionRepository.get_for_patient(world["pid"])[0]["labs"]
    assert [(i["value"], i.get("verification")) for i in stored] == [("8.2", "CONFIRMED")]
    everything = ExtractionRepository.get_for_patient(world["pid"], include_rejected=True)
    assert [i["verification"] for i in everything[0]["labs"]] == ["CONFIRMED", "REJECTED"]
    assert {"VALUE_CONFIRMED", "VALUE_REJECTED"} <= set(actions(world["pid"]))

    records = KnowledgeRepository.records_for(AccessControl.identify(world["patient"]))
    texts = [r["text"] for r in records if r["type"] == "extracted_lab"]
    assert len(texts) == 1 and texts[0].startswith("Patient-confirmed lab")

    capsys.readouterr()
    EhrService.show_extracted_data(world["pid"])
    shown = capsys.readouterr().out
    assert "patient-confirmed" in shown and "9.9" not in shown

    # reprocessing the same document keeps both decisions
    ExtractionRepository.save(document_id, world["pid"], {
        "labs": [lab("8.2", "2026-03-01"), lab("9.9", "2026-04-01"),
                 lab("7.0", "2026-05-01")], "method": "rules"})
    again = ExtractionRepository.get_for_patient(world["pid"])[0]["labs"]
    assert [(i["value"], i.get("verification")) for i in again] == [
        ("8.2", "CONFIRMED"), ("7.0", None)]


def test_cannot_decide_on_another_patients_value(world):
    add_extraction(world, lab("8.2", "2026-03-01"))
    extraction_id = ExtractionRepository.get_for_patient(world["pid"])[0]["extraction_id"]
    with pytest.raises(PermissionError):
        ExtractionRepository.set_verification(
            world["other_pid"], extraction_id, "labs", 0, "REJECTED")
    with pytest.raises(PermissionError):
        PatientRecordService.review_values(world["doctor"])


def test_lab_trends(world, monkeypatch, capsys):
    assert LabTrendService.trends(world["pid"]) == []
    add_extraction(world, lab("8.2", "2026-03-01"), name="march.pdf")
    add_extraction(world, lab("6.1", "2026-06-01", name="hba1c"), name="june.pdf")
    add_extraction(world, lab("8.2", "2026-03-01"), name="copy.pdf")   # duplicate
    add_extraction(world, lab("positive", "2026-06-01", name="Antibody"), name="x.pdf")

    [trend] = LabTrendService.trends(world["pid"])
    assert [p["value"] for p in trend["points"]] == [8.2, 6.1]
    assert [p["outside"] for p in trend["points"]] == ["high", "high"]
    assert trend["change"] == -2.1

    answer(monkeypatch, "")
    LabTrendService.show(world["patient"])
    assert "Latest change: down 2.1" in capsys.readouterr().out
    LabTrendService.show(world["patient"], world["other_pid"])
    assert "Access denied" in capsys.readouterr().out


def test_export_health_summary(world, monkeypatch):
    add_extraction(world, lab("8.2", "2026-03-01"), lab("9.9", "2026-04-01"))
    decide(world, monkeypatch, "3", "R", "")
    make_history(world)

    path = HealthSummaryService.export(world["patient"])

    with pymupdf.open(path) as document:
        text = "".join(page.get_text() for page in document)
    for expected in ("Health Summary", "Alpha Synthetic", "HbA1c 8.2 %", "unverified",
                     "Synthetic flu", "Testol", "COMPLETED"):
        assert expected in text
    assert "HbA1c 9.9" not in text and "Beta" not in text
    assert "EXPORT_SUMMARY" in actions(world["pid"])
    with pytest.raises(PermissionError):
        HealthSummaryService.export(world["doctor"])

# ------------------------------------------------- prescriptions and courses

def test_prescription_update_reaches_medication_history(world):
    prescription_id, _ = make_history(world)
    with get_session() as session:
        medication_id = session.scalar(select(PrescriptionMedication.medication_id))
    assert DoctorRepository.update_prescription_medication(
        prescription_id, medication_id, world["doc_id"], "Testol", "10 mg",
        "twice daily", 30, "After food")
    [history] = EhrRepository.get_medication_history(world["pid"])
    assert (history["dosage"], history["frequency"], history["duration_days"]) == (
        "10 mg", "twice daily", 30)


def test_status_follows_dates():
    today = date.today()
    assert medication_status("ACTIVE", today - timedelta(days=10), 5) == "COMPLETED"
    assert medication_status("ACTIVE", today, 5) == "ACTIVE"
    assert medication_status("DISCONTINUED", today - timedelta(days=10), 5) == "DISCONTINUED"
    assert followup_status("SCHEDULED", today - timedelta(days=1)) == "PAST"
    assert followup_status("SCHEDULED", today) == "SCHEDULED"


def test_medications_screen(world, monkeypatch, capsys):
    make_history(world)
    answer(monkeypatch, "")
    PatientRecordService.show_medications(world["patient"])
    out = capsys.readouterr().out
    current = out.split("Current medicines")[1].split("Finished or stopped")[0]
    assert "Testol" in current and "until" in current
    assert "Review" in out.split("Upcoming follow-ups")[1].split("Past follow-ups")[0]
    with pytest.raises(PermissionError):
        PatientRecordService.show_medications(world["doctor"])


# ---------------------------------------------------------------- workflow

def approved(world, hour=9):
    appointment = book(world, hour=hour)
    assert Appointments.update_appointment_status(appointment, world["doc_id"], "APPROVED")
    return appointment


def test_consultation_can_be_left_and_resumed(world, monkeypatch, capsys):
    appointment = approved(world)
    answer(monkeypatch, str(appointment), "1", "", "Cough", "mild", "2", "7", "8", "y")
    AppointmentService.start_consultation(world["doctor"])
    out = capsys.readouterr().out
    assert "This field is required" in out and "Set a diagnosis" in out
    assert status_of(appointment) == "APPROVED"

    # interrupted: the appointment stays CONSULTING and can be opened again
    assert Workbench.start_consultation(appointment, world["doc_id"])
    assert Appointments.get_consultation_queue(world["doc_id"])
    assert Appointments.is_approved_appointment(appointment, world["doc_id"])
    assert Workbench.start_consultation(appointment, world["doc_id"])
    assert not Workbench.leave_consultation(appointment, world["second_id"])


def test_past_request_can_only_be_rejected(world):
    appointment = book(world)
    with get_session() as session, session.begin():
        session.get(Appointment, appointment).appointment_date = later(-1)
    assert not Appointments.update_appointment_status(appointment, world["doc_id"], "APPROVED")
    assert Appointments.update_appointment_status(appointment, world["doc_id"], "REJECTED")


def test_patient_cannot_be_in_two_places(world):
    book(world)
    with pytest.raises(BookingError):
        book(world, provider="second_id")
    other = book(world, provider="second_id", hour=10)
    with pytest.raises(BookingError):
        Appointments.reschedule_appointment(other, world["pid"], later(1, 9))
    assert Appointments.reschedule_appointment(other, world["pid"], later(1, 11))


def test_login_errors_hide_internal_text(world, monkeypatch):
    def fail(*args):
        raise RuntimeError("secret table name")

    monkeypatch.setattr(AuthRepository, "get_login_credentials", staticmethod(fail))
    ok, message = AuthService.login("a@b.test", "x")
    assert not ok and "secret" not in message


# ----------------------------------------- doctor notifications, availability

def test_doctor_is_told_about_appointment_changes(world, monkeypatch, capsys):
    appointment = book(world)
    assert Appointments.reschedule_appointment(appointment, world["pid"], later(2))
    assert Appointments.cancel_appointment(appointment, world["pid"])
    assert DoctorSelfService.unread_count(world["doctor"]) == 3
    assert DoctorSelfService.unread_count(world["second"]) == 0

    patient_titles = [r[2] for r in NotificationRepository.list_for_patient(world["pid"])]
    assert "New appointment request" not in patient_titles
    answer(monkeypatch, "")
    DoctorSelfService.show_notifications(world["doctor"])
    out = capsys.readouterr().out
    assert "New appointment request" in out and "Synthetic reason" not in out
    assert DoctorSelfService.unread_count(world["doctor"]) == 0
    with pytest.raises(PermissionError):
        DoctorSelfService.show_notifications(world["patient"])


def test_availability_limits_booking(world, monkeypatch, capsys):
    book(world, 1, hour=9)
    day = later(2).date()
    answer(monkeypatch, "2", "2,3", "3", day.isoformat(), "5")
    DoctorSelfService.availability_menu(world["doctor"])
    assert "1 upcoming appointment(s) fall outside" in capsys.readouterr().out
    stored = AvailabilityRepository.get(world["doc_id"])
    assert stored["slots"] == ["10:00", "11:00"] and stored["leave"] == [day.isoformat()]

    for when in (later(3, 9), later(2, 10)):          # off hours, leave
        with pytest.raises(BookingError):
            Appointments.create_appointment_with_consent(
                world["pid"], world["doc_id"], when, "x")
    assert Appointments.create_appointment_with_consent(
        world["pid"], world["doc_id"], later(3, 10), "x")

    answer(monkeypatch, "1", "1")
    chosen = AppointmentService.choose_slot(world["doc_id"])
    shown = capsys.readouterr().out
    assert day.isoformat() not in shown and "09:00" not in shown.split("AVAILABLE SLOTS")[1]
    assert chosen.strftime("%H:%M") in ("10:00", "11:00")
    # another doctor keeps the default hours
    assert AvailabilityRepository.get(world["second_id"])["slots"][0] == "09:00"


# ----------------------------------------------------------- column upgrade

def test_existing_database_gets_new_columns(db):
    make_doctor("doc", 1)
    schema = database.SCHEMA_FILE.read_text(encoding="utf-8")
    schema = re.sub(r"\s*availability TEXT,", "", schema)
    schema = re.sub(r"\s*provider_id INTEGER REFERENCES providers\(provider_id\),", "", schema)
    database.engine.dispose()
    config.DATABASE_PATH.unlink()
    old = sqlite3.connect(config.DATABASE_PATH)
    schema = re.sub(r"-- Patients waiting.*?;\s*$", "", schema, flags=re.S)
    old.executescript(schema)
    old.execute("INSERT INTO providers (first_name, last_name, license_number) "
                "VALUES ('Old', 'Doctor', 'OLD1')")
    old.commit()
    old.close()

    database.initialize_system()
    database.initialize_system()           # second run changes nothing
    check = sqlite3.connect(config.DATABASE_PATH)
    [provider] = check.execute(
        "SELECT first_name, availability FROM providers").fetchall()
    check.close()
    assert provider == ("Old", None)
    assert NotificationRepository.count_unread_for_provider(1) == 0
    assert WaitlistRepository.list_for_patient(1) == []

