"""
End-to-end tests with real SQLite, ChromaDB, extraction and OCR.

All patients and documents are synthetic. conftest.py points the application
at temporary storage. No LLM is called (offline fallback mode).
"""
import builtins
import json
from datetime import date, datetime, timedelta
from pathlib import Path

import docx
import pymupdf
import pytest
from PIL import Image, ImageDraw, ImageFont
from sqlalchemy import select

from conftest import reset_database
from database import get_session
from models.appointment_entities import Consent
from models.ehr_entities import ClinicalExtraction
from models.repository_entities import Appointment, DocumentChunk, KnowledgeDocument
from rag.assistant import NOT_RECORDED, HealthcareAssistant
from rag.embedding_service import EmbeddingService
from rag.hybrid import RECORD_COLLECTION, HybridSearch
from rag.knowledge_repository import KnowledgeRepository
from rag.retriever import RAGRetriever
from rag.vector_store import VectorStore
from repository.auth_repository import AuthRepository
from repository.consultation_workbench_repository import ConsultationWorkbenchRepository
from repository.document_repository import DocumentRepository
from repository.extraction_repository import ExtractionRepository
from repository.organization_repository import OrganizationRepository
from repository.timeline_repository import TimelineRepository
from services.access_control import AccessControl
from services.document_ingestion_service import DocumentIngestionService
from services.document_service import DocumentService
from services.ehr_service import EhrService
from services.reconciliation_service import ReconciliationService
from services.vector_sync_service import VectorSyncService
from utils import config

REPORT = [
    "SYNTHETIC TEST REPORT - NOT A REAL PATIENT",
    "Report Date: 05/12/2026",
    "Diagnosis: Type 2 Diabetes Mellitus",
    "Allergies: Penicillin",
    "HbA1c: 8.2 % (4.0 - 5.6) H",
    "Fasting Glucose: 162 mg/dL (70 - 100)",
    "Blood Pressure: 138/86 mmHg",
    "Heart Rate: 82 bpm",
    "Tab Metformin 500 mg twice daily for 90 days",
    "Follow-up: Review with HbA1c after 3 months",
]


def make_pdf(path, lines):
    document = pymupdf.open()
    document.new_page().insert_text((50, 60), "\n".join(lines), fontsize=11)
    document.save(str(path))
    document.close()
    return path


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    assert "healthcare_tests_" in str(config.DATABASE_PATH), "tests must be isolated"
    reset_database()

    def patient(name, number):
        return AuthRepository.register_patient(
            f"{name}_e2e", f"{name}@e2e.test", "x", None, name, "Synthetic",
            f"900000000{number}", None, None, None, "Contact", "9000000000",
            "OTHER", "O+")

    def doctor(name, number):
        return AuthRepository.register_doctor(
            f"{name}_e2e", f"{name}@e2e.test", "x", name, "Synthetic", 1,
            f"LIC{number}", 1, f"910000000{number}", 5)

    data = {
        "alpha": patient("alpha", 1), "beta": patient("beta", 2),
        "doc": doctor("doc", 1), "other_doc": doctor("otherdoc", 2),
        "org": AuthRepository.register_organization(
            "org_e2e", "org@e2e.test", "x", "Synthetic Hospital", "Contact",
            "9200000000", "Test Street"),
        "files": tmp_path_factory.mktemp("uploads"),
    }
    for key in ("alpha", "beta"):
        data[f"{key}_id"] = AccessControl.identify(data[key]).patient_id
    data["provider_id"] = AccessControl.identify(data["doc"]).provider_id
    other_provider = AccessControl.identify(data["other_doc"]).provider_id

    with get_session() as session, session.begin():
        session.add(Appointment(
            patient_id=data["alpha_id"], provider_id=data["provider_id"],
            appointment_date=datetime.now() + timedelta(days=7),
            appointment_reason="Diabetes review", status="APPROVED"))
        session.add(Appointment(
            patient_id=data["alpha_id"], provider_id=other_provider,
            appointment_date=datetime.now() + timedelta(days=9),
            appointment_reason="Unaccepted request", status="PENDING"))
        for provider_id in (data["provider_id"], other_provider):
            session.add(Consent(
                patient_id=data["alpha_id"], provider_id=provider_id,
                consent_type="APPOINTMENT", status="GRANTED"))

    organization_id = AccessControl.identify(data["org"]).organization_id
    OrganizationRepository.add_provider_to_organization(
        organization_id, data["provider_id"], "FULL_TIME", date.today())
    return data


