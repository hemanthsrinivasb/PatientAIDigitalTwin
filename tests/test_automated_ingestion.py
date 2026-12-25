"""
Automated Document Ingestion Tests.

AI Patient Digital Twin Platform
Day 25 - End-to-End Ingestion

Tests:
- Patient authorization
- Extraction and chunking
- ETL before persistence
- Validated chunk storage
- Duplicate removal
- Failure handling
- Reprocessing
- Output finalization

Uses synthetic data and mocks.

Does not modify healthcare.db.
"""

from pathlib import Path
from unittest.mock import patch

import pytest

from services.document_ingestion_service import (
    DocumentIngestionService
)


# =====================================
# TEST DATA
# =====================================

@pytest.fixture(autouse=True)
def mocked_field_extraction():
    """Field extraction is covered with real storage in test_end_to_end.py."""
    with patch.object(
        DocumentIngestionService,
        "extract_fields",
        return_value={"method": "rules"}
    ):
        yield


@pytest.fixture
def patient_session():
    return {
        "user_id": 10,
        "role": "PATIENT"
    }


@pytest.fixture
def sample_document(tmp_path):

    path = tmp_path / "synthetic_report.pdf"
    path.write_bytes(b"synthetic-test-document")

    return {
        "document_id": 5,
        "patient_id": 10,
        "file_name": "synthetic_report.pdf",
        "file_path": str(path),
        "status": "ACTIVE"
    }


@pytest.fixture
def processing_result():

    return {
        "document_type": "PDF",
        "chunks": [
            {
                "chunk_index": 0,
                "chunk_text": (
                    "Patient has hypertension."
                )
            },
            {
                "chunk_index": 1,
                "chunk_text": (
                    "Blood Pressure: 120/80 mmHg"
                )
            }
        ],
        "output_path": "synthetic_raw.json",
        "summary": {
            "total_chunks": 2
        }
    }


@pytest.fixture
def etl_result():

    return {
        "processing_status": "COMPLETED",
        "validated_chunks": [
            {
                "chunk_index": 0,
                "chunk_text": (
                    "Patient has hypertension."
                ),
                "validation_status": "VALID"
            }
        ],
        "valid_chunks": 1,
        "review_required_chunks": 0,
        "rejected_chunks": 0,
        "duplicate_chunks": 1,
        "output": {},
        "report": {}
    }


@pytest.fixture
def saved_result():

    return {
        "knowledge_doc_id": 20,
        "chunks_saved": 1,
        "operation": "CREATED",
        "chunk_mapping": [
            {
                "source_chunk_id": None,
                "source_chunk_index": 0,
                "stored_chunk_id": 101,
                "stored_chunk_index": 0
            }
        ]
    }


@pytest.fixture
def finalized_result():

    return {
        "sanitized_output_path": "synthetic_sanitized.json",
        "validation_report_path": "synthetic_validation.json"
    }


# =====================================
# TEST 1: INVALID SESSION
# =====================================

def test_invalid_patient_session():

    with pytest.raises(PermissionError):

        DocumentIngestionService.validate_patient_session(
            {
                "user_id": 10,
                "role": "DOCTOR"
            }
        )


# =====================================
# TEST 2: INVALID DOCUMENT ID
# =====================================

def test_invalid_document_id(patient_session):

    with patch.object(
        DocumentIngestionService,
        "get_patient_id",
        return_value=10
    ):

        with pytest.raises(ValueError):

            DocumentIngestionService.get_authorized_document(
                patient_session,
                -1
            )


# =====================================
# TEST 3: UNAUTHORIZED DOCUMENT
# =====================================

def test_unauthorized_document(
    patient_session
):

    with patch.object(
        DocumentIngestionService,
        "get_patient_id",
        return_value=10
    ), patch(
        "services.document_ingestion_service."
        "DocumentIngestionRepository.get_authorized_document",
        return_value=None
    ):

        with pytest.raises(PermissionError):

            DocumentIngestionService.get_authorized_document(
                patient_session,
                999
            )


