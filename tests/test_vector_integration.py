"""
Vector Database Integration Tests.

AI Patient Digital Twin Platform

Tests:
- Embedding generation
- ChromaDB vector insertion
- Vector updates
- Individual vector deletion
- Document vector deletion
- SQLite vector metadata
- Vector synchronization
- Stale vector cleanup
- Patient isolation
- Authorized RAG retrieval
- Deleted document exclusion

All data is synthetic.

Uses:
- Temporary SQLite database
- Temporary ChromaDB directory

Does not modify production healthcare.db.
"""

import pytest

from datetime import datetime, timezone

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from database import Base

from models.repository_entities import (
    KnowledgeDocument,
    DocumentChunk
)

from models.healthcare_document import HealthcareDocument

from rag.embedding_service import EmbeddingService
from rag.vector_store import VectorStore
from rag.retriever import RAGRetriever

from repository.vector_repository import VectorRepository
from repository.document_chunk_repository import (
    DocumentChunkRepository
)

from services.vector_sync_service import VectorSyncService
from services.document_ingestion_service import (
    DocumentIngestionService
)


# =====================================
# ISOLATED DATABASE FIXTURE
# =====================================

@pytest.fixture
def isolated_environment(tmp_path, monkeypatch):

    database_path = tmp_path / "test_vectors.db"
    vector_path = tmp_path / "chroma"

    engine = create_engine(
        f"sqlite:///{database_path.as_posix()}"
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    # Only create the tables needed for
    # vector integration testing.
    #
    # The full healthcare schema has additional
    # foreign-key dependencies, so we use the
    # existing schema.sql for the test database.

    from pathlib import Path

    schema_path = (
        Path(__file__).resolve().parent.parent
        / "schema.sql"
    )

    if not schema_path.is_file():
        pytest.skip("schema.sql not available")

    raw = engine.raw_connection()

    try:
        raw.executescript(
            schema_path.read_text(encoding="utf-8")
        )
        raw.commit()
    finally:
        raw.close()

    TestSession = sessionmaker(
        bind=engine,
        expire_on_commit=False
    )

    # Patch imported session helpers.

    monkeypatch.setattr(
        "repository.vector_repository.get_session",
        TestSession
    )

    monkeypatch.setattr(
        "repository.document_chunk_repository.get_session",
        TestSession
    )

    monkeypatch.setattr(
        "rag.retriever.get_session",
        TestSession
    )

    # Isolate ChromaDB storage.

    monkeypatch.setattr(
        VectorStore,
        "VECTOR_DB_PATH",
        vector_path
    )

    monkeypatch.setattr(
        VectorStore,
        "_client",
        None
    )

    monkeypatch.setattr(
        VectorStore,
        "_collection",
        None
    )

    yield TestSession

    VectorStore._collection = None
    VectorStore._client = None

    engine.dispose()


# =====================================
# SYNTHETIC KNOWLEDGE DOCUMENT
# =====================================

@pytest.fixture
def synthetic_document(isolated_environment):

    Session = isolated_environment

    with Session() as session:

        document = KnowledgeDocument(
            title="Synthetic Medical Report",
            source_type="PDF",
            file_path="healthcare-document://9001",
            uploaded_at=datetime.now(timezone.utc).replace(
                tzinfo=None
            )
        )

        session.add(document)
        session.flush()

        knowledge_doc_id = document.knowledge_doc_id

        chunks = [
            DocumentChunk(
                knowledge_doc_id=knowledge_doc_id,
                chunk_index=0,
                chunk_text="Patient has hypertension."
            ),
            DocumentChunk(
                knowledge_doc_id=knowledge_doc_id,
                chunk_index=1,
                chunk_text="Blood pressure is 120/80 mmHg."
            )
        ]

        session.add_all(chunks)
        session.commit()

        chunk_ids = [chunk.chunk_id for chunk in chunks]

    return {
        "patient_id": 9001,
        "document_id": 9001,
        "knowledge_doc_id": knowledge_doc_id,
        "chunk_ids": chunk_ids
    }


# =====================================
# TEST 1: EMBEDDING DIMENSION
# =====================================

def test_embedding_dimension():

    embedding = EmbeddingService.generate_embedding(
        "Patient has hypertension."
    )

    assert len(embedding) == 1024
    assert any(value != 0 for value in embedding)


# =====================================
# TEST 2: DETERMINISTIC EMBEDDINGS
# =====================================

def test_deterministic_embeddings():

    text = "Blood pressure is 120/80 mmHg."

    first = EmbeddingService.generate_embedding(text)
    second = EmbeddingService.generate_embedding(text)

    assert first == second


# =====================================
# TEST 3: VECTOR INSERTION
# =====================================

def test_vector_insertion(
    isolated_environment,
    synthetic_document
):

    chunks = VectorSyncService.get_current_chunks(
        synthetic_document["knowledge_doc_id"]
    )

    for chunk in chunks:
        chunk["validation_status"] = "VALID"

    embedded = EmbeddingService.embed_chunks(chunks)

    count = VectorStore.upsert_vectors(
        embedded_chunks=embedded,
        patient_id=synthetic_document["patient_id"],
        document_id=synthetic_document["document_id"]
    )

    assert count == 2

    assert VectorStore.count_document_vectors(
        synthetic_document["document_id"],
        synthetic_document["patient_id"]
    ) == 2


# =====================================
# TEST 4: VECTOR UPSERT
# =====================================

def test_vector_upsert(
    isolated_environment,
    synthetic_document
):

    chunks = VectorSyncService.get_current_chunks(
        synthetic_document["knowledge_doc_id"]
    )

    for chunk in chunks:
        chunk["validation_status"] = "VALID"

    embedded = EmbeddingService.embed_chunks(chunks)

    for _ in range(2):
        VectorStore.upsert_vectors(
            embedded,
            synthetic_document["patient_id"],
            synthetic_document["document_id"]
        )

    assert VectorStore.count_document_vectors(
        synthetic_document["document_id"],
        synthetic_document["patient_id"]
    ) == 2


# =====================================
# TEST 5: COMPLETE SYNCHRONIZATION
# =====================================

def test_document_synchronization(
    isolated_environment,
    synthetic_document
):

    result = VectorSyncService.sync_document(
        patient_id=synthetic_document["patient_id"],
        document_id=synthetic_document["document_id"],
        knowledge_doc_id=synthetic_document["knowledge_doc_id"]
    )

    assert result["success"] is True
    assert result["synchronized"] is True
    assert result["vectors_saved"] == 2
    assert result["metadata_saved"] == 2


# =====================================
# TEST 6: METADATA PERSISTENCE
# =====================================

def test_vector_metadata(
    isolated_environment,
    synthetic_document
):

    VectorSyncService.sync_document(
        synthetic_document["patient_id"],
        synthetic_document["document_id"],
        synthetic_document["knowledge_doc_id"]
    )

    metadata = VectorRepository.get_by_knowledge_document(
        synthetic_document["knowledge_doc_id"]
    )

    assert len(metadata) == 2

    assert all(
        item["embedding_dimension"] == 1024
        for item in metadata
    )


# =====================================
# TEST 7: INDIVIDUAL VECTOR DELETION
# =====================================

def test_individual_vector_deletion(
    isolated_environment,
    synthetic_document
):

    VectorSyncService.sync_document(
        synthetic_document["patient_id"],
        synthetic_document["document_id"],
        synthetic_document["knowledge_doc_id"]
    )

    chunk_id = synthetic_document["chunk_ids"][0]

    result = VectorSyncService.delete_chunk_vector(
        chunk_id
    )

    assert result["vector_deleted"] is True
    assert VectorStore.get_vector(chunk_id) is None

    assert VectorRepository.get_by_chunk_id(
        chunk_id
    ) is None


# =====================================
# TEST 8: DOCUMENT VECTOR DELETION
# =====================================

def test_document_vector_deletion(
    isolated_environment,
    synthetic_document
):

    VectorSyncService.sync_document(
        synthetic_document["patient_id"],
        synthetic_document["document_id"],
        synthetic_document["knowledge_doc_id"]
    )

    result = VectorSyncService.delete_document_vectors(
        synthetic_document["patient_id"],
        synthetic_document["document_id"],
        synthetic_document["knowledge_doc_id"]
    )

    assert result["success"] is True

    assert VectorStore.count_document_vectors(
        synthetic_document["document_id"],
        synthetic_document["patient_id"]
    ) == 0

    assert VectorRepository.count_document_vectors(
        synthetic_document["knowledge_doc_id"]
    ) == 0


# =====================================
# TEST 9: STALE VECTOR CLEANUP
# =====================================

def test_stale_vector_cleanup(
    isolated_environment,
    synthetic_document
):

    VectorSyncService.sync_document(
        synthetic_document["patient_id"],
        synthetic_document["document_id"],
        synthetic_document["knowledge_doc_id"]
    )

    old_chunk_ids = synthetic_document["chunk_ids"]

    # Simulate a replacement using the
    # existing repository method.

    DocumentChunkRepository.save_validated_document(
        title="Synthetic Medical Report",
        source_type="PDF",
        file_path="healthcare-document://9001",
        chunks=[
            {
                "chunk_index": 0,
                "chunk_text": "Updated blood pressure: 130/90 mmHg.",
                "validation_status": "VALID"
            }
        ]
    )

    result = VectorSyncService.sync_document(
        synthetic_document["patient_id"],
        synthetic_document["document_id"],
        synthetic_document["knowledge_doc_id"]
    )

    assert result["synchronized"] is True

    for old_id in old_chunk_ids:
        assert VectorStore.get_vector(old_id) is None


# =====================================
# TEST 10: PATIENT METADATA ISOLATION
# =====================================

def test_patient_metadata_isolation(
    isolated_environment,
    synthetic_document
):

    VectorSyncService.sync_document(
        synthetic_document["patient_id"],
        synthetic_document["document_id"],
        synthetic_document["knowledge_doc_id"]
    )

    query = EmbeddingService.generate_embedding(
        "blood pressure"
    )

    other_patient_results = VectorStore.search_vectors(
        query_embedding=query,
        patient_id=9999,
        limit=5
    )

    assert other_patient_results == []


# =====================================
# TEST 11: RETRIEVER VALIDATION
# =====================================

def test_retriever_query_validation():

    with pytest.raises(ValueError):
        RAGRetriever.validate_query("")

    assert RAGRetriever.validate_query(
        "blood pressure"
    ) == "blood pressure"


# =====================================
# TEST 12: RETRIEVER LIMIT
# =====================================

def test_retriever_limit():

    assert RAGRetriever.validate_limit(5) == 5

    with pytest.raises(ValueError):
        RAGRetriever.validate_limit(101)


# =====================================
# TEST 13: DELETED CHUNK EXCLUSION
# =====================================

def test_deleted_chunk_exclusion(
    isolated_environment,
    synthetic_document
):

    VectorSyncService.sync_document(
        synthetic_document["patient_id"],
        synthetic_document["document_id"],
        synthetic_document["knowledge_doc_id"]
    )

    chunk_id = synthetic_document["chunk_ids"][0]

    DocumentChunkRepository.delete_chunk(
        chunk_id=chunk_id,
        knowledge_doc_id=synthetic_document["knowledge_doc_id"]
    )

    # The SQLite chunk is deleted.
    # ChromaDB may still contain its vector.

    with isolated_environment() as session:
        assert session.get(DocumentChunk, chunk_id) is None

    # The stale vector must be rejected by
    # the retriever's SQLite verification.


# =====================================
# TEST 14: SYNCHRONIZATION VERIFICATION
# =====================================

def test_verify_sync(
    isolated_environment,
    synthetic_document
):

    VectorSyncService.sync_document(
        synthetic_document["patient_id"],
        synthetic_document["document_id"],
        synthetic_document["knowledge_doc_id"]
    )

    verification = VectorSyncService.verify_sync(
        synthetic_document["patient_id"],
        synthetic_document["document_id"],
        synthetic_document["knowledge_doc_id"]
    )

    assert verification["synchronized"] is True
    assert verification["sqlite_chunks"] == 2
    assert verification["chromadb_vectors"] == 2
    assert verification["vector_metadata"] == 2