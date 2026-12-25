"""Appointment flows through the console service, against a real database."""
import builtins

import pytest
from sqlalchemy import select

from conftest import make_doctor, make_patient
from database import get_session
from models.repository_entities import Appointment
from services.appointment_service import AppointmentService as Service


@pytest.fixture
def people(db):
    return make_patient(), make_doctor()


def answer(monkeypatch, *values):
    queue = iter(values)
    monkeypatch.setattr(builtins, "input", lambda *_: next(queue))


def statuses():
    with get_session() as session:
        return session.scalars(select(Appointment.status)).all()


def specialty_number():
    return str([row[0] for row in Service.get_specialties()].index(1) + 1)


def book(monkeypatch, patient, date="1", slot="1", consent="YES"):
    answer(monkeypatch, specialty_number(), "1", date, slot, "Synthetic headache", consent)
    Service.create_appointment(patient)


def test_specialties_and_doctors(people):
    assert len(Service.get_specialties()) == 10
    assert Service.get_doctors_by_specialty(1)[0][1] == "Doc"
    assert Service.get_all_physicians()[0][3] == "PHYSICIAN"
    assert Service.get_recommended_physicians() == Service.get_all_physicians()


def test_recommended_physicians_empty(db):
    assert Service.get_recommended_physicians() == []


def test_choose_physician(people, monkeypatch):
    answer(monkeypatch, specialty_number(), "1")
    assert Service.choose_physician()[1] == "Doc"


@pytest.mark.parametrize("values", [("0",), ("x",), ("99",)])
def test_choose_physician_invalid(people, monkeypatch, values):
    answer(monkeypatch, *values)
    assert Service.choose_physician() is None


def test_booking(people, monkeypatch, capsys):
    patient, _ = people
    book(monkeypatch, patient)
    assert statuses() == ["PENDING"]
    Service.view_appointments(patient)
    assert "Synthetic headache" in capsys.readouterr().out


def test_booking_requires_consent(people, monkeypatch):
    book(monkeypatch, people[0], consent="NO")
    assert statuses() == []


def test_view_appointments_without_records(people, monkeypatch, capsys):
    patient, doctor = people
    Service.view_appointments(patient)
    Service.view_appointments(doctor)
    out = capsys.readouterr().out
    assert "No appointments found" in out and "Patient not found" in out


def test_pending_appointments_requires_doctor(people):
    assert Service.view_pending_appointments(people[0]) == []


def test_accept_then_queue(people, monkeypatch, capsys):
    patient, doctor = people
    book(monkeypatch, patient)
    assert len(Service.view_pending_appointments(doctor)) == 1
    answer(monkeypatch, "abc")
    Service.accept_appointment(doctor)
    assert statuses() == ["PENDING"]
    answer(monkeypatch, "1")
    Service.accept_appointment(doctor)
    assert statuses() == ["APPROVED"]
    assert len(Service.view_consultation_queue(doctor)) == 1


def test_reject(people, monkeypatch):
    patient, doctor = people
    book(monkeypatch, patient)
    answer(monkeypatch, "1")
    Service.reject_appointment(doctor)
    assert statuses() == ["REJECTED"]
    assert Service.view_consultation_queue(doctor) == []


def test_queue_without_doctor_profile(people):
    assert Service.view_consultation_queue(people[0]) == []


def test_start_consultation_opens_workbench(people, monkeypatch):
    patient, doctor = people
    book(monkeypatch, patient)
    answer(monkeypatch, "1")
    Service.accept_appointment(doctor)
    started = []
    monkeypatch.setattr(
        "services.consultation_workbench_service."
        "ConsultationWorkbenchService.start_consultation",
        lambda user, appointment_id: started.append(appointment_id))
    answer(monkeypatch, "1")
    Service.start_consultation(doctor)
    assert started == [1]
