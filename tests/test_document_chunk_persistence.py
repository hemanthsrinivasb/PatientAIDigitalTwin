"""
Day 25 - SQLAlchemy Chunk Persistence Tests.

Uses an isolated temporary SQLite database.
Does not modify healthcare.db.
"""

import pytest

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from database import Base

from models.repository_entities import (
    KnowledgeDocument,
    DocumentChunk
)

from repository.document_chunk_repository import (
    DocumentChunkRepository
)


@pytest.fixture
def test_database(tmp_path, monkeypatch):

    database_path = tmp_path / "test_chunks.db"

    engine = create_engine(
        f"sqlite:///{database_path.as_posix()}"
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(
        engine,
        tables=[
            KnowledgeDocument.__table__,
            DocumentChunk.__table__
        ]
    )

    TestSession = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False
    )

    monkeypatch.setattr(
        "repository.document_chunk_repository.get_session",
        TestSession
    )

    yield TestSession

    engine.dispose()


@pytest.fixture
def valid_chunks():

    return [
        {
            "chunk_id": 101,
            "chunk_index": 0,
            "chunk_text": "Patient has hypertension.",
            "validation_status": "VALID"
        },
        {
            "chunk_id": 102,
            "chunk_index": 1,
            "chunk_text": "Blood pressure: 120/80 mmHg.",
            "validation_status": "VALID"
        }
    ]


def test_create_and_store_chunks(
    test_database,
    valid_chunks
):

    result = DocumentChunkRepository.save_validated_document(
        title="Synthetic Report",
        source_type="PDF",
        file_path="test://document-001",
        chunks=valid_chunks
    )

    assert result["operation"] == "CREATED"
    assert result["chunks_saved"] == 2
    assert result["knowledge_doc_id"] > 0


def test_retrieve_stored_chunks(
    test_database,
    valid_chunks
):

    result = DocumentChunkRepository.save_validated_document(
        title="Synthetic Report",
        source_type="PDF",
        file_path="test://document-002",
        chunks=valid_chunks
    )

    chunks = DocumentChunkRepository.get_chunks_by_document(
        result["knowledge_doc_id"]
    )

    assert len(chunks) == 2

    assert chunks[0]["chunk_text"] == (
        "Patient has hypertension."
    )

    assert chunks[1]["chunk_text"] == (
        "Blood pressure: 120/80 mmHg."
    )


def test_chunk_mapping(
    test_database,
    valid_chunks
):

    result = DocumentChunkRepository.save_validated_document(
        title="Mapping Test",
        source_type="DOCX",
        file_path="test://document-003",
        chunks=valid_chunks
    )

    mapping = result["chunk_mapping"]

    assert len(mapping) == 2

    assert mapping[0]["source_chunk_id"] == 101
    assert mapping[1]["source_chunk_id"] == 102

    assert mapping[0]["stored_chunk_id"] > 0
    assert mapping[1]["stored_chunk_id"] > 0


def test_reprocessing_replaces_chunks(
    test_database,
    valid_chunks
):

    first = DocumentChunkRepository.save_validated_document(
        title="Reprocessing Test",
        source_type="PDF",
        file_path="test://document-004",
        chunks=valid_chunks
    )

    replacement = [
        {
            "chunk_index": 0,
            "chunk_text": "Updated clinical information.",
            "validation_status": "VALID"
        }
    ]

    second = DocumentChunkRepository.save_validated_document(
        title="Reprocessing Test",
        source_type="PDF",
        file_path="test://document-004",
        chunks=replacement
    )

    assert first["knowledge_doc_id"] == second["knowledge_doc_id"]
    assert second["operation"] == "UPDATED"

    stored = DocumentChunkRepository.get_chunks_by_document(
        second["knowledge_doc_id"]
    )

    assert len(stored) == 1
    assert stored[0]["chunk_text"] == (
        "Updated clinical information."
    )


def test_invalid_chunks_rejected(
    test_database
):

    with pytest.raises(ValueError):

        DocumentChunkRepository.save_validated_document(
            title="Invalid Test",
            source_type="PDF",
            file_path="test://document-005",
            chunks=[
                {
                    "chunk_text": "",
                    "validation_status": "REJECTED"
                }
            ]
        )


def test_failed_reprocessing_preserves_chunks(
    test_database,
    valid_chunks
):

    first = DocumentChunkRepository.save_validated_document(
        title="Rollback Test",
        source_type="PDF",
        file_path="test://document-006",
        chunks=valid_chunks
    )

    with pytest.raises(ValueError):

        DocumentChunkRepository.save_validated_document(
            title="Rollback Test",
            source_type="PDF",
            file_path="test://document-006",
            chunks=[
                {
                    "chunk_text": "",
                    "validation_status": "REJECTED"
                }
            ]
        )

    stored = DocumentChunkRepository.get_chunks_by_document(
        first["knowledge_doc_id"]
    )

    assert len(stored) == 2


def test_duplicate_reference_reuses_document(
    test_database,
    valid_chunks
):

    first = DocumentChunkRepository.save_validated_document(
        title="Duplicate Reference",
        source_type="PDF",
        file_path="test://document-007",
        chunks=valid_chunks
    )

    second = DocumentChunkRepository.save_validated_document(
        title="Duplicate Reference",
        source_type="PDF",
        file_path="test://document-007",
        chunks=valid_chunks
    )

    assert first["knowledge_doc_id"] == second["knowledge_doc_id"]

    assert DocumentChunkRepository.count_chunks(
        first["knowledge_doc_id"]
    ) == 2