"""Creates synthetic people through the API itself."""
import io
import itertools
from datetime import date, timedelta

from fastapi.testclient import TestClient

PASSWORD = "Synthetic-Pass-1"
_numbers = itertools.count(1)


class Person:
    def __init__(self, client, email, token):
        self.client, self.email = client, email
        self.headers = {"Authorization": f"Bearer {token}"}
        self.me = self.get("/auth/me").json()
        self.patient_id, self.provider_id = self.me["patient_id"], self.me["provider_id"]

    def call(self, method, path, **options):
        return self.client.request(method, "/api/v1" + path, headers=self.headers, **options)

    def get(self, path, **o):
        return self.call("GET", path, **o)

    def post(self, path, json=None, **o):
        return self.call("POST", path, json=json, **o)

    def put(self, path, json=None, **o):
        return self.call("PUT", path, json=json, **o)

    def patch(self, path, json=None, **o):
        return self.call("PATCH", path, json=json, **o)

    def delete(self, path, **o):
        return self.call("DELETE", path, **o)


def ok(response, status=None):
    assert response.status_code < 300 if status is None else response.status_code == status, (
        response.status_code, response.text[:500])
    return response.json() if response.content else None


def pdf(*lines):
    from reportlab.pdfgen import canvas
    buffer = io.BytesIO()
    page = canvas.Canvas(buffer)
    for i, line in enumerate(("SYNTHETIC SAMPLE - fictional data, not a real patient.", *lines)):
        page.drawString(60, 780 - i * 20, line)
    page.save()
    return buffer.getvalue()


LAB_LINES = ("Laboratory Report", "Report Date: 12/03/2026", "",
             "HbA1c 7.9 % 4.0 - 5.6", "Fasting Glucose 148 mg/dL 70 - 99",
             "Diagnosis: Type 2 diabetes mellitus", "Allergies: Penicillin",
             "Tab Metformin 500 mg twice daily for 30 days")


class World:
    def __init__(self, client):
        self.client = client
        self._admin = None

    def _register(self, kind, email, **fields):
        n = next(_numbers)
        body = {"email": email or f"{kind}{n}@test.local", "password": PASSWORD,
                "first_name": kind.title(), "last_name": f"Synthetic{n}", **fields}
        # A client of its own, so people do not share cookies.
        own = TestClient(self.client.app, raise_server_exceptions=False)
        data = ok(own.post(f"/api/v1/auth/register/{kind}", json=body), 201)
        return Person(own, body["email"], data["access_token"])

    def patient(self, email=None, **fields):
        return self._register("patient", email, **{
            "date_of_birth": "1980-05-01", "gender": "FEMALE", "blood_group": "O+", **fields})

    def caregiver(self):
        return self._register("caregiver", None)

    def doctor(self, specialty="PHYSICIAN", verified=True):
        ids = {s["name"]: s["id"] for s in self.client.get("/api/v1/directory/specialties").json()}
        n = next(_numbers)
        email = f"doctor{n}@test.local"
        ok(self.admin.post("/admin/doctors", {
            "email": email, "password": PASSWORD, "first_name": "Doctor",
            "last_name": f"Synthetic{n}", "specialty_id": ids[specialty],
            "license_number": f"LIC-{n:05d}"}), 201)
        doctor = self.login(email)
        if verified:
            ok(self.admin.post(f"/admin/users/{doctor.me['user_id']}/verification",
                               {"status": "VERIFIED"}))
        doctor.specialty_id = ids[specialty]
        return doctor

    @property
    def admin(self):
        if self._admin is None:
            from app.api.v1.auth import Account, create_user
            from app.models.web import StaffProfile
            from database import SessionLocal
            email = f"admin{next(_numbers)}@test.local"
            with SessionLocal() as db, db.begin():
                user = create_user(db, Account(email=email, password=PASSWORD, first_name="Ada",
                                               last_name="Admin"), "ADMIN")
                db.add(StaffProfile(user_id=user.user_id, first_name="Ada", last_name="Admin"))
            self._admin = self.login(email)
        return self._admin

    def login(self, email, password=PASSWORD):
        own = TestClient(self.client.app, raise_server_exceptions=False)
        data = ok(own.post("/api/v1/auth/login", json={"email": email, "password": password}))
        return Person(own, email, data["access_token"])

    def staff(self, role):
        email = f"staff{next(_numbers)}@test.local"
        ok(self.admin.post("/admin/users", {"email": email, "password": PASSWORD, "role": role,
                                            "first_name": "Staff", "last_name": "Member"}), 201)
        return self.login(email)

    def book(self, patient, doctor, days=1, time="09:00", approve=True):
        appointment = ok(patient.post("/appointments", {
            "provider_id": doctor.provider_id, "day": str(date.today() + timedelta(days=days)),
            "time": time, "reason": "Synthetic visit", "consent": True}), 201)["appointment_id"]
        if approve:
            ok(doctor.post(f"/appointments/{appointment}/decision", {"status": "APPROVED"}))
        return appointment

    def upload(self, person, patient_id, data=None, name="report.pdf", kind="LAB_REPORT"):
        return person.post(f"/patients/{patient_id}/documents", data={"type": kind},
                           files={"file": (name, data or pdf(*LAB_LINES))})

    @staticmethod
    def work():
        from app.workers import jobs
        while jobs.run_next():
            pass
