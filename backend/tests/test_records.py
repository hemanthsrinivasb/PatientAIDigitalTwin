"""Upload to digital twin, with clinician review in between."""
from pathlib import Path

from helpers import ok, pdf

from database import SessionLocal
from models.healthcare_document import HealthcareDocument


def test_upload_extract_review_and_twin(world):
    patient, doctor = world.patient(allergies="None known"), world.doctor()
    world.book(patient, doctor)
    pid = patient.patient_id
    document = ok(world.upload(patient, pid), 201)
    assert document["processing"]["status"] == "QUEUED"
    world.work()
    detail = ok(patient.get(f"/patients/{pid}/documents/{document['document_id']}"))
    assert detail["processing"]["status"] == "SUCCEEDED", detail["processing"]
    assert any("HbA1c" in t["text"] for t in detail["text"])

    twin = ok(patient.get(f"/patients/{pid}/twin"))
    assert twin["unverified_count"] >= 4
    assert any(c["kind"] == "allergy" for c in twin["conflicts"])
    assert patient.get("/clinical-intelligence/queue").status_code == 403

    items = next(q for q in ok(doctor.get("/clinical-intelligence/queue"))
                 if q["patient_id"] == pid)["items"]
    lab = next(i for i in items if i["name"] == "HbA1c")
    assert lab["quote"] and lab["confidence"]["level"] and lab["document_name"] == "report.pdf"
    review = f"/patients/{pid}/extractions/{lab['extraction_id']}/review"
    decision = {"category": lab["category"], "index": lab["index"], "decision": "APPROVED"}
    assert patient.post(review, decision).status_code == 403
    ok(doctor.post(review, decision))
    assert doctor.post(review, decision).status_code == 409
    medicine = next(i for i in items if i["category"] == "medications")
    ok(doctor.post(review, {"category": "medications", "index": medicine["index"],
                            "decision": "EDITED", "values": {"dosage": "850 mg"}}))
    allergy = next(i for i in items if i["category"] == "allergies")
    ok(doctor.post(review, {"category": "allergies", "index": allergy["index"],
                            "decision": "REJECTED", "note": "Not confirmed by the patient"}))

    twin = ok(doctor.get(f"/patients/{pid}/twin"))
    a1c = next(s for s in twin["labs"] if s["name"] == "HbA1c")
    assert a1c["latest"]["verified"] and a1c["latest"]["outside"] == "high"
    metformin = [m for m in twin["medications"] if "Metformin" in m["name"]]
    assert [m["details"]["dosage"] for m in metformin] == ["850 mg"]
    assert not [a for a in twin["allergies"] if a["name"] == "Penicillin"]
    assert any(e["type"] == "LAB" for e in ok(patient.get(f"/patients/{pid}/timeline"))["items"])


def test_review_decisions_survive_reprocessing(world):
    patient, doctor = world.patient(), world.doctor()
    world.book(patient, doctor)
    pid = patient.patient_id
    document_id = ok(world.upload(patient, pid), 201)["document_id"]
    world.work()
    item = next(i for q in ok(doctor.get(f"/clinical-intelligence/queue?patient_id={pid}"))
                for i in q["items"] if i["name"] == "HbA1c")
    ok(doctor.post(f"/patients/{pid}/extractions/{item['extraction_id']}/review",
                   {"category": "labs", "index": item["index"], "decision": "APPROVED"}))
    ok(patient.post(f"/patients/{pid}/documents/{document_id}/reprocess"), 202)
    world.work()
    a1c = next(s for s in ok(patient.get(f"/patients/{pid}/twin"))["labs"] if s["name"] == "HbA1c")
    assert len(a1c["points"]) == 1 and a1c["points"][0]["verified"]


def test_stored_file_is_encrypted_and_downloads_intact(world):
    patient, data = world.patient(), pdf("Allergies: Latex")
    document = ok(world.upload(patient, patient.patient_id, data), 201)
    with SessionLocal() as db:
        stored = Path(db.get(HealthcareDocument, document["document_id"]).file_path).read_bytes()
    assert b"%PDF" not in stored
    response = patient.get(f"/patients/{patient.patient_id}/documents/{document['document_id']}/file")
    assert response.content == data
    assert response.headers["content-disposition"].startswith("attachment")


def test_upload_validation(world):
    patient = world.patient()
    pid = patient.patient_id
    assert world.upload(patient, pid, b"MZ not a pdf", "report.pdf").status_code == 422
    assert world.upload(patient, pid, b"<html>", "page.html").status_code == 422
    assert world.upload(patient, pid, pdf("x"), "photo.png").status_code == 422
    empty = patient.post(f"/patients/{pid}/documents", data={"type": "OTHER"},
                         files={"file": ("a.pdf", b"")})
    assert empty.status_code == 422
    data = pdf("Same file")
    ok(world.upload(patient, pid, data, "..\\..\\evil.pdf"), 201)
    assert world.upload(patient, pid, data).status_code == 409
    assert ok(patient.get(f"/patients/{pid}/documents"))["items"][0]["file_name"] == "evil.pdf"


