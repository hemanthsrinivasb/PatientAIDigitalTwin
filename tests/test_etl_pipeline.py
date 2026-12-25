"""
Automated ETL Sanitization Tests.

AI Patient Digital Twin Platform
Sprint 2 - ETL Validation

Tests:
- Encoding repair
- Text sanitization
- Clinical symbol preservation
- Duplicate detection
- Chunk validation
- End-to-end ETL processing
- Validation report generation

Uses synthetic data only.
No database modifications.
"""

import copy

import pytest

from data_processing.encoding_fixer import EncodingFixer
from data_processing.text_sanitizer import TextSanitizer
from data_processing.duplicate_detector import DuplicateDetector
from data_processing.chunk_validator import ChunkValidator
from data_processing.validation_report import ValidationReport
from data_processing.etl_pipeline import ETLPipeline


# =====================================
# SYNTHETIC TEST DATA
# =====================================

@pytest.fixture
def document_info():

    return {
        "knowledge_doc_id": 999,
        "document_name": "synthetic_report.pdf",
        "document_type": "PDF",
        "source_reference": "synthetic-test-document"
    }


@pytest.fixture
def sample_chunks():

    return [
        {
            "chunk_id": 101,
            "knowledge_doc_id": 999,
            "document_name": "synthetic_report.pdf",
            "chunk_index": 0,
            "page": 1,
            "chapter": "Medical History",
            "chunk_text": (
                "Patientâ€™s medical history includes "
                "hypertension."
            )
        },
        {
            "chunk_id": 102,
            "knowledge_doc_id": 999,
            "document_name": "synthetic_report.pdf",
            "chunk_index": 1,
            "page": 2,
            "chapter": "Clinical Observations",
            "chunk_text": (
                "Blood   Pressure: 120/80 mmHg\n"
                "HbA1c: 6.5%\n"
                "Blood Group: O+"
            )
        },
        {
            "chunk_id": 103,
            "knowledge_doc_id": 999,
            "document_name": "synthetic_report.pdf",
            "chunk_index": 2,
            "page": 2,
            "chapter": "Clinical Observations",
            "chunk_text": (
                "Blood Pressure: 120/80 mmHg\n"
                "HbA1c: 6.5%\n"
                "Blood Group: O+"
            )
        },
        {
            "chunk_id": 104,
            "knowledge_doc_id": 999,
            "document_name": "synthetic_report.pdf",
            "chunk_index": 3,
            "page": 3,
            "chapter": "Treatment",
            "chunk_text": (
                "Medication prescribed. "
                "Follow-up recommended."
            )
        },
        {
            "chunk_id": 105,
            "knowledge_doc_id": 999,
            "document_name": "synthetic_report.pdf",
            "chunk_index": 4,
            "page": 4,
            "chapter": "Treatment",
            "chunk_text": (
                "Follow-up recommended. "
                "Patient education provided."
            )
        },
        {
            "chunk_id": 106,
            "knowledge_doc_id": 999,
            "document_name": "synthetic_report.pdf",
            "chunk_index": 5,
            "page": 5,
            "chunk_text": ""
        }
    ]


# =====================================
# TEST 1: ENCODING REPAIR
# =====================================

def test_encoding_repair():

    result = EncodingFixer.fix_text(
        "Patientâ€™s medical history"
    )

    assert result["cleaned_text"] in (
        "Patient's medical history",
        "Patient’s medical history"
    )

    assert result["was_modified"] is True

    assert result["requires_review"] is False
    
# =====================================
# TEST 2: WHITESPACE SANITIZATION
# =====================================

def test_whitespace_sanitization():

    result = TextSanitizer.sanitize_text(
        "Blood   Pressure:   120/80 mmHg"
    )

    assert result["sanitized_text"] == (
        "Blood Pressure: 120/80 mmHg"
    )


# =====================================
# TEST 3: CLINICAL SYMBOL PRESERVATION
# =====================================

def test_clinical_symbols():

    text = (
        "HbA1c: 6.5%\n"
        "Blood Group: O+\n"
        "Temperature: 37°C\n"
        "Dosage: 500 µg"
    )

    result = TextSanitizer.sanitize_text(
        text
    )

    cleaned = result["sanitized_text"]

    assert "6.5%" in cleaned
    assert "O+" in cleaned
    assert "37°C" in cleaned
    assert "500 µg" in cleaned


# =====================================
# TEST 4: EXACT DUPLICATES
# =====================================

def test_exact_duplicates():

    chunks = [
        {
            "chunk_id": 1,
            "document_id": 1,
            "chunk_text": "Patient has hypertension."
        },
        {
            "chunk_id": 2,
            "document_id": 1,
            "chunk_text": "Patient has hypertension."
        }
    ]

    result = DuplicateDetector.remove_duplicates(
        chunks
    )

    assert len(result["unique_chunks"]) == 1

    assert result["statistics"][
        "exact_duplicates"
    ] == 1


# =====================================
# TEST 5: NORMALIZED DUPLICATES
# =====================================