def upload(monkeypatch, user, path, choice="2"):
    """Drive the real upload menu action; returns the new document ID."""
    patient_id = AccessControl.identify(user).patient_id
    before = {r.document_id for r in DocumentRepository.get_active_documents(patient_id)}
    answers = iter([choice, str(path)])
    monkeypatch.setattr(builtins, "input", lambda *_: next(answers))
    DocumentService.add_document(user)
    new = {r.document_id for r in DocumentRepository.get_active_documents(patient_id)} - before
    return new.pop() if new else None


def extraction_for(patient_id, document_id):
    return next(e for e in ExtractionRepository.get_for_patient(patient_id)
                if e["document_id"] == document_id)


def knowledge_id(document_id):
    found = DocumentIngestionService.find_existing_knowledge_document(document_id)
    return found and found["knowledge_doc_id"]


def records_of(user, patient_id=None):
    context = AccessControl.for_patient(user, patient_id)
    return context, KnowledgeRepository.records_for(context)


# ---------------------------------------------------------------- pipeline

def test_pdf_upload_runs_the_whole_pipeline(world, monkeypatch):
    path = make_pdf(world["files"] / "report.pdf", REPORT)
    document_id = upload(monkeypatch, world["alpha"], path)
    world["pdf_id"] = document_id
    patient_id = world["alpha_id"]
    kid = knowledge_id(document_id)

    folder = config.DATA_ROOT / "sanitized" / f"knowledge_document_{kid}"
    assert (folder / "sanitized_chunks.json").is_file()
    saved = json.loads((folder / "ehr_extraction.json").read_text(encoding="utf-8"))
    assert saved["verification_status"] == "UNVERIFIED"

    check = VectorSyncService.verify_sync(patient_id, document_id, kid)
    assert check["synchronized"] and check["sqlite_chunks"] > 0

    found = extraction_for(patient_id, document_id)
    labs = {item["name"]: item for item in found["labs"]}
    assert labs["HbA1c"]["value"] == "8.2" and labs["HbA1c"]["flag"] == "H"
    assert labs["HbA1c"]["date"] == "2026-12-05"
    assert labs["Fasting Glucose"]["unit"] == "mg/dL"
    assert labs["Fasting Glucose"]["flag"] is None, "no flag printed"
    assert {v["name"]: v["value"] for v in found["vitals"]} == {
        "Blood Pressure": "138/86", "Heart Rate": "82"}
    assert found["medications"][0]["name"] == "Metformin"
    assert found["medications"][0]["frequency"] == "twice daily"
    assert found["diagnoses"][0]["name"] == "Type 2 Diabetes Mellitus"
    assert found["allergies"][0]["name"] == "Penicillin"
    assert "3 months" in found["followups"][0]["text"]


def test_docx_and_scanned_image_are_ingested(world, monkeypatch):
    word = docx.Document()
    for line in ("Synthetic discharge note", "Diagnosis: Seasonal Asthma"):
        word.add_paragraph(line)
    word.save(world["files"] / "note.docx")
    document_id = upload(monkeypatch, world["beta"], world["files"] / "note.docx", "4")
    assert extraction_for(world["beta_id"], document_id)["diagnoses"][0]["name"] == "Seasonal Asthma"

    image = Image.new("RGB", (1400, 420), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=44)
    for row, line in enumerate(("Synthetic scanned report", "Blood Pressure: 120/80 mmHg")):
        draw.text((40, 60 + row * 110), line, fill="black", font=font)
    image.save(world["files"] / "scan.png")
    image_id = upload(monkeypatch, world["beta"], world["files"] / "scan.png", "3")
    vitals = extraction_for(world["beta_id"], image_id)["vitals"]
    assert vitals and vitals[0]["value"] == "120/80"


def test_duplicate_empty_and_corrupt_uploads(world, monkeypatch):
    assert upload(monkeypatch, world["alpha"], world["files"] / "report.pdf") is None

    empty = world["files"] / "empty.pdf"
    empty.write_bytes(b"")
    with pytest.raises(ValueError):
        DocumentService.validate_file(empty)

    corrupt = world["files"] / "corrupt.pdf"
    corrupt.write_bytes(b"this is not a pdf")
    document_id = upload(monkeypatch, world["beta"], corrupt)
    assert knowledge_id(document_id) is None
    assert not ExtractionRepository.exists(document_id)
    outcomes = ReconciliationService.reconcile(world["beta"])
    assert [(d, a) for d, a, _ in outcomes] == [(document_id, "process")]
    assert outcomes[0][2].startswith("FAILED")


def test_reconciliation_repairs_vectors_and_extraction(world):
    patient_id, document_id = world["alpha_id"], world["pdf_id"]
    kid = knowledge_id(document_id)
    VectorSyncService.delete_document_vectors(patient_id, document_id, kid)
    ExtractionRepository.delete(document_id)

    actions = [(a, o) for _, a, o in ReconciliationService.reconcile(world["alpha"])]
    assert actions == [("sync vectors", "OK"), ("extract fields", "OK")]
    assert VectorSyncService.verify_sync(patient_id, document_id, kid)["synchronized"]
    assert ReconciliationService.reconcile(world["alpha"]) == []


