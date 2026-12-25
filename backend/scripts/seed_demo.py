"""
Fictional people and records for a demonstration, created through the API so
every rule applies. Runs once; refuses in production.

Accounts (password Meridian-Demo-1): patient, doctor, cardiologist, nurse,
coordinator, caregiver, pharmacist, admin and newdoctor, all @demo.local
"""
import io
import os
from datetime import date, timedelta

import _bootstrap  # noqa: F401

os.environ.update(RATE_LIMITS="false", RUN_WORKER="false")
from app.core import config  # noqa: E402

config.RATE_LIMITS = config.RUN_WORKER = False
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.api.v1.auth import Account, create_user  # noqa: E402
from app.main import app  # noqa: E402
from app.models.web import StaffProfile  # noqa: E402
from app.workers import jobs  # noqa: E402
from database import SessionLocal  # noqa: E402
from models.user import User  # noqa: E402

PASSWORD = "Meridian-Demo-1"
TODAY = date.today()


class Person:
    def __init__(self, name):
        self.client = TestClient(app)
        self.name = name

    def __call__(self, method, path, body=None, **options):
        response = self.client.request(method, "/api/v1" + path, json=body, **options)
        if response.status_code >= 300:
            raise SystemExit(f"{self.name}: {method} {path}: {response.status_code} {response.text}")
        return response.json() if response.content else None

    def start(self, token):
        self.client.headers["Authorization"] = f"Bearer {token}"
        self.me = self("GET", "/auth/me")
        return self

    def login(self):
        return self.start(self("POST", "/auth/login", {
            "email": f"{self.name}@demo.local", "password": PASSWORD})["access_token"])

    def register(self, kind, first, last, **fields):
        return self.start(self("POST", f"/auth/register/{kind}", {
            "email": f"{self.name}@demo.local", "password": PASSWORD, "first_name": first,
            "last_name": last, **fields})["access_token"])


def lab_report(when, rows):
    from reportlab.pdfgen import canvas
    buffer = io.BytesIO()
    page = canvas.Canvas(buffer)
    lines = ["SYNTHETIC SAMPLE - fictional data, not a real patient.", "Demo Diagnostics",
             "Laboratory Report", f"Report Date: {when:%d/%m/%Y}", "", *rows]
    for i, line in enumerate(lines):
        page.drawString(60, 780 - i * 22, line)
    page.save()
    return buffer.getvalue()