# =====================================
# TEST 4: SUCCESSFUL INGESTION
# =====================================

def test_successful_ingestion(
    patient_session,
    sample_document,
    processing_result,
    etl_result,
    saved_result,
    finalized_result
):

    with patch.object(
        DocumentIngestionService,
        "get_authorized_document",
        return_value=sample_document
    ), patch.object(
        DocumentIngestionService,
        "validate_document_path",
        return_value=Path(
            sample_document["file_path"]
        )
    ), patch(
        "services.document_ingestion_service.DocumentProcessor"
    ) as mock_processor, patch(
        "services.document_ingestion_service.ETLPipeline"
    ) as mock_etl, patch(
        "services.document_ingestion_service.DocumentChunkRepository"
    ) as mock_repository:

        mock_processor.process.return_value = (
            processing_result
        )

        mock_etl.process_chunks.return_value = (
            etl_result
        )

        mock_repository.save_validated_document.return_value = (
            saved_result
        )

        mock_etl.finalize_output.return_value = (
            finalized_result
        )

        result = DocumentIngestionService.process_document(
            patient_session,
            5
        )

        assert result["success"] is True
        assert result["chunks_saved"] == 1
        assert result["valid_chunks"] == 1
        assert result["duplicate_chunks"] == 1
        assert result["output_status"] == "SAVED"

        mock_etl.process_chunks.assert_called_once()
        mock_repository.save_validated_document.assert_called_once()
        mock_etl.finalize_output.assert_called_once()


# =====================================
# TEST 5: ETL BEFORE PERSISTENCE
# =====================================

def test_etl_runs_before_database_save(
    patient_session,
    sample_document,
    processing_result,
    etl_result,
    saved_result,
    finalized_result
):

    execution_order = []

    with patch.object(
        DocumentIngestionService,
        "get_authorized_document",
        return_value=sample_document
    ), patch.object(
        DocumentIngestionService,
        "validate_document_path",
        return_value=Path(
            sample_document["file_path"]
        )
    ), patch(
        "services.document_ingestion_service.DocumentProcessor"
    ) as processor, patch(
        "services.document_ingestion_service.ETLPipeline"
    ) as etl, patch(
        "services.document_ingestion_service.DocumentChunkRepository"
    ) as repository:

        processor.process.return_value = processing_result

        def run_etl(**kwargs):
            execution_order.append("ETL")
            return etl_result

        def save_chunks(**kwargs):
            execution_order.append("DATABASE")
            return saved_result

        etl.process_chunks.side_effect = run_etl
        etl.finalize_output.return_value = finalized_result

        repository.save_validated_document.side_effect = (
            save_chunks
        )

        DocumentIngestionService.process_document(
            patient_session,
            5
        )

        assert execution_order == [
            "ETL",
            "DATABASE"
        ]


# =====================================
# TEST 6: NO VALID CHUNKS
# =====================================

def test_no_valid_chunks_preserves_database(
    patient_session,
    sample_document,
    processing_result,
    etl_result
):

    etl_result["validated_chunks"] = []
    etl_result["valid_chunks"] = 0

    with patch.object(
        DocumentIngestionService,
        "get_authorized_document",
        return_value=sample_document
    ), patch.object(
        DocumentIngestionService,
        "validate_document_path",
        return_value=Path(
            sample_document["file_path"]
        )
    ), patch(
        "services.document_ingestion_service.DocumentProcessor"
    ) as processor, patch(
        "services.document_ingestion_service.ETLPipeline"
    ) as etl, patch(
        "services.document_ingestion_service.DocumentChunkRepository"
    ) as repository:

        processor.process.return_value = processing_result
        etl.process_chunks.return_value = etl_result

        with pytest.raises(ValueError):

            DocumentIngestionService.process_document(
                patient_session,
                5
            )

        repository.save_validated_document.assert_not_called()


# =====================================
# TEST 7: DATABASE FAILURE
# =====================================