def test_search_filter_and_delete(world):
    patient = world.patient()
    pid = patient.patient_id
    first = ok(world.upload(patient, pid), 201)["document_id"]
    ok(world.upload(patient, pid, pdf("Insurance card for one year"), "card.pdf", "INSURANCE"), 201)
    world.work()

    def names(query):
        return [d["file_name"] for d in ok(patient.get(f"/patients/{pid}/documents?{query}"))["items"]]
    assert names("q=metformin") == ["report.pdf"]
    assert names("type=INSURANCE") == ["card.pdf"]
    assert names("sort=file_name") == ["card.pdf", "report.pdf"]
    assert patient.get(f"/patients/{pid}/documents?sort=password").status_code == 422
    ok(patient.delete(f"/patients/{pid}/documents/{first}"), 204)
    assert patient.get(f"/patients/{pid}/documents/{first}").status_code == 404
    assert ok(patient.get(f"/patients/{pid}/twin"))["labs"] == []
    from rag.vector_store import VectorStore
    assert VectorStore.count_document_vectors(document_id=first, patient_id=pid) == 0


def test_deleted_files_are_erased_only_after_the_retention_period(world):
    from datetime import date, timedelta

    from app.models.web import DocumentMeta
    from app.workers import jobs
    patient = world.patient()
    document = ok(world.upload(patient, patient.patient_id), 201)["document_id"]
    world.work()
    with SessionLocal() as db:
        path = Path(db.get(HealthcareDocument, document).file_path)
    ok(patient.delete(f"/patients/{patient.patient_id}/documents/{document}"), 204)
    jobs.erase_expired()
    assert path.exists()
    with SessionLocal() as db, db.begin():
        db.get(DocumentMeta, document).retain_until = date.today() - timedelta(days=1)
    assert jobs.erase_expired() == 1 and not path.exists()
    assert jobs.erase_expired() == 0


def test_replace_keeps_the_old_version(world):
    patient = world.patient()
    pid = patient.patient_id
    document = ok(world.upload(patient, pid), 201)["document_id"]
    world.work()
    ok(patient.put(f"/patients/{pid}/documents/{document}/file",
                   files={"file": ("new.pdf", pdf("Allergies: Latex"))}))
    world.work()
    detail = ok(patient.get(f"/patients/{pid}/documents/{document}"))
    assert detail["file_name"] == "new.pdf" and detail["versions"][0]["version"] == 1
    assert {i["name"] for i in detail["extracted"]} == {"Latex"}


def test_unreadable_document_fails_with_a_clear_status(world):
    patient = world.patient()
    broken = b"%PDF-1.4 broken"
    document = ok(world.upload(patient, patient.patient_id, broken), 201)["document_id"]
    from datetime import timedelta

    from app.core.security import utcnow
    from app.models.web import AiJob
    for _ in range(3):
        world.work()
        with SessionLocal() as db, db.begin():
            db.query(AiJob).filter_by(document_id=document).update(
                {"run_after": utcnow() - timedelta(minutes=1)})
    detail = ok(patient.get(f"/patients/{patient.patient_id}/documents/{document}"))
    assert detail["processing"]["status"] == "FAILED"
    job = next(j for j in ok(world.admin.get("/admin/jobs?status=FAILED"))["items"])
    ok(world.admin.post(f"/admin/jobs/{job['job_id']}/retry"), 202)
    world.work()


def test_corrections_keep_history(world):
    patient, doctor = world.patient(), world.doctor()
    world.book(patient, doctor)
    pid = patient.patient_id
    fact = ok(doctor.post(f"/patients/{pid}/facts", {"category": "diagnosis", "name": "Asthma"}),
              201)["fact_id"]
    new = ok(doctor.post(f"/patients/{pid}/facts/{fact}/correct",
                         {"reason": "Typing error", "name": "Mild asthma"}))["fact_id"]
    assert doctor.post(f"/patients/{pid}/facts/{fact}/correct", {"reason": "again"}).status_code == 404
    names = [d["name"] for d in ok(patient.get(f"/patients/{pid}/twin"))["diagnoses"]]
    assert names == ["Mild asthma"]
    from app.models.web import ClinicalFact
    with SessionLocal() as db:
        assert db.get(ClinicalFact, fact).status == "SUPERSEDED"
        assert db.get(ClinicalFact, new).replaces_id == fact


def test_conflict_can_be_resolved(world):
    patient, doctor = world.patient(allergies="None known"), world.doctor()
    world.book(patient, doctor)
    pid = patient.patient_id
    ok(doctor.post(f"/patients/{pid}/facts", {"category": "allergy", "name": "Penicillin"}), 201)
    conflict = ok(doctor.get(f"/patients/{pid}/twin"))["conflicts"][0]
    ok(doctor.post(f"/patients/{pid}/conflicts/{conflict['key']}/resolve",
                   {"resolution": "Confirmed with the patient"}), 201)
    assert ok(doctor.get(f"/patients/{pid}/twin"))["conflicts"] == []


def test_summary_pdf(world):
    patient, other = world.patient(), world.patient()
    response = patient.get(f"/patients/{patient.patient_id}/summary.pdf")
    assert response.content.startswith(b"%PDF")
    assert other.get(f"/patients/{patient.patient_id}/summary.pdf").status_code == 403
