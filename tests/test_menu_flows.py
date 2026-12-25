"""Drive the real console menus from registration data through login."""
import builtins

import pytest

from conftest import reset_database
from menus.login_menu import login_menu
from repository.auth_repository import AuthRepository
from services.auth_service import AuthService
from utils import config
from utils.helpers import Helpers

PASSWORD = "Synthetic@123"


@pytest.fixture(scope="module")
def accounts():
    assert "healthcare_tests_" in str(config.DATABASE_PATH)
    reset_database()
    hashed = AuthService.create_password_hash(PASSWORD)
    AuthRepository.register_patient(
        "menu_patient", "menupatient@e2e.test", hashed, None, "Menu", "Patient",
        "9300000001", None, None, None, "Contact", "9000000000", "OTHER", "A+")
    AuthRepository.register_doctor(
        "menu_doctor", "menudoctor@e2e.test", hashed, "Menu", "Doctor", 1,
        "LICMENU1", 1, "9300000002", 3)
    AuthRepository.register_organization(
        "menu_org", "menuorg@e2e.test", hashed, "Menu Hospital", "Contact",
        "9300000003", "Street")


def run(monkeypatch, capsys, email, answers):
    queue = iter([email, *answers])
    monkeypatch.setattr(builtins, "input", lambda *_: next(queue))
    monkeypatch.setattr(Helpers, "masked_input", staticmethod(lambda *_: PASSWORD))
    login_menu()
    assert next(queue, None) is None, "menu ended before all input was used"
    return capsys.readouterr().out


def test_patient_portal(accounts, monkeypatch, capsys):
    out = run(monkeypatch, capsys, "menupatient@e2e.test", [
        "1", "",                                    # dashboard
        "3", "",                                    # timeline
        "4", "",                                    # EHR
        "5", "9",                                   # documents, back
        "9", "What medications am I taking?", "",  # assistant
        "14"])                                       # logout
    for expected in ("Login Successful", "UNIFIED ELECTRONIC HEALTH RECORD",
                     "AI ASSISTANT",
                     "do not contain sufficient information", "Logout Successful"):
        assert expected in out
    assert "Unable to" not in out


def test_doctor_portal(accounts, monkeypatch, capsys):
    out = run(monkeypatch, capsys, "menudoctor@e2e.test", ["5", "6", "", "7", "5", "8"])
    assert "No patients are assigned to you." in out and "Logout Successful" in out


def test_organization_portal(accounts, monkeypatch, capsys):
    out = run(monkeypatch, capsys, "menuorg@e2e.test",
              ["5", "Give me an organization summary", "", "6"])
    assert "active doctors: 0" in out and "Logout Successful" in out


def test_unknown_email_returns_at_once(accounts, monkeypatch, capsys):
    out = run(monkeypatch, capsys, "nobody@e2e.test", [])
    assert "Account not found" in out and "Remaining attempts" not in out


def test_new_patient_menu_entries(accounts, monkeypatch, capsys):
    out = run(monkeypatch, capsys, "menupatient@e2e.test", [
        "2", "3", "4", "5", "6",     # appointments: cancel, reschedule, waitlist, back
        "7", "1", "3",               # consents
        "10", "",                    # medications and follow-ups
        "11", "",                    # notifications
        "13",                        # export
        "12", "",                    # who accessed my records
        "14"])
    for expected in ("No upcoming appointments to cancel",
                     "No upcoming appointments to reschedule", "not on any waitlist", "NOTIFICATIONS",
                     "MEDICATIONS AND FOLLOW-UPS", "Health summary saved to", "EXPORT_SUMMARY", "Logout Successful"):
        assert expected in out
    assert "could not be completed" not in out
