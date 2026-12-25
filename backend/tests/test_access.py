"""Role, object-level and consent checks."""
from helpers import ok

from database import SessionLocal
from models.document_entities import AuditLog


def test_patients_are_isolated(world):
    a, b = world.patient(), world.patient()
    for path in ("twin", "timeline", "documents", "notes", "prescriptions", "symptom-analysis"):
        assert a.get(f"/patients/{b.patient_id}/{path}").status_code == 403, path
    assert ok(a.get("/patients"))["total"] == 1
    assert a.get("/patients/999999/twin").status_code == 403
    with SessionLocal() as db:
        assert db.query(AuditLog).filter_by(user_id=a.me["user_id"], patient_id=b.patient_id,
                                            action="ACCESS_DENIED").count() == 6


def test_doctor_needs_verification_relationship_and_consent(world):
    patient, doctor = world.patient(), world.doctor()
    twin = f"/patients/{patient.patient_id}/twin"
    assert doctor.get(twin).status_code == 403
    world.book(patient, doctor, approve=False)
    assert doctor.get(twin).status_code == 403  # not accepted yet
    world.book(patient, doctor, time="10:00")
    ok(doctor.get(twin))
    consent = ok(patient.get("/consents"))["doctors"][0]["consent_id"]
    ok(patient.post(f"/consents/{consent}/revoke"))
    assert doctor.get(twin).status_code == 403
    assert ok(doctor.get("/patients"))["total"] == 0
    hidden = ok(doctor.get("/appointments"))["items"][0]
    assert hidden["reason"] is None and hidden["consent"] is False


def test_unverified_doctor_sees_nothing_and_cannot_be_booked(world):
    patient, doctor = world.patient(), world.doctor(verified=False)
    assert doctor.get("/clinical-intelligence/queue").status_code == 403
    response = patient.post("/appointments", {"provider_id": doctor.provider_id, "day": "2030-01-01",
                                              "time": "09:00", "reason": "x", "consent": True})
    assert response.status_code == 404
    listed = ok(patient.get("/directory/providers"))
    assert doctor.provider_id not in {d["provider_id"] for d in listed}


def test_admin_cannot_read_clinical_data(world):
    patient = world.patient()
    for path in ("twin", "documents", "timeline"):
        assert world.admin.get(f"/patients/{patient.patient_id}/{path}").status_code == 403


def test_only_admins_use_admin_endpoints(world):
    people = [world.patient(), world.doctor(), world.staff("NURSE"), world.caregiver()]
    for person in people:
        for path in ("users", "roles", "audit", "consents", "health", "jobs", "errors", "analytics",
                     "laboratories"):
            assert person.get(f"/admin/{path}").status_code == 403, (person.me["role"], path)


def test_caregiver_scopes(world):
    patient, caregiver = world.patient(), world.caregiver()
    twin = f"/patients/{patient.patient_id}/twin"
    assert caregiver.get(twin).status_code == 403
    invite = {"email": caregiver.email, "relationship": "Daughter", "scopes": ["VIEW"],
              "confirm": True}
    link = ok(patient.post("/consents/caregivers", invite), 201)["link_id"]
    ok(caregiver.get(twin))
    assert world.upload(caregiver, patient.patient_id).status_code == 403
    assert caregiver.post("/copilot/conversations",
                          {"patient_id": patient.patient_id}).status_code == 403
    ok(patient.post(f"/consents/people/{link}/revoke"))
    assert caregiver.get(twin).status_code == 403
    ok(patient.post("/consents/caregivers", {**invite, "scopes": ["VIEW", "UPLOAD"]}), 201)
    ok(world.upload(caregiver, patient.patient_id), 201)


def test_care_team_needs_patient_approval(world):
    patient, doctor, nurse = world.patient(), world.doctor(), world.staff("NURSE")
    world.book(patient, doctor)
    link = ok(doctor.post(f"/patients/{patient.patient_id}/care-team", {"email": nurse.email}),
              201)["link_id"]
    assert nurse.get(f"/patients/{patient.patient_id}/twin").status_code == 403
    ok(patient.post(f"/consents/people/{link}/decision", {"accept": True}))
    ok(nurse.get(f"/patients/{patient.patient_id}/twin"))
    assert nurse.post(f"/patients/{patient.patient_id}/facts",
                      {"category": "allergy", "name": "Latex"}).status_code == 403


def test_permissions_can_be_switched_off_but_not_beyond_the_ceiling(world):
    nurse = world.staff("NURSE")
    ok(nurse.get("/followups"))
    change = {"role": "NURSE", "permission": "followup.manage", "allowed": False}
    ok(world.admin.put("/admin/roles", change))
    try:
        assert nurse.get("/followups").status_code == 403
    finally:
        ok(world.admin.put("/admin/roles", {**change, "allowed": True}))
    assert world.admin.put("/admin/roles", {"role": "NURSE", "permission": "prescription.approve",
                                            "allowed": True}).status_code == 409
    assert world.admin.put("/admin/roles", {"role": "ADMIN", "permission": "admin.roles",
                                            "allowed": False}).status_code == 409


def test_deactivated_user_is_signed_out(world):
    patient = world.patient()
    ok(world.admin.patch(f"/admin/users/{patient.me['user_id']}", {"status": "INACTIVE"}))
    assert patient.get("/auth/me").status_code == 401


def test_access_log_shows_who_opened_the_record(world):
    patient, doctor = world.patient(), world.doctor()
    world.book(patient, doctor)
    ok(doctor.get(f"/patients/{patient.patient_id}/twin"))
    log = ok(patient.get("/access-log"))["items"]
    assert any(e["action"] == "VIEW_TWIN" and e["role"] == "DOCTOR" for e in log)