def test_normalized_duplicates():

    chunks = [
        {
            "chunk_id": 1,
            "document_id": 1,
            "chunk_text": "Patient has diabetes."
        },
        {
            "chunk_id": 2,
            "document_id": 1,
            "chunk_text": "Patient   has diabetes."
        }
    ]

    result = DuplicateDetector.remove_duplicates(
        chunks
    )

    assert len(result["unique_chunks"]) == 1

    assert result["statistics"][
        "normalized_duplicates"
    ] == 1


# =====================================
# TEST 6: PRESERVE OVERLAP
# =====================================

def test_sliding_window_overlap():

    chunks = [
        {
            "chunk_id": 1,
            "document_id": 1,
            "chunk_text": (
                "Patient has hypertension. "
                "Follow-up advised."
            )
        },
        {
            "chunk_id": 2,
            "document_id": 1,
            "chunk_text": (
                "Follow-up advised. "
                "Medication prescribed."
            )
        }
    ]

    result = DuplicateDetector.remove_duplicates(
        chunks
    )

    assert len(result["unique_chunks"]) == 2


# =====================================
# TEST 7: EMPTY CHUNK REJECTION
# =====================================

def test_empty_chunk_rejected():

    chunk = {
        "chunk_id": 1,
        "document_id": 1,
        "chunk_text": "   "
    }

    result = ChunkValidator.validate_chunk(
        chunk
    )

    assert result["validation_status"] == (
        "REJECTED"
    )


# =====================================
# TEST 8: SUSPICIOUS OCR CONTENT
# =====================================

def test_suspicious_ocr():

    chunk = {
        "chunk_id": 1,
        "document_id": 1,
        "chunk_text": (
            "Patient medical report \uFFFD"
        )
    }

    result = ChunkValidator.validate_chunk(
        chunk
    )

    assert result["validation_status"] == (
        "REVIEW_REQUIRED"
    )


# =====================================
# TEST 9: MISSING DOCUMENT REFERENCE
# =====================================

def test_missing_document_reference():

    chunk = {
        "chunk_id": 1,
        "chunk_text": "Patient has hypertension."
    }

    result = ChunkValidator.validate_chunk(
        chunk
    )

    assert result["validation_status"] == (
        "REJECTED"
    )


# =====================================
# TEST 10: END-TO-END ETL
# =====================================

def test_end_to_end_etl(
    document_info,
    sample_chunks
):

    original = copy.deepcopy(
        sample_chunks
    )

    result = ETLPipeline.process_chunks(
        document_info=document_info,
        chunks=sample_chunks,
        save_output=False
    )

    assert result["success"] is True

    assert result["input_chunks"] == 6

    assert result["duplicate_chunks"] == 1

    assert result["rejected_chunks"] == 1

    assert result["valid_chunks"] >= 3

    # Input records must remain unchanged.

    assert sample_chunks == original


# =====================================
# TEST 11: VALIDATION REPORT
# =====================================

def test_validation_report(
    document_info,
    sample_chunks
):

    result = ETLPipeline.process_chunks(
        document_info=document_info,
        chunks=sample_chunks,
        save_output=False
    )

    report = result["report"]

    summary = report["summary"]

    assert summary[
        "reconciliation_passed"
    ] is True

    assert (
        summary["total_input_chunks"]
        ==
        summary["valid_chunks"]
        + summary["review_required_chunks"]
        + summary["rejected_chunks"]
        + summary["duplicate_chunks"]
    )


# =====================================
# TEST 12: NO FILE OUTPUT
# =====================================

def test_no_file_output(
    document_info,
    sample_chunks
):

    result = ETLPipeline.process_chunks(
        document_info=document_info,
        chunks=sample_chunks,
        save_output=False
    )

    assert result["sanitized_output_path"] is None

    assert result["validation_report_path"] is None


# =====================================
# TEST 13: METADATA PRESERVATION
# =====================================

def test_metadata_preservation(
    document_info,
    sample_chunks
):

    result = ETLPipeline.process_chunks(
        document_info=document_info,
        chunks=sample_chunks,
        save_output=False
    )

    output_chunks = (
        result["output"]["chunks"]
        + result["output"]["review_required_chunks"]
    )

    matching = [
        chunk
        for chunk in output_chunks
        if chunk["chunk_id"] == 101
    ]

    assert len(matching) == 1

    assert matching[0]["chapter"] == (
        "Medical History"
    )

    assert matching[0]["page"] == 1


# =====================================
# TEST 14: DIFFERENT CLINICAL VALUES
# =====================================

def test_different_clinical_values():

    result = DuplicateDetector.remove_duplicates([
        {
            "chunk_id": 1,
            "document_id": 1,
            "chunk_text": "HbA1c: 6.5%"
        },
        {
            "chunk_id": 2,
            "document_id": 1,
            "chunk_text": "HbA1c: 8.5%"
        }
    ])

    assert len(result["unique_chunks"]) == 2