def test_reprocessing_does_not_accumulate(world):
    patient_id, document_id = world["alpha_id"], world["pdf_id"]
    kid = knowledge_id(document_id)

    def counts():
        with get_session() as session:
            return (
                len(session.scalars(select(DocumentChunk).where(
                    DocumentChunk.knowledge_doc_id == kid)).all()),
                len(session.scalars(select(ClinicalExtraction).where(
                    ClinicalExtraction.document_id == document_id)).all()),
                len(session.scalars(select(KnowledgeDocument).where(
                    KnowledgeDocument.file_path == f"healthcare-document://{document_id}")).all()))

    before = counts()
    DocumentIngestionService.reprocess_document(world["alpha"], document_id)
    assert counts() == before
    assert VectorSyncService.verify_sync(patient_id, document_id, kid)["synchronized"]


def test_vectors_persist_in_a_new_client(world):
    """A fresh ChromaDB process reads the same vectors from disk."""
    import subprocess
    import sys
    code = ("from rag.vector_store import VectorStore;"
            f"print(VectorStore.count_document_vectors({world['pdf_id']}, {world['alpha_id']}))")
    output = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True,
        cwd=Path(__file__).resolve().parent.parent)
    assert int(output.stdout.strip()) > 0


# ---------------------------------------------------------------- security

def test_authorization_rules(world):
    alpha, beta = world["alpha_id"], world["beta_id"]
    assert AccessControl.for_patient(world["alpha"]).patient_id == alpha
    assert AccessControl.for_patient(world["doc"], alpha).patient_id == alpha
    denied = (
        (world["alpha"], beta),        # another patient
        (world["doc"], beta),          # no appointment
        (world["other_doc"], alpha),   # pending appointment only
        (world["org"], alpha),         # organizations never
        ({**world["alpha"], "role": "DOCTOR"}, beta),   # forged role
    )
    for user, patient_id in denied:
        with pytest.raises(PermissionError):
            AccessControl.for_patient(user, patient_id)
        with pytest.raises(PermissionError):
            HealthcareAssistant.ask(user, "What medications are recorded?", patient_id)


def test_no_cross_patient_leakage(world):
    context, records = records_of(world["beta"])
    for query in ("HbA1c Metformin diabetes", "Penicillin allergy"):
        results = HybridSearch.search(context, query, records)["results"]
        assert all(r["patient_id"] == world["beta_id"] for r in results)
        assert not any("Metformin" in r["text"] for r in results)
        answer = HealthcareAssistant.ask(world["beta"], query)
        returned = json.dumps({**answer, "question": ""})
        assert "Metformin" not in returned
    assert not RAGRetriever.search(world["beta"], "Metformin HbA1c", 5)["results"] or all(
        "Metformin" not in r["chunk_text"]
        for r in RAGRetriever.search(world["beta"], "Metformin HbA1c", 5)["results"])


def test_organization_sees_only_operational_data(world):
    answer = HealthcareAssistant.ask(world["org"], "Give me an organization summary of doctors")
    text = json.dumps(answer)
    assert "active doctors: 1" in text and "doc Synthetic" in text
    for secret in ("Metformin", "Diabetes", "alpha", "HbA1c"):
        assert secret not in text


# ---------------------------------------------------------- hybrid and RAG

def test_hybrid_search_on_real_stores(world):
    context, records = records_of(world["alpha"])
    outcome = HybridSearch.search(context, "Metformin twice daily", records)
    results = outcome["results"]
    assert outcome["warnings"] == [] and 0 < len(results) <= 5
    assert len({r["id"] for r in results}) == len(results)
    assert results[0]["bm25_rank"] and results[0]["vector_rank"]
    assert "Metformin" in results[0]["text"]

    empty = HybridSearch.search(context, "zebra xylophone quasar", records)
    assert empty["results"] == []


@pytest.mark.parametrize("question, expected", [
    ("What medications am I currently taking?", "Metformin"),
    ("What were my latest laboratory results?", "HbA1c"),
    ("What diagnoses have been recorded?", "Diabetes"),
    ("When is my next appointment?", "Diabetes review"),
    ("Summarize my medical history.", "Patient profile"),
    ("What follow-up recommendations were provided?", "3 months"),
    ("What is my blood pressure?", "138/86"),
])
def test_patient_questions(world, question, expected):
    answer = HealthcareAssistant.ask(world["alpha"], question)
    assert expected in answer["answer"]
    assert answer["generated_by"] is None
    assert "not a generated answer" in answer["answer"]
    assert answer["sources"] and answer["sources"][0]["ref"] == "S1"