def test_database_failure(
    patient_session,
    sample_document,
    processing_result,
    etl_result
):

    with patch.object(
        DocumentIngestionService,
        "get_authorized_document",
        return_value=sample_document
    ), patch.object(
        DocumentIngestionService,
        "validate_document_path",
        return_value=Path(
            sample_document["file_path"]
        )
    ), patch(
        "services.document_ingestion_service.DocumentProcessor"
    ) as processor, patch(
        "services.document_ingestion_service.ETLPipeline"
    ) as etl, patch(
        "services.document_ingestion_service.DocumentChunkRepository"
    ) as repository:

        processor.process.return_value = processing_result
        etl.process_chunks.return_value = etl_result

        repository.save_validated_document.side_effect = (
            RuntimeError("Simulated database failure")
        )

        with pytest.raises(RuntimeError):

            DocumentIngestionService.process_document(
                patient_session,
                5
            )

        etl.finalize_output.assert_not_called()


# =====================================
# TEST 8: OUTPUT FINALIZATION FAILURE
# =====================================

def test_output_finalization_failure(
    patient_session,
    sample_document,
    processing_result,
    etl_result,
    saved_result
):

    with patch.object(
        DocumentIngestionService,
        "get_authorized_document",
        return_value=sample_document
    ), patch.object(
        DocumentIngestionService,
        "validate_document_path",
        return_value=Path(
            sample_document["file_path"]
        )
    ), patch(
        "services.document_ingestion_service.DocumentProcessor"
    ) as processor, patch(
        "services.document_ingestion_service.ETLPipeline"
    ) as etl, patch(
        "services.document_ingestion_service.DocumentChunkRepository"
    ) as repository:

        processor.process.return_value = processing_result
        etl.process_chunks.return_value = etl_result

        repository.save_validated_document.return_value = (
            saved_result
        )

        etl.finalize_output.side_effect = (
            OSError("Simulated output failure")
        )

        result = DocumentIngestionService.process_document(
            patient_session,
            5
        )

        assert result["success"] is True
        assert result["output_status"] == "FAILED"
        assert result["sanitized_output_path"] is None


# =====================================
# TEST 9: REPROCESSING
# =====================================

def test_reprocessing_delegates_to_pipeline(
    patient_session
):

    with patch.object(
        DocumentIngestionService,
        "process_document",
        return_value={"success": True}
    ) as process:

        result = DocumentIngestionService.reprocess_document(
            patient_session,
            5
        )

        assert result["success"] is True
        process.assert_called_once()


# =====================================
# TEST 10: DELETED DOCUMENT
# =====================================

def test_deleted_document_rejected(
    patient_session,
    sample_document
):

    sample_document["status"] = "DELETED"

    with patch.object(
        DocumentIngestionService,
        "get_authorized_document",
        return_value=sample_document
    ):

        with pytest.raises(PermissionError):

            DocumentIngestionService.process_document(
                patient_session,
                5
            )


# =====================================
# TEST 11: VALID CHUNKS ONLY
# =====================================

def test_only_valid_chunks_are_persisted(
    patient_session,
    sample_document,
    processing_result,
    etl_result,
    saved_result,
    finalized_result
):

    with patch.object(
        DocumentIngestionService,
        "get_authorized_document",
        return_value=sample_document
    ), patch.object(
        DocumentIngestionService,
        "validate_document_path",
        return_value=Path(
            sample_document["file_path"]
        )
    ), patch(
        "services.document_ingestion_service.DocumentProcessor"
    ) as processor, patch(
        "services.document_ingestion_service.ETLPipeline"
    ) as etl, patch(
        "services.document_ingestion_service.DocumentChunkRepository"
    ) as repository:

        processor.process.return_value = processing_result
        etl.process_chunks.return_value = etl_result

        repository.save_validated_document.return_value = (
            saved_result
        )

        etl.finalize_output.return_value = (
            finalized_result
        )

        DocumentIngestionService.process_document(
            patient_session,
            5
        )

        saved_chunks = (
            repository.save_validated_document.call_args
            .kwargs["chunks"]
        )

        assert len(saved_chunks) == 1

        assert all(
            chunk["validation_status"] == "VALID"
            for chunk in saved_chunks
        )