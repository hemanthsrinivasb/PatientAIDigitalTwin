"""Appointments, consultations, prescriptions, referrals, notes, copilot and notifications."""
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import pytest
from helpers import ok

from database import SessionLocal

MED = {"medicine": "Amoxicillin", "dosage": "500 mg", "frequency": "Twice daily", "duration_days": 7}


def pair(world, **fields):
    patient, doctor = world.patient(**fields), world.doctor()
    return patient, doctor, world.book(patient, doctor)


def test_two_patients_cannot_take_the_same_slot(world):
    doctor = world.doctor()
    people = [world.patient() for _ in range(4)]
    body = {"provider_id": doctor.provider_id, "day": str(date.today() + timedelta(days=3)),
            "time": "11:00", "reason": "Synthetic", "consent": True}
    with ThreadPoolExecutor(4) as pool:
        codes = sorted(pool.map(lambda p: p.post("/appointments", body).status_code, people))
    assert codes == [201, 409, 409, 409]


def test_booking_needs_consent_and_a_working_time(world):
    patient, doctor = world.patient(), world.doctor()
    body = {"provider_id": doctor.provider_id, "day": str(date.today() + timedelta(days=2)),
            "time": "09:00", "reason": "Synthetic"}
    assert patient.post("/appointments", {**body, "consent": False}).status_code == 422
    assert patient.post("/appointments", {**body, "time": "03:00", "consent": True}).status_code == 409
    ok(doctor.put("/providers/me/availability",
                  {"days": list(range(7)), "slots": ["09:00"], "leave": [body["day"]]}))
    slots = ok(patient.get(f"/directory/providers/{doctor.provider_id}/slots?day={body['day']}"))
    assert slots == {"works": False, "slots": []}


def test_cancel_reschedule_and_waitlist(world):
    doctor, first, second = world.doctor(), world.patient(), world.patient()
    ok(doctor.put("/providers/me/availability", {"days": list(range(7)), "slots": ["09:00"]}))
    appointment = world.book(first, doctor, days=4)
    day = str(date.today() + timedelta(days=4))
    ok(second.post("/waitlist", {"provider_id": doctor.provider_id, "day": day}), 201)
    moved = {"day": str(date.today() + timedelta(days=5)), "time": "09:00"}
    ok(first.post(f"/appointments/{appointment}/reschedule", moved))
    titles = [n["title"] for n in ok(second.get("/notifications"))["items"]]
    assert "A slot has opened" in titles
    assert second.post(f"/appointments/{appointment}/cancel").status_code == 409
    ok(first.post(f"/appointments/{appointment}/cancel"))


def test_consultation_to_prescription_needs_separate_approval(world):
    patient, doctor, appointment = pair(world, allergies="Penicillin")
    pid = patient.patient_id
    ok(doctor.post(f"/consultations/start/{appointment}"))
    done = ok(doctor.post(f"/consultations/{appointment}/complete", {
        "diagnosis": "Sinusitis", "symptoms": [{"symptom_name": "Facial pain", "duration": 3}],
        "medications": [MED], "followups": [{"date": str(date.today() + timedelta(days=1)),
                                             "remarks": "Check progress"}]}), 201)
    draft = done["prescription_draft_id"]
    assert ok(patient.get(f"/patients/{pid}/prescriptions")) == []
    listed = ok(doctor.get(f"/prescription-drafts?patient_id={pid}"))[0]
    assert listed["needs_override"] and "penicillin" in listed["warnings"]["0"][0].lower()
    assert doctor.post(f"/prescription-drafts/{draft}/approve", {}).status_code == 409
    assert patient.post(f"/prescription-drafts/{draft}/approve", {}).status_code == 403
    ok(doctor.post(f"/prescription-drafts/{draft}/approve", {"override_reason": "Tolerated before"}),
       201)
    assert doctor.post(f"/prescription-drafts/{draft}/approve",
                       {"override_reason": "x"}).status_code == 409
    issued = ok(patient.get(f"/patients/{pid}/prescriptions"))
    assert issued[0]["items"][0]["medicine"] == "Amoxicillin"
    twin = ok(patient.get(f"/patients/{pid}/twin"))
    assert twin["diagnoses"][0]["name"] == "Sinusitis"
    assert any(m["status"] == "ACTIVE" for m in twin["medications"])