def test_missing_information_is_reported(world):
    answer = HealthcareAssistant.ask(world["alpha"], "quasar xylophone zebra")
    assert answer["answer"] == NOT_RECORDED and answer["sources"] == []


def test_consultation_feeds_doctor_assistant_and_ehr(world, monkeypatch, capsys):
    with get_session() as session:
        appointment_id = session.scalar(select(Appointment.appointment_id).where(
            Appointment.provider_id == world["provider_id"],
            Appointment.status == "APPROVED"))
    provider = world["provider_id"]
    assert ConsultationWorkbenchRepository.start_consultation(appointment_id, provider)
    assert ConsultationWorkbenchRepository.complete_consultation(
        appointment_id, provider,
        symptoms=[{"symptom_name": "Fatigue", "severity": "Mild", "duration": 5}],
        medications=[{"medicine": "Atorvastatin", "dosage": "10 mg", "frequency": "OD",
                      "duration": 30, "instructions": "At night"}],
        followups=[{"date": (date.today() + timedelta(days=30)).isoformat(),
                    "remarks": "Lipid profile recheck"}],
        diagnosis="Dyslipidemia", notes="Advised diet control")

    answer = HealthcareAssistant.ask(
        world["doc"], "Summarize this patient's healthcare journey", world["alpha_id"])
    for expected in ("Dyslipidemia", "Atorvastatin", "Lipid profile recheck", "Fatigue"):
        assert expected in answer["answer"]

    monkeypatch.setattr(builtins, "input", lambda *_: "")
    EhrService.view_ehr(world["alpha"])
    shown = capsys.readouterr().out
    for expected in ("Fatigue", "Atorvastatin", "Metformin", "8.2", "138/86",
                     "Diabetes review", "report.pdf", "UNVERIFIED"):
        assert expected in shown
    assert "Unable to load" not in shown

    EhrService.view_ehr(world["other_doc"], world["alpha_id"])
    refused = capsys.readouterr().out
    assert "Access denied" in refused and "Metformin" not in refused

    types = {event["type"] for event in TimelineRepository.get_patient_timeline(world["alpha_id"])}
    assert {"DOCUMENT_UPLOAD", "CONSULTATION", "PRESCRIPTION"} <= types


# ------------------------------------------------------- update and delete

def test_update_then_delete_propagate(world, monkeypatch, capsys):
    document_id, patient_id = world["pdf_id"], world["alpha_id"]
    revised = make_pdf(world["files"] / "revised.pdf", [
        "SYNTHETIC TEST REPORT", "Report Date: 10/12/2026", "HbA1c: 6.9 % (4.0 - 5.6)"])
    answers = iter([str(document_id), str(revised)])
    monkeypatch.setattr(builtins, "input", lambda *_: next(answers))
    DocumentService.update_document(world["alpha"])

    found = extraction_for(patient_id, document_id)
    assert [item["value"] for item in found["labs"]] == ["6.9"]
    assert found["medications"] == []
    context, records = records_of(world["alpha"])
    HybridSearch.search(context, "HbA1c", records)
    assert not any("8.2" in r["text"] for r in records if r["type"] != "appointment")

    kid = knowledge_id(document_id)
    answers = iter([str(document_id), "YES"])
    DocumentService.delete_document(world["alpha"])

    assert not ExtractionRepository.exists(document_id)
    assert VectorStore.open_collection(RECORD_COLLECTION).get(
        where={"scope": f"patient:{patient_id}"})["ids"] == []
    assert VectorSyncService.get_stored_vector_ids(document_id, patient_id) == set()
    assert not (config.DATA_ROOT / "sanitized" / f"knowledge_document_{kid}").exists()
    context, records = records_of(world["alpha"])
    results = HybridSearch.search(context, "HbA1c report", records)["results"]
    assert not any("6.9" in r["text"] or "revised.pdf" in r["text"] for r in results)

    capsys.readouterr()
    monkeypatch.setattr(builtins, "input", lambda *_: "")
    EhrService.view_ehr(world["alpha"])
    shown = capsys.readouterr().out
    assert "6.9" not in shown and "revised.pdf" not in shown


def test_failed_transaction_rolls_back(world):
    with pytest.raises(Exception):
        DocumentRepository.create_document(
            999999, world["alpha"]["user_id"], "OTHER", "x.pdf", "x.pdf",
            "application/pdf", 1, datetime.now())
    assert DocumentRepository.get_active_documents(999999) == []


def test_fallback_embedding_is_the_hashing_model():
    assert EmbeddingService.MODEL_NAME == "hashing-vectorizer-v1"
    assert len(EmbeddingService.generate_embedding("synthetic")) == 1024
