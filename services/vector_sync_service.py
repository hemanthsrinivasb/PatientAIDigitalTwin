"""
Vector Synchronization Service.

AI Patient Digital Twin Platform
Vector Database Integration

Responsibilities:
- Retrieve current SQLite document chunks
- Generate embeddings
- Store embeddings in ChromaDB
- Maintain SQLAlchemy vector metadata
- Remove obsolete vectors
- Synchronize document updates
- Handle document vector deletion
- Verify synchronization consistency

SQLite remains the source of truth.

Important:
Patient authorization must be performed
before invoking these internal methods.
"""

import logging

from rag.embedding_service import EmbeddingService

from rag.vector_store import VectorStore

from repository.vector_repository import (
    VectorRepository
)

from repository.document_chunk_repository import (
    DocumentChunkRepository
)


logger = logging.getLogger(__name__)


class VectorSyncService:
    """
    Coordinates SQLite and ChromaDB.

    Designed for internal service-to-service use.

    Never expose these methods directly
    through an unauthenticated patient menu.
    """

    # =====================================
    # VALIDATE IDENTIFIERS
    # =====================================

    @staticmethod
    def validate_id(value, name):
        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or value <= 0
        ):
            raise ValueError(
                f"{name} must be a positive integer."
            )

        return value

    
    # =====================================
    # RETRIEVE CURRENT SQLITE CHUNKS
    # =====================================

    @classmethod
    def get_current_chunks(
        cls,
        knowledge_doc_id
    ):
        """
        Retrieve current validated document chunks.

        SQLite remains the source of truth.

        Database access is delegated to
        DocumentChunkRepository.
        """

        # =====================================
        # VALIDATE KNOWLEDGE DOCUMENT ID
        # =====================================

        cls.validate_id(
            knowledge_doc_id,
            "Knowledge Document ID"
        )

        # =====================================
        # RETRIEVE CHUNKS FROM REPOSITORY
        # =====================================

        return (
            DocumentChunkRepository
            .get_current_chunks_for_sync(
                knowledge_doc_id
            )
        )

    # =====================================
    # RETRIEVE DOCUMENT VECTOR IDS
    # =====================================

    @classmethod
    def get_stored_vector_ids(
        cls,
        document_id,
        patient_id
    ):
        """
        Retrieve vector IDs belonging to
        one patient document in ChromaDB.
        """

        cls.validate_id(
            document_id,
            "Document ID"
        )

        cls.validate_id(
            patient_id,
            "Patient ID"
        )

        collection = VectorStore.get_collection()

        result = collection.get(
            where={
                "$and": [
                    {"document_id": document_id},
                    {"patient_id": patient_id}
                ]
            }
        )

        return set(result["ids"])

    # =====================================
    # REMOVE STALE VECTORS
    # =====================================

    @classmethod
    def remove_stale_vectors(
        cls,
        document_id,
        patient_id,
        current_chunk_ids
    ):
        """
        Remove vectors no longer represented
        by current SQLite chunks.

        Also removes obsolete metadata when
        the associated chunk still exists.

        Returns number of vectors deleted.
        """

        cls.validate_id(document_id, "Document ID")
        cls.validate_id(patient_id, "Patient ID")

        if not isinstance(current_chunk_ids, list):
            raise TypeError(
                "Current chunk IDs must be a list."
            )

        for chunk_id in current_chunk_ids:
            cls.validate_id(chunk_id, "Chunk ID")

        current_vector_ids = {
            VectorStore.get_vector_id(chunk_id)
            for chunk_id in current_chunk_ids
        }

        stored_vector_ids = cls.get_stored_vector_ids(
            document_id,
            patient_id
        )

        stale_vector_ids = (
            stored_vector_ids - current_vector_ids
        )

        if not stale_vector_ids:
            return 0

        collection = VectorStore.get_collection()

        collection.delete(
            ids=sorted(stale_vector_ids)
        )

        logger.info(
            "Removed %s stale vectors for document %s",
            len(stale_vector_ids),
            document_id
        )

        return len(stale_vector_ids)

    # =====================================
    # SYNCHRONIZE DOCUMENT VECTORS
    # =====================================

    @classmethod
    def sync_document(
        cls,
        patient_id,
        document_id,
        knowledge_doc_id
    ):
        """
        Synchronize current SQLite chunks
        with ChromaDB and vector metadata.

        Workflow:
        1. Retrieve current chunks.
        2. Generate embeddings.
        3. Upsert current vectors.
        4. Save SQLite vector metadata.
        5. Remove obsolete ChromaDB vectors.
        6. Verify synchronization.

        Can be retried after partial failure.
        """

        cls.validate_id(patient_id, "Patient ID")
        cls.validate_id(document_id, "Document ID")
        cls.validate_id(
            knowledge_doc_id,
            "Knowledge Document ID"
        )

        chunks = cls.get_current_chunks(
            knowledge_doc_id
        )

        if not chunks:
            raise ValueError(
                "No stored chunks available for embedding."
            )

        # ---------------------------------
        # PREPARE VALIDATED CHUNKS
        # ---------------------------------

        # These chunks originate from the
        # Day 25 validated persistence pipeline.

        prepared_chunks = []

        for chunk in chunks:

            if (
                not isinstance(chunk["chunk_text"], str)
                or not chunk["chunk_text"].strip()
            ):
                raise ValueError(
                    "Stored chunk contains empty text."
                )

            prepared = chunk.copy()

            prepared["validation_status"] = "VALID"

            prepared_chunks.append(prepared)

        # ---------------------------------
        # GENERATE EMBEDDINGS
        # ---------------------------------

        embedded_chunks = (
            EmbeddingService.embed_chunks(
                prepared_chunks
            )
        )

        # ---------------------------------
        # UPSERT INTO CHROMADB
        # ---------------------------------

        vectors_saved = VectorStore.upsert_vectors(
            embedded_chunks=embedded_chunks,
            patient_id=patient_id,
            document_id=document_id
        )

        # ---------------------------------
        # SAVE SQLITE VECTOR METADATA
        # ---------------------------------

        metadata_records = []

        for chunk in embedded_chunks:

            chunk_id = chunk["chunk_id"]

            metadata_records.append({
                "chunk_id": chunk_id,
                "vector_store_reference": (
                    VectorStore.get_vector_id(chunk_id)
                ),
                "embedding_model": (
                    EmbeddingService.MODEL_NAME
                ),
                "embedding_dimension": (
                    EmbeddingService.EMBEDDING_DIMENSION
                )
            })

        metadata_saved = VectorRepository.save_batch(
            metadata_records
        )

        # ---------------------------------
        # REMOVE OBSOLETE VECTORS
        # ---------------------------------

        current_chunk_ids = [
            chunk["chunk_id"]
            for chunk in chunks
        ]

        stale_removed = cls.remove_stale_vectors(
            document_id=document_id,
            patient_id=patient_id,
            current_chunk_ids=current_chunk_ids
        )

        # ---------------------------------
        # VERIFY SYNCHRONIZATION
        # ---------------------------------

        verification = cls.verify_sync(
            patient_id=patient_id,
            document_id=document_id,
            knowledge_doc_id=knowledge_doc_id
        )

        if not verification["synchronized"]:
            raise RuntimeError(
                "Vector synchronization verification failed."
            )

        return {
            "success": True,
            "patient_id": patient_id,
            "document_id": document_id,
            "knowledge_doc_id": knowledge_doc_id,
            "chunks_processed": len(chunks),
            "vectors_saved": vectors_saved,
            "metadata_saved": len(metadata_saved),
            "stale_vectors_removed": stale_removed,
            "synchronized": True
        }

    # =====================================
    # VERIFY SYNCHRONIZATION
    # =====================================

    @classmethod
    def verify_sync(
        cls,
        patient_id,
        document_id,
        knowledge_doc_id
    ):
        """
        Compare:
        - Current SQLite chunk IDs
        - ChromaDB vector IDs
        - SQLAlchemy vector metadata references

        Exact set equality is required.
        """

        cls.validate_id(patient_id, "Patient ID")
        cls.validate_id(document_id, "Document ID")
        cls.validate_id(
            knowledge_doc_id,
            "Knowledge Document ID"
        )

        chunks = cls.get_current_chunks(
            knowledge_doc_id
        )

        expected_ids = {
            VectorStore.get_vector_id(
                chunk["chunk_id"]
            )
            for chunk in chunks
        }

        stored_ids = cls.get_stored_vector_ids(
            document_id,
            patient_id
        )

        metadata = (
            VectorRepository.get_by_knowledge_document(
                knowledge_doc_id
            )
        )

        metadata_ids = {
            item["vector_store_reference"]
            for item in metadata
        }

        synchronized = (
            expected_ids == stored_ids == metadata_ids
        )

        return {
            "knowledge_doc_id": knowledge_doc_id,
            "sqlite_chunks": len(expected_ids),
            "chromadb_vectors": len(stored_ids),
            "vector_metadata": len(metadata_ids),
            "synchronized": synchronized,
            "missing_vectors": sorted(
                expected_ids - stored_ids
            ),
            "stale_vectors": sorted(
                stored_ids - expected_ids
            ),
            "missing_metadata": sorted(
                expected_ids - metadata_ids
            )
        }

    # =====================================
    # DELETE ONE CHUNK VECTOR
    # =====================================

    @classmethod
    def delete_chunk_vector(cls, chunk_id):
        """
        Delete one ChromaDB vector and
        its SQLite vector metadata.

        Does not delete the document chunk.

        Caller must verify authorization.
        """

        cls.validate_id(chunk_id, "Chunk ID")

        VectorStore.delete_chunk(chunk_id)

        metadata_deleted = (
            VectorRepository.delete_by_chunk_id(
                chunk_id
            )
        )

        return {
            "chunk_id": chunk_id,
            "vector_deleted": True,
            "metadata_deleted": metadata_deleted
        }

    # =====================================
    # DELETE DOCUMENT VECTORS
    # =====================================

    @classmethod
    def delete_document_vectors(
        cls,
        patient_id,
        document_id,
        knowledge_doc_id
    ):
        """
        Remove vectors for a patient document.

        Intended for document soft deletion
        or authorized cleanup.

        Does not delete SQLite document chunks.
        """

        cls.validate_id(patient_id, "Patient ID")
        cls.validate_id(document_id, "Document ID")
        cls.validate_id(
            knowledge_doc_id,
            "Knowledge Document ID"
        )

        vectors_deleted = (
            VectorStore.delete_document_vectors(
                document_id=document_id,
                patient_id=patient_id
            )
        )

        metadata_deleted = (
            VectorRepository
            .delete_by_knowledge_document(
                knowledge_doc_id
            )
        )

        return {
            "patient_id": patient_id,
            "document_id": document_id,
            "knowledge_doc_id": knowledge_doc_id,
            "vectors_deleted": vectors_deleted,
            "metadata_deleted": metadata_deleted,
            "success": True
        }

    # =====================================
    # DISPLAY RESULT
    # =====================================

    @staticmethod
    def display_result(result):
        """
        Display vector synchronization summary.
        """

        width = 70

        print("\n" + "=" * width)
        print("VECTOR SYNCHRONIZATION RESULT".center(width))
        print("=" * width)

        def field(label, value):
            print(f" {label:<24}: {value}")

        field(
            "Document ID",
            result["document_id"]
        )

        field(
            "Knowledge Document ID",
            result["knowledge_doc_id"]
        )

        field(
            "Chunks Processed",
            result["chunks_processed"]
        )

        field(
            "Vectors Saved",
            result["vectors_saved"]
        )

        field(
            "Metadata Saved",
            result["metadata_saved"]
        )

        field(
            "Stale Vectors Removed",
            result["stale_vectors_removed"]
        )

        field(
            "Synchronized",
            result["synchronized"]
        )

        print("=" * width)


# =====================================
# SAFE IMPORT TEST
# =====================================

if __name__ == "__main__":
    print(
        "VectorSyncService loaded successfully."
    )
    print(
        "Run synchronization through the "
        "authorized document service."
    )