def test_nurse_may_draft_but_not_approve(world):
    patient, doctor, _ = pair(world)
    nurse = world.staff("NURSE")
    link = ok(doctor.post(f"/patients/{patient.patient_id}/care-team", {"email": nurse.email}), 201)
    ok(patient.post(f"/consents/people/{link['link_id']}/decision", {"accept": True}))
    draft = ok(nurse.post(f"/patients/{patient.patient_id}/prescription-drafts",
                          {"items": [MED], "provider_id": doctor.provider_id}), 201)["draft_id"]
    assert nurse.post(f"/prescription-drafts/{draft}/approve", {}).status_code == 403
    assert world.doctor().post(f"/prescription-drafts/{draft}/approve", {}).status_code == 403
    ok(doctor.post(f"/prescription-drafts/{draft}/approve", {}), 201)


@pytest.mark.parametrize("change", [{"dosage": "a lot"}, {"dosage": "500"}, {"duration_days": 0},
                                    {"medicine": " "}])
def test_prescription_items_are_validated(world, change):
    patient, doctor, _ = pair(world)
    assert doctor.post(f"/patients/{patient.patient_id}/prescription-drafts",
                       {"items": [{**MED, **change}]}).status_code == 422


def test_revoked_consent_stops_a_consultation(world):
    patient, doctor, appointment = pair(world)
    ok(doctor.post(f"/consultations/start/{appointment}"))
    consent = ok(patient.get("/consents"))["doctors"][0]["consent_id"]
    ok(patient.post(f"/consents/{consent}/revoke"))
    assert doctor.post(f"/consultations/{appointment}/complete",
                       {"diagnosis": "x"}).status_code == 409


def test_referral_flow(world):
    patient, doctor, _ = pair(world)
    pid, heart = patient.patient_id, world.doctor("CARDIOLOGIST")
    body = {"specialty_id": heart.specialty_id, "to_provider_id": heart.provider_id,
            "reason": "Palpitations", "priority": "HIGH"}
    assert patient.post(f"/patients/{pid}/referrals", body).status_code == 403
    assert doctor.post(f"/patients/{pid}/referrals",
                       {**body, "to_provider_id": doctor.provider_id}).status_code == 422
    referral = ok(doctor.post(f"/patients/{pid}/referrals", body), 201)["referral_id"]
    assert doctor.patch(f"/referrals/{referral}", {"status": "ACCEPTED"}).status_code == 403
    assert world.doctor().patch(f"/referrals/{referral}", {"status": "ACCEPTED"}).status_code == 404
    ok(heart.patch(f"/referrals/{referral}", {"status": "ACCEPTED", "note": "Seeing next week"}))
    assert heart.get(f"/patients/{pid}/twin").status_code == 403  # the patient has not agreed
    assert ok(patient.get("/consents"))["requested"][0]["provider_id"] == heart.provider_id
    ok(patient.post("/consents", {"provider_id": heart.provider_id, "days": 30}), 201)
    ok(heart.get(f"/patients/{pid}/twin"))
    ok(heart.patch(f"/referrals/{referral}", {"status": "COMPLETED"}))
    assert heart.patch(f"/referrals/{referral}", {"status": "REJECTED"}).status_code == 409
    events = ok(patient.get("/referrals"))[0]["events"]
    assert [e["status"] for e in events] == ["PENDING", "ACCEPTED", "COMPLETED"]


def test_symptom_analysis(world):
    patient = world.patient(medical_history="Hypertension")
    path = f"/patients/{patient.patient_id}/symptom-analysis"
    result = ok(patient.post(path, {"symptoms": "Palpitations and swollen ankles for a week"}), 201)
    top = result["recommendations"][0]
    assert top["specialty"] == "CARDIOLOGIST" and "Hypertension" in top["rationale"]
    urgent = ok(patient.post(path, {"symptoms": "Crushing chest pain and sweating"}), 201)
    assert urgent["emergency"] and urgent["recommendations"] == []
    calm = ok(patient.post(path, {"symptoms": "Itchy rash, no chest pain"}), 201)
    assert not calm["emergency"] and calm["recommendations"][0]["specialty"] == "DERMATOLOGIST"
    assert len(ok(patient.get(path))) == 3


