# tests/test_document_pipeline_integration.py

"""
Sprint 2 End-to-End Document Pipeline Integration Tests.

Tests:
- Real PDF processing
- Real DOCX processing
- SQLite chunk persistence
- Document reprocessing
- Patient ownership enforcement

Uses an isolated temporary SQLite database.
Does not modify healthcare.db.
"""


from pathlib import Path

import pymupdf
import pytest

from docx import Document

from conftest import make_patient
from data_processing.processor import DocumentProcessor
from repository.document_chunk_repository import (
    DocumentChunkRepository
)
from repository.document_repository import DocumentRepository
from services.access_control import AccessControl
from services.document_ingestion_service import DocumentIngestionService


# =====================================
# SYNTHETIC PDF
# =====================================

@pytest.fixture
def sample_pdf(tmp_path):

    file_path = tmp_path / "medical_report.pdf"

    document = pymupdf.open()

    page = document.new_page()

    page.insert_text(
        (72, 72),
        "1. Patient Information\n"
        "Patient Name: Test Patient\n"
        "1.1 Medical History\n"
        "Diagnosis: Hypertension\n"
        "Medication: Metformin 500 mg"
    )

    document.save(str(file_path))
    document.close()

    return file_path


# =====================================
# SYNTHETIC DOCX
# =====================================

@pytest.fixture
def sample_docx(tmp_path):

    file_path = tmp_path / "medical_report.docx"

    document = Document()

    document.add_heading(
        "1. Patient Information",
        level=1
    )

    document.add_paragraph(
        "Patient Name: Test Patient"
    )

    document.add_heading(
        "1.1 Medical History",
        level=2
    )

    document.add_paragraph(
        "Diagnosis: Hypertension"
    )

    document.save(file_path)

    return file_path


# =====================================
# TEST 1: PDF PROCESSING
# =====================================

def test_pdf_processing(sample_pdf, tmp_path):

    result = DocumentProcessor.process(
        file_path=sample_pdf,
        output_dir=tmp_path / "processed"
    )

    assert result["processing_status"] == "SUCCESS"

    assert result["document_type"] == "PDF"

    assert len(result["chunks"]) > 0

    assert Path(result["output_path"]).exists()


# =====================================
# TEST 2: DOCX PROCESSING
# =====================================

def test_docx_processing(sample_docx, tmp_path):

    result = DocumentProcessor.process(
        file_path=sample_docx,
        output_dir=tmp_path / "processed"
    )

    assert result["processing_status"] == "SUCCESS"

    assert result["document_type"] == "DOCX"

    assert len(result["chunks"]) > 0


# =====================================
# TEST 3: SQLITE CHUNK PERSISTENCE AND REPLACEMENT
# =====================================

def save(file_path, texts):
    return DocumentChunkRepository.save_validated_document(
        title=file_path.name,
        source_type="PDF",
        file_path="healthcare-document://1",
        chunks=[
            {"chunk_id": index, "chunk_index": index, "chunk_text": text,
             "validation_status": "VALID"}
            for index, text in enumerate(texts, start=1)
        ]
    )


def test_sqlite_chunk_persistence(db, sample_pdf):

    result = DocumentProcessor.process(file_path=sample_pdf, save_json=False)
    texts = [chunk["chunk_text"] for chunk in result["chunks"]]

    saved = save(sample_pdf, texts)

    chunks = DocumentChunkRepository.get_chunks_by_document(
        saved["knowledge_doc_id"])
    assert len(chunks) == saved["chunks_saved"] == len(texts)
    assert any("Hypertension" in chunk["chunk_text"] for chunk in chunks)


def test_document_reprocessing(db, sample_pdf):

    saved = save(sample_pdf, ["First version.", "Second chunk."])
    replaced = save(sample_pdf, ["Updated medical information."])

    assert replaced["knowledge_doc_id"] == saved["knowledge_doc_id"]
    chunks = DocumentChunkRepository.get_chunks_by_document(
        saved["knowledge_doc_id"])
    assert [chunk["chunk_text"] for chunk in chunks] == [
        "Updated medical information."]


# =====================================
# TEST 5: PATIENT OWNERSHIP
# =====================================

def test_patient_document_ownership(db, sample_pdf):

    patient = make_patient()
    document_id = DocumentRepository.create_document(
        AccessControl.identify(patient).patient_id, patient["user_id"],
        "LAB_REPORT", sample_pdf.name, sample_pdf, "application/pdf", 1, None)

    authorized = DocumentIngestionService.get_authorized_document(
        patient, document_id)
    assert authorized["document_id"] == document_id

    with pytest.raises(PermissionError):
        DocumentIngestionService.get_authorized_document(
            {"user_id": 999, "role": "PATIENT"}, document_id)
