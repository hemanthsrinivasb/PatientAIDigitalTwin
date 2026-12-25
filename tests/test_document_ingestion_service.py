"""DocumentIngestionService against a real temporary database."""
from datetime import datetime, timezone

import pytest

from conftest import make_doctor, make_patient
from repository.document_repository import DocumentRepository
from services.access_control import AccessControl
from services.document_ingestion_service import DocumentIngestionService as Service


def add_document(user, name="report.docx", text="Diagnosis: Hypertension", exists=True):
    """Register a document for a patient in the application's managed storage."""
    from docx import Document

    patient_id = AccessControl.identify(user).patient_id
    path = Service.DOCUMENT_ROOT / f"patient_{patient_id}" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if exists:
        document = Document()
        document.add_paragraph("SYNTHETIC TEST RECORD")
        document.add_paragraph(text)
        document.save(str(path))
    uploaded = datetime.now(timezone.utc).replace(tzinfo=None)
    return DocumentRepository.create_document(
        patient_id, user["user_id"], "LAB_REPORT", name, path,
        "application/docx", 1, uploaded)


@pytest.fixture
def patient(db):
    return make_patient()


def test_valid_patient_session():
    assert Service.validate_patient_session({"user_id": 1, "role": "PATIENT"}) == 1


@pytest.mark.parametrize("session", [
    {"user_id": 2, "role": "DOCTOR"}, None, {"role": "PATIENT"}])
def test_invalid_session(session):
    with pytest.raises(PermissionError):
        Service.validate_patient_session(session)


def test_authorized_document(patient):
    document_id = add_document(patient)
    document = Service.get_authorized_document(patient, document_id)
    assert document["document_id"] == document_id and document["status"] == "ACTIVE"


def test_document_access_denied(patient):
    document_id = add_document(patient)
    other = make_patient("other", 2)
    with pytest.raises(PermissionError):
        Service.get_authorized_document(other, document_id)
    with pytest.raises(PermissionError):
        Service.get_authorized_document(patient, 999)
    with pytest.raises(PermissionError):
        Service.get_authorized_document(make_doctor(), document_id)


def test_invalid_document_id(patient):
    with pytest.raises(ValueError):
        Service.get_authorized_document(patient, "invalid")


def test_missing_document_path():
    with pytest.raises(ValueError):
        Service.validate_document_path("")


def test_path_outside_document_storage(tmp_path):
    external = tmp_path / "external.pdf"
    external.write_bytes(b"%PDF-1.4")
    with pytest.raises(PermissionError):
        Service.validate_document_path(external)


def test_process_status_chunks_and_reprocess(patient):
    document_id = add_document(patient)
    assert Service.get_ingestion_status(patient, document_id)["status"] == "NOT_PROCESSED"
    assert Service.get_document_chunks(patient, document_id) == []

    result = Service.process_document(patient, document_id)
    assert result["success"] and result["operation"] == "CREATED"
    assert result["chunks_saved"] > 0 and result["vector_status"] == "SYNCHRONIZED"

    status = Service.get_ingestion_status(patient, document_id)
    assert status["status"] == "PROCESSED"
    assert status["chunk_count"] == result["chunks_saved"]
    chunks = Service.get_document_chunks(patient, document_id)
    assert any("Hypertension" in chunk["chunk_text"] for chunk in chunks)
    assert Service.search_document(patient, document_id, "Hypertension")

    again = Service.reprocess_document(patient, document_id)
    assert again["knowledge_doc_id"] == result["knowledge_doc_id"]
    assert len(Service.get_document_chunks(patient, document_id)) == len(chunks)


def test_processing_failure(patient):
    document_id = add_document(patient, name="missing.docx", exists=False)
    with pytest.raises(FileNotFoundError):
        Service.process_document(patient, document_id)
    assert Service.get_ingestion_status(patient, document_id)["status"] == "NOT_PROCESSED"