def test_voice_note_workflow(world):
    patient, doctor, _ = pair(world)
    pid = patient.patient_id
    audio = b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\0" * 64
    note = ok(doctor.post(f"/patients/{pid}/notes/voice", files={"audio": ("note.wav", audio)}), 202)
    assert note["speech_configured"] is False
    world.work()
    path = f"/notes/{note['note_id']}"
    assert ok(doctor.get(path))["status"] == "NEEDS_TRANSCRIPT"
    assert doctor.post(path + "/sign").status_code == 409
    ok(doctor.put(path + "/transcript", {"transcript":
       "She has had a cough for five days. Temperature 38.1. Impression is bronchitis. "
       "Prescribe Azithromycin 500 mg once daily for 3 days."}), 202)
    world.work()
    draft = ok(doctor.get(path))
    assert draft["status"] == "DRAFT"
    assert "cough" in draft["content"]["subjective"] and "38.1" in draft["content"]["objective"]
    assert "Azithromycin" in draft["content"]["plan"]
    assert ok(patient.get(f"/patients/{pid}/notes")) == []  # drafts are private
    medicine = ok(doctor.post(path + "/prescription-draft"), 201)["items"][0]
    assert (medicine["medicine"], medicine["dosage"], medicine["duration_days"]) == (
        "Azithromycin", "500 mg", 3)
    ok(doctor.put(path, {**draft["content"], "assessment": "Acute bronchitis"}))
    assert world.doctor().post(path + "/sign").status_code == 404
    assert ok(doctor.post(path + "/sign"))["status"] == "SIGNED"
    assert doctor.put(path, draft["content"]).status_code == 409
    assert ok(patient.get(f"/patients/{pid}/notes"))[0]["content"]["assessment"] == "Acute bronchitis"


def events(response):
    return [(b.split("\n")[0][7:], json.loads(b.split("\n")[1][6:]))
            for b in response.text.split("\n\n") if b.startswith("event:")]


def test_copilot_answers_only_from_this_patient(world):
    patient, other = world.patient(allergies="Latex"), world.patient(allergies="Peanuts")
    chat = ok(patient.post("/copilot/conversations", {"patient_id": patient.patient_id}), 201)
    path = f"/copilot/conversations/{chat['conversation_id']}"
    stream = events(patient.post(path + "/messages", {"question": "What are my allergies?"}))
    kinds = [k for k, _ in stream]
    assert kinds[0] == "stage" and kinds[-1] == "done"
    answer = "".join(d["text"] for k, d in stream if k == "delta")
    assert "Latex" in answer and "Peanuts" not in answer
    done = stream[-1][1]
    assert done["sources"] and done["generated_by"] is None
    assert other.get(path).status_code == 404
    assert other.post(path + "/messages", {"question": "Allergies?"}).status_code == 404
    assert len(ok(patient.get(path))["messages"]) == 2
    urgent = events(patient.post(path + "/messages", {"question": "I can't breathe, what now?"}))
    assert urgent[0][0] == "urgent"


def test_copilot_reads_care_plans_and_referrals(world):
    patient, doctor, _ = pair(world)
    pid = patient.patient_id
    ok(doctor.post(f"/patients/{pid}/care-plans", {"title": "Walk daily", "goal": "30 minutes"}), 201)
    ok(doctor.post(f"/patients/{pid}/referrals", {
        "specialty_id": doctor.specialty_id, "reason": "Second opinion"}), 201)
    chat = ok(doctor.post("/copilot/conversations", {"patient_id": pid}), 201)
    stream = events(doctor.post(f"/copilot/conversations/{chat['conversation_id']}/messages",
                                {"question": "What is the care plan goal?"}))
    assert stream[-1][0] == "done", stream[-1]
    assert "Walk daily" in "".join(d["text"] for k, d in stream if k == "delta")


