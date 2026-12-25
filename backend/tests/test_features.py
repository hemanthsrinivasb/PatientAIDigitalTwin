"""Body places, changes since the last visit, medicine orders, nearby doctors, doctor accounts."""
from datetime import date, timedelta

import httpx
import pytest
from helpers import PASSWORD, ok, pdf

from app.integrations import places

TODAY = date.today()


def finish_visit(world, patient, doctor, medicines=(), days=1, time="09:00"):
    """A finished visit today. The booking itself is always in the future."""
    appointment = world.book(patient, doctor, days=days, time=time)
    ok(doctor.post(f"/consultations/start/{appointment}"))
    done = ok(doctor.post(f"/consultations/{appointment}/complete", {
        "diagnosis": "Synthetic condition", "notes": "", "symptoms": [],
        "medications": list(medicines), "followups": []}), 201)
    if done["prescription_draft_id"]:
        ok(doctor.post(f"/prescription-drafts/{done['prescription_draft_id']}/approve",
                       {"override_reason": "Synthetic"}), 201)


# ---- where it hurts ----

def analyse(person, patient_id, **body):
    return person.post(f"/patients/{patient_id}/symptom-analysis", body)


def test_marked_place_leads_to_a_specialist(world):
    patient = world.patient()
    result = ok(analyse(patient, patient.patient_id, places=[
        {"region": "knee", "side": "LEFT", "severity": "MODERATE", "bone": "lowerleg01_L",
         "at": [0.1, 0.2, 0.05]}]), 201)
    first = result["recommendations"][0]
    assert first["specialty"] == "ORTHOPEDIC SURGEON"
    assert "You marked: left knee" in first["rationale"]
    stored = ok(patient.get(f"/patients/{patient.patient_id}/symptom-analysis"))[0]
    assert stored["places"][0]["name"] == "left knee" and stored["places"][0]["at"] == [0.1, 0.2, 0.05]


@pytest.mark.parametrize("severity, emergency", [("SEVERE", True), ("MILD", False)])
def test_severe_chest_mark_is_an_emergency(world, severity, emergency):
    patient = world.patient()
    result = ok(analyse(patient, patient.patient_id,
                        places=[{"region": "chest", "severity": severity}]), 201)
    assert result["emergency"] is emergency


def test_symptoms_need_words_or_a_place(world):
    patient = world.patient()
    assert analyse(patient, patient.patient_id).status_code == 422
    assert analyse(patient, patient.patient_id, places=[{"region": "tail"}]).status_code == 422
    assert analyse(patient, patient.patient_id,
                   places=[{"region": "knee", "bone": "<script>"}]).status_code == 422


def test_marked_places_reach_the_briefing(world):
    patient, doctor = world.patient(), world.doctor()
    finish_visit(world, patient, doctor)
    ok(analyse(patient, patient.patient_id, symptoms="It clicks when I walk",
               places=[{"region": "knee", "side": "RIGHT"}]), 201)
    brief = ok(doctor.get(f"/patients/{patient.patient_id}/brief"))
    assert brief["symptom_checks"][0]["places"][0]["name"] == "right knee"
    assert brief["symptom_checks"][0]["symptoms"] == "It clicks when I walk"


# ---- changes since the last visit ----

def fact(doctor, patient, category, name, observed, **details):
    return ok(doctor.post(f"/patients/{patient.patient_id}/facts", {
        "category": category, "name": name, "observed_on": str(observed), "details": details}),
        201)["fact_id"]