def main():
    if config.PRODUCTION:
        raise SystemExit("Demo data is not allowed in production.")
    with SessionLocal() as db, db.begin():
        if db.scalar(select(User.user_id).where(User.email == "admin@demo.local")):
            print("Demo data is already there.")
            return
        account = Account(email="admin@demo.local", password=PASSWORD, first_name="Imran",
                          last_name="Qureshi")
        user = create_user(db, account, "ADMIN")
        db.add(StaffProfile(user_id=user.user_id, first_name="Imran", last_name="Qureshi"))
    admin = Person("admin").login()
    ids = {s["name"]: s["id"] for s in admin("GET", "/directory/specialties")}
    for name, first, last, role in (("nurse", "Lena", "Thomas", "NURSE"),
                                    ("coordinator", "Marcus", "Bell", "CARE_COORDINATOR"),
                                    ("pharmacist", "Nadia", "Fernandes", "PHARMACIST")):
        admin("POST", "/admin/users", {"email": f"{name}@demo.local", "password": PASSWORD,
                                       "first_name": first, "last_name": last, "role": role})

    def add_doctor(name, first, last, specialty, licence, years=None):
        admin("POST", "/admin/doctors", {
            "email": f"{name}@demo.local", "password": PASSWORD, "first_name": first,
            "last_name": last, "specialty_id": ids[specialty], "license_number": licence,
            "years_of_experience": years})
        return Person(name).login()
    doctor = add_doctor("doctor", "Elena", "Marsh", "PHYSICIAN", "DEMO-1001", 14)
    heart = add_doctor("cardiologist", "Tomas", "Lindqvist", "CARDIOLOGIST", "DEMO-1002", 19)
    add_doctor("newdoctor", "Hana", "Sato", "NEUROLOGIST", "DEMO-1003")
    for person in (doctor, heart):
        admin("POST", f"/admin/users/{person.me['user_id']}/verification", {"status": "VERIFIED"})
    caregiver = Person("caregiver").register("caregiver", "Arjun", "Rao")
    patient = Person("patient").register(
        "patient", "Kavya", "Rao", date_of_birth="1979-08-14", gender="FEMALE", blood_group="B+",
        allergies="Penicillin", medical_history="Migraine since 2012. Hypertension.",
        emergency_contact_name="Arjun Rao", emergency_contact_phone="+91 90000 00001")
    pid = patient.me["patient_id"]

    def book(who, day, time, reason):
        return patient("POST", "/appointments", {
            "provider_id": who.me["provider_id"], "day": str(TODAY + timedelta(days=day)),
            "time": time, "reason": reason, "consent": True})["appointment_id"]
    first = book(doctor, 1, "09:00", "Tired and thirsty for two weeks")
    doctor("POST", f"/appointments/{first}/decision", {"status": "APPROVED"})

    def upload(name, data, kind, **fields):
        patient("POST", f"/patients/{pid}/documents", data={"type": kind, **fields},
                files={"file": (name, data)})
    results = [(720, 8.4, 171, 0.9, 162, 13.1), (450, 7.9, 148, 0.9, 149, 13.0),
               (200, 7.1, 131, 1.0, 128, 13.4), (18, 6.4, 112, 1.0, 104, 13.6)]
    for ago, a1c, glucose, creatinine, ldl, hb in results:
        when = TODAY - timedelta(days=ago)
        upload(f"Lab report {when:%b %Y}.pdf", lab_report(when, [
            f"HbA1c {a1c} % 4.0 - 5.6", f"Fasting Glucose {glucose} mg/dL 70 - 99",
            f"Creatinine {creatinine} mg/dL 0.6 - 1.1", f"LDL Cholesterol {ldl} mg/dL 0 - 130",
            f"Hemoglobin {hb} g/dL 12.0 - 15.5", "Blood Pressure 132/84 mmHg"]),
            "LAB_REPORT", document_date=str(when))
    samples = config.PROJECT_ROOT / "data" / "input" / "sprint2"
    for name, kind in (("Consultation_Notes.docx", "OTHER"), ("Prescription_Report.pdf", "PRESCRIPTION")):
        upload(name, (samples / name).read_bytes(), kind, description="Sample file from the project")
    while jobs.run_next():
        pass
    # The doctor reviews the older reports; the latest one is left waiting.
    latest = max(d["document_id"] for d in patient("GET", f"/patients/{pid}/documents")["items"]
                 if d["file_name"].startswith("Lab"))
    for group in doctor("GET", "/clinical-intelligence/queue"):
        for item in group["items"]:
            if item["document_name"].startswith("Lab") and item["document_id"] != latest:
                doctor("POST", f"/patients/{pid}/extractions/{item['extraction_id']}/review", {
                    "category": item["category"], "index": item["index"], "decision": "APPROVED"})

    doctor("POST", f"/consultations/start/{first}")
    done = doctor("POST", f"/consultations/{first}/complete", {
        "diagnosis": "Type 2 diabetes mellitus", "notes": "Discussed diet and daily walking.",
        "symptoms": [{"symptom_name": "Fatigue", "severity": "Moderate", "duration": 14},
                     {"symptom_name": "Increased thirst", "duration": 14}],
        "medications": [{"medicine": "Metformin", "dosage": "500 mg", "frequency": "Twice daily",
                         "duration_days": 90, "instructions": "With meals"}],
        "followups": [{"date": str(TODAY + timedelta(days=2)), "remarks": "Bring glucose readings"}]})
    draft = done["prescription_draft_id"]
    waiting = doctor("GET", f"/prescription-drafts?patient_id={pid}")[0]["needs_override"]
    doctor("POST", f"/prescription-drafts/{draft}/approve",
           {"override_reason": "Same medicine as in the uploaded record"} if waiting else {})
    for title in ("Migraine",):
        doctor("POST", f"/patients/{pid}/facts", {"category": "diagnosis", "name": title,
                                                  "observed_on": "2012-06-01"})
    doctor("POST", f"/patients/{pid}/care-plans", {
        "title": "Lower HbA1c below 6.5 %", "goal": "Medication, diet and 30 minutes of walking a day"})
    doctor("POST", f"/patients/{pid}/referrals", {
        "specialty_id": ids["CARDIOLOGIST"], "to_provider_id": heart.me["provider_id"],
        "reason": "Hypertension with occasional palpitations", "priority": "HIGH"})
    # News since the visit: a better result, a healed injury and a new complaint.
    doctor("POST", f"/patients/{pid}/facts", {
        "category": "lab", "name": "Fasting Glucose", "observed_on": str(TODAY),
        "details": {"value": "101", "unit": "mg/dL", "reference_range": "70 - 99"}})
    ankle = doctor("POST", f"/patients/{pid}/facts", {
        "category": "diagnosis", "name": "Sprained ankle",
        "observed_on": str(TODAY - timedelta(days=200))})["fact_id"]
    doctor("POST", f"/patients/{pid}/facts/{ankle}/correct", {"reason": "Healed", "status": "RESOLVED"})
    patient("POST", f"/patients/{pid}/symptom-analysis", {
        "symptoms": "It clicks when I climb stairs",
        "places": [{"region": "knee", "side": "LEFT", "severity": "MODERATE"}]})
    link = doctor("POST", f"/patients/{pid}/care-team", {"email": "nurse@demo.local"})["link_id"]
    patient("POST", f"/consents/people/{link}/decision", {"accept": True})
    doctor("POST", f"/patients/{pid}/care-team", {"email": "coordinator@demo.local"})
    patient("POST", "/consents/caregivers", {"email": "caregiver@demo.local", "relationship": "Brother",
                                             "scopes": ["VIEW", "UPLOAD"], "confirm": True})
    caregiver("GET", f"/patients/{pid}/twin")
    second = book(doctor, 3, "10:00", "Review of blood sugar")
    doctor("POST", f"/appointments/{second}/decision", {"status": "APPROVED"})
    book(doctor, 5, "14:00", "Headache follow-up")
    jobs.send_reminders()
    print(f"Demo data ready. Sign in as patient@demo.local or doctor@demo.local, password {PASSWORD}")


if __name__ == "__main__":
    main()