def test_records_go_to_an_external_model_only_with_permission(world, monkeypatch):
    from rag.llm_client import LLMClient
    from utils import config
    sent = []
    for name in ("LLM_API_KEY", "LLM_MODEL", "LLM_BASE_URL"):
        monkeypatch.setattr(config, name, "synthetic")
    monkeypatch.setattr(LLMClient, "chat", staticmethod(
        lambda system, prompt, json_mode=False: (sent.append(prompt), ("Allergy: Latex [S1].", "m"))[1]))
    patient = world.patient(allergies="Latex")
    chat = ok(patient.post("/copilot/conversations", {"patient_id": patient.patient_id}), 201)
    path = f"/copilot/conversations/{chat['conversation_id']}/messages"
    assert events(patient.post(path, {"question": "My allergies?"}))[-1][1]["generated_by"] is None
    assert sent == []
    ok(patient.put("/consents/preferences", {"allow_external_ai": True}))
    assert events(patient.post(path, {"question": "My allergies?"}))[-1][1]["generated_by"] == "m"
    assert len(sent) == 1


def test_brief_and_care_gaps(world):
    patient, doctor, appointment = pair(world)
    world.upload(patient, patient.patient_id)
    world.work()
    brief = ok(doctor.get(f"/patients/{patient.patient_id}/brief?appointment_id={appointment}"))
    assert brief["reason"] == "Synthetic visit" and brief["labs"]
    assert any("HbA1c is high" in g["title"] for g in brief["care_gaps"])
    assert patient.get(f"/patients/{patient.patient_id}/brief").status_code == 403


def test_followups_reminders_and_email_queue(world):
    from app.models.web import EmailMessage
    from app.workers import jobs
    patient, doctor, _ = pair(world)
    due = {"date": str(date.today() + timedelta(days=1)), "remarks": "Blood test"}
    followup = ok(doctor.post(f"/patients/{patient.patient_id}/followups", due), 201)["followup_id"]
    jobs.send_reminders()
    jobs.send_reminders()
    titles = [n["title"] for n in ok(patient.get("/notifications"))["items"]]
    assert titles.count("Follow-up reminder") == 1
    with SessionLocal() as db:
        mails = db.query(EmailMessage).filter_by(user_id=patient.me["user_id"]).all()
    assert mails and all(m.status == "NOT_CONFIGURED" and "Blood" not in m.body for m in mails)
    ok(doctor.patch(f"/followups/{followup}", {"status": "COMPLETED"}))
    assert doctor.patch(f"/followups/{followup}", {"status": "CANCELLED"}).status_code == 409


def test_notifications_can_be_read(world):
    patient, _, _ = pair(world)
    assert ok(patient.get("/notifications"))["unread"] > 0
    ok(patient.post("/notifications/read", {}), 204)
    assert ok(patient.get("/notifications"))["unread"] == 0


def test_admin_monitoring(world):
    pair(world)
    admin = world.admin
    assert {h["name"]: h["state"] for h in ok(admin.get("/admin/health"))}["Database"] == "OK"
    analytics = ok(admin.get("/admin/analytics"))
    assert analytics["totals"]["patients"] and len(analytics["daily"]["logins"]) == 30
    assert ok(admin.get("/admin/audit?action=BOOK_APPOINTMENT"))["total"] >= 1
    assert ok(admin.get("/admin/consents"))["counts"]["GRANTED"] >= 1
    lab = ok(admin.post("/admin/laboratories", {"laboratory_name": "Synthetic Lab"}), 201)
    ok(admin.put(f"/admin/laboratories/{lab['laboratory_id']}",
                 {"laboratory_name": "Synthetic Lab", "status": "INACTIVE"}))
    assert ok(admin.get("/admin/users?role=DOCTOR&verification=VERIFIED"))["total"] >= 1


def test_security_headers_and_hidden_errors(world, monkeypatch):
    patient = world.patient()
    response = patient.get("/auth/me")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cache-control"] == "no-store"
    from app.api.v1 import patients
    monkeypatch.setattr(patients.twin, "build", lambda *a: 1 / 0)
    failed = patient.get(f"/patients/{patient.patient_id}/twin")
    assert failed.status_code == 500 and "ZeroDivision" not in failed.text
    assert any(e["type"] == "ZeroDivisionError" for e in ok(world.admin.get("/admin/errors"))["items"])