def test_changes_since_last_visit(world):
    patient, doctor = world.patient(), world.doctor()
    path = f"/patients/{patient.patient_id}/changes"
    assert ok(patient.get(path))["since"] is None
    world.book(patient, doctor, days=2)
    old = TODAY - timedelta(days=60)
    fact(doctor, patient, "lab", "HbA1c", old, value="8.0", unit="%", reference_range="4.0 - 5.6")
    fact(doctor, patient, "lab", "Creatinine", old, value="0.9", unit="mg/dL",
         reference_range="0.6 - 1.1")
    problem = fact(doctor, patient, "diagnosis", "Tennis elbow", old)
    finish_visit(world, patient, doctor, [{"medicine": "Metformin", "dosage": "500 mg",
                                           "frequency": "Twice daily", "duration_days": 30}])
    # What the visit itself produced is not news, and neither is what came before it.
    quiet = ok(patient.get(path))
    assert quiet["since"] and not (quiet["results"] or quiet["medicines"] or quiet["problems"])

    fact(doctor, patient, "lab", "HbA1c", TODAY, value="6.8", unit="%", reference_range="4.0 - 5.6")
    fact(doctor, patient, "medication", "Vitamin D", TODAY, dosage="1000 IU")
    ok(doctor.post(f"/patients/{patient.patient_id}/facts/{problem}/correct",
                   {"reason": "Healed", "status": "RESOLVED"}))
    changed = ok(patient.get(path))
    assert [(r["name"], r["status"], r["previous"]["value"], r["latest"]["value"])
            for r in changed["results"]] == [("HbA1c", "BETTER", 8.0, 6.8)]
    assert [(m["name"], m["status"]) for m in changed["medicines"]] == [("Vitamin D", "NEW")]
    assert [(p["name"], p["status"], p["date"]) for p in changed["problems"]] == [
        ("Tennis elbow", "RESOLVED", str(TODAY))]
    assert ok(doctor.get(f"/patients/{patient.patient_id}/brief"))["changes"]["results"]

    twin = ok(patient.get(f"/patients/{patient.patient_id}/twin"))
    assert [(r["name"], r["resolved_on"]) for r in twin["resolved"]] == [("Tennis elbow", str(TODAY))]
    assert "Tennis elbow" not in [d["name"] for d in twin["diagnoses"]]


def test_uploaded_document_is_news(world):
    patient, doctor = world.patient(), world.doctor()
    finish_visit(world, patient, doctor)
    ok(world.upload(patient, patient.patient_id, pdf("Laboratory Report", "HbA1c 7.9 % 4.0 - 5.6")))
    assert len(ok(patient.get(f"/patients/{patient.patient_id}/changes"))["documents"]) == 1


def test_changes_are_private(world):
    patient, stranger = world.patient(), world.patient()
    assert stranger.get(f"/patients/{patient.patient_id}/changes").status_code == 403


# ---- medicine orders ----

DELIVERY = {"address": "12 Sample Street, Testville", "phone": "+91 90000 00009"}


@pytest.fixture
def prescribed(world):
    patient, doctor = world.patient(), world.doctor()
    finish_visit(world, patient, doctor, [{"medicine": "Metformin", "dosage": "500 mg",
                                           "frequency": "Twice daily", "duration_days": 30}])
    return patient, ok(patient.get("/medicine-orders/available"))[0]


def order(patient, medicine, days=30, **changes):
    return patient.post("/medicine-orders", {
        "items": [{"medication_id": medicine["medication_id"], "days": days}],
        "payment_method": "UPI_DEMO", **DELIVERY, **changes})


def test_order_from_placing_to_delivery(world, prescribed):
    patient, medicine = prescribed
    assert medicine["days_left"] == 30
    number = ok(order(patient, medicine, days=20), 201)["order_id"]
    assert order(patient, medicine, days=11).status_code == 409  # 10 days are left
    pharmacist = world.staff("PHARMACIST")
    seen = next(o for o in ok(pharmacist.get("/medicine-orders?open=true&limit=100"))["items"]
                if o["order_id"] == number)
    assert seen["items"][0]["medicine"] == "Metformin" and seen["total"] is None

    def step(status, code=200, **more):
        assert pharmacist.post(f"/medicine-orders/{number}/status",
                               {"status": status, **more}).status_code == code
    step("DELIVERED", 409)
    step("ACCEPTED", 422)
    step("ACCEPTED", total="240.50")
    mine = ok(patient.get("/medicine-orders"))["items"][0]
    assert (mine["total"], mine["payment_status"]) == ("240.50", "DUE")
    step("PACKED")
    assert patient.post(f"/medicine-orders/{number}/cancel").status_code == 409
    step("OUT_FOR_DELIVERY")
    ok(pharmacist.post(f"/medicine-orders/{number}/payment-received"))
    assert pharmacist.post(f"/medicine-orders/{number}/payment-received").status_code == 409
    step("DELIVERED")
    mine = ok(patient.get("/medicine-orders"))["items"][0]
    assert [e["status"] for e in mine["events"]] == [
        "PLACED", "ACCEPTED", "PACKED", "OUT_FOR_DELIVERY", "DELIVERED"]
    assert mine["payment_status"] == "RECEIVED"


def test_cancelling_and_declining_free_the_days(world, prescribed):
    patient, medicine = prescribed
    number = ok(order(patient, medicine), 201)["order_id"]
    ok(patient.post(f"/medicine-orders/{number}/cancel"))
    number = ok(order(patient, medicine), 201)["order_id"]
    pharmacist = world.staff("PHARMACIST")
    path = f"/medicine-orders/{number}/status"
    assert pharmacist.post(path, {"status": "DECLINED"}).status_code == 422
    ok(pharmacist.post(path, {"status": "DECLINED", "reason": "Out of stock"}))
    assert ok(patient.get("/medicine-orders/available"))[0]["days_left"] == 30


def test_only_own_prescriptions_can_be_ordered(world, prescribed):
    patient, medicine = prescribed
    stranger = world.patient()
    assert order(stranger, medicine).status_code == 422
    assert order(patient, medicine, phone=None).status_code == 422
    number = ok(order(patient, medicine), 201)["order_id"]
    assert stranger.post(f"/medicine-orders/{number}/cancel").status_code == 404
    assert ok(stranger.get("/medicine-orders"))["total"] == 0


def test_pharmacist_sees_no_health_record(world, prescribed):
    patient, _ = prescribed
    pharmacist = world.staff("PHARMACIST")
    for part in ("twin", "timeline", "documents", "prescriptions", "changes"):
        assert pharmacist.get(f"/patients/{patient.patient_id}/{part}").status_code == 403
    assert ok(pharmacist.get("/patients"))["total"] == 0
    for other in (world.doctor(), world.staff("NURSE"), world.admin):
        assert other.get("/medicine-orders").status_code == 403


# ---- doctor accounts ----

def test_doctors_cannot_sign_up_themselves(world):
    assert world.client.post("/api/v1/auth/register/doctor", json={}).status_code in (404, 405)
    body = {"email": "new.doctor@test.local", "password": PASSWORD, "first_name": "New",
            "last_name": "Doctor", "license_number": "LIC-NEW-1",
            "specialty_id": ok(world.client.get("/api/v1/directory/specialties"))[0]["id"]}
    assert world.patient().post("/admin/doctors", body).status_code == 403
    ok(world.admin.post("/admin/doctors", body), 201)
    assert world.admin.post("/admin/doctors", body).status_code == 409
    doctor = world.login("new.doctor@test.local")
    assert doctor.me["verified"] is False


# ---- nearby doctors ----

FOUND = [
    {"type": "node", "id": 1, "lat": 12.98, "lon": 77.6, "tags": {
        "name": "Far Heart Centre", "amenity": "clinic", "website": "javascript:alert(1)"}},
    {"type": "way", "id": 2, "center": {"lat": 12.9701, "lon": 77.5901}, "tags": {
        "name": "City Hospital", "amenity": "hospital"}},
    {"type": "node", "id": 3, "lat": 12.971, "lon": 77.591, "tags": {
        "name": "Dr. Sample", "amenity": "doctors", "healthcare:speciality": "cardiology;internal",
        "addr:street": "Main Road", "addr:city": "Bengaluru", "phone": "+91 80 0000 0000"}},
]


@pytest.fixture
def area(world):
    places._cache.clear()
    ids = {s["name"]: s["id"] for s in ok(world.client.get("/api/v1/directory/specialties"))}
    return {"specialty_id": ids["CARDIOLOGIST"], "lat": 12.97012345, "lon": 77.59012345,
            "radius_km": 5}


def test_nearby_puts_the_specialty_first(world, area, monkeypatch):
    sent = []

    def post(url, data, headers, timeout):
        sent.append((data["data"], headers))
        return httpx.Response(200, json={"elements": FOUND}, request=httpx.Request("POST", url))
    monkeypatch.setattr(places.httpx, "post", post)
    patient = world.patient()
    result = ok(patient.post("/nearby/search", area))
    assert [(p["name"], p["matches"]) for p in result] == [
        ("Dr. Sample", True), ("Far Heart Centre", True), ("City Hospital", False)]
    assert result[0]["address"] == "Main Road, Bengaluru" and result[1]["website"] is None
    ok(patient.post("/nearby/search", area))
    assert len(sent) == 1  # the second answer came from memory
    # Rounded position, and nothing about the person.
    assert "12.97,77.59" in sent[0][0] and "12.97012" not in sent[0][0]
    assert patient.email not in str(sent[0])


def test_map_service_down(world, area, monkeypatch):
    def post(*_, **__):
        raise httpx.ConnectTimeout("no answer")
    monkeypatch.setattr(places.httpx, "post", post)
    assert world.patient().post("/nearby/search", area).status_code == 503
    assert world.client.post("/api/v1/nearby/search", json=area).status_code == 401
