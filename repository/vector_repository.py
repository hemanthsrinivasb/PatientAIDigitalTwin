"""
Vector Metadata Repository.

AI Patient Digital Twin Platform
Vector Database Integration

Responsibilities:
- Store vector metadata using SQLAlchemy
- Link SQLite chunks with ChromaDB vectors (columns of document_chunks)
- Update existing metadata
- Retrieve vector references
- Delete obsolete metadata
- Identify chunks without embeddings

ORM model:
- DocumentChunk (vector_store_reference, embedding_model,
  embedding_dimension, embedded_at)

This repository manages SQLite metadata only.

ChromaDB operations are handled separately
by rag/vector_store.py.
"""

from datetime import datetime, timezone

from sqlalchemy import select, update, func

from database import get_session

from models.repository_entities import DocumentChunk

from rag.embedding_service import EmbeddingService


class VectorRepository:
    """
    SQLAlchemy repository for vector metadata.

    Does not directly access ChromaDB.
    """

    # =====================================
    # VALIDATE POSITIVE ID
    # =====================================

    @staticmethod
    def validate_id(value, name):
        """
        Validate a positive integer identifier.
        """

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
    # CONVERT ORM RECORD TO DICTIONARY
    # =====================================

    @staticmethod
    def to_dict(record):
        """
        Convert vector metadata into a dictionary.
        """

        return {
            "vector_id": record.chunk_id,
            "chunk_id": record.chunk_id,
            "vector_store_reference": (
                record.vector_store_reference
            ),
            "embedding_model": record.embedding_model,
            "embedding_dimension": (
                record.embedding_dimension
            ),
            "embedded_at": (
                record.embedded_at.isoformat()
                if record.embedded_at
                else None
            )
        }

    # =====================================
    # SAVE VECTOR METADATA
    # =====================================

    @classmethod
    def save_vector_metadata(
        cls,
        chunk_id,
        vector_store_reference,
        embedding_model=None,
        embedding_dimension=None
    ):
        """
        Insert or update vector metadata.

        Validates that the associated SQLite
        document chunk exists.

        Returns the stored metadata dictionary.
        """

        cls.validate_id(
            chunk_id,
            "Chunk ID"
        )

        if (
            not isinstance(vector_store_reference, str)
            or not vector_store_reference.strip()
        ):
            raise ValueError(
                "Vector store reference is required."
            )

        expected_reference = f"chunk_{chunk_id}"

        if vector_store_reference != expected_reference:
            raise ValueError(
                "Vector reference does not match chunk ID."
            )

        if embedding_model is None:
            embedding_model = EmbeddingService.MODEL_NAME

        if embedding_dimension is None:
            embedding_dimension = (
                EmbeddingService.EMBEDDING_DIMENSION
            )

        if (
            not isinstance(embedding_model, str)
            or not embedding_model.strip()
        ):
            raise ValueError(
                "Embedding model is required."
            )

        if (
            embedding_model != EmbeddingService.MODEL_NAME
            or embedding_dimension
            != EmbeddingService.EMBEDDING_DIMENSION
        ):
            raise ValueError(
                "Embedding configuration mismatch."
            )

        timestamp = datetime.now(
            timezone.utc
        ).replace(tzinfo=None)

        with get_session() as session:

            with session.begin():

                chunk = session.get(
                    DocumentChunk,
                    chunk_id
                )

                if chunk is None:
                    raise ValueError(
                        "Associated document chunk not found."
                    )

                chunk.vector_store_reference = vector_store_reference
                chunk.embedding_model = embedding_model
                chunk.embedding_dimension = embedding_dimension
                chunk.embedded_at = timestamp

                session.flush()

                record = chunk
                result = cls.to_dict(record)

        return result

    # =====================================
    # SAVE MULTIPLE VECTOR METADATA RECORDS
    # =====================================

    @classmethod
    def save_batch(cls, records):
        """
        Save metadata for multiple vectors.

        Each record requires:
        - chunk_id
        - vector_store_reference

        Note:
        Each record currently uses its own
        transaction through save_vector_metadata().
        """

        if not isinstance(records, list):
            raise TypeError(
                "Records must be a list."
            )

        results = []

        for record in records:

            if not isinstance(record, dict):
                raise TypeError(
                    "Each record must be a dictionary."
                )

            saved = cls.save_vector_metadata(
                chunk_id=record.get("chunk_id"),
                vector_store_reference=record.get(
                    "vector_store_reference"
                ),
                embedding_model=record.get(
                    "embedding_model"
                ),
                embedding_dimension=record.get(
                    "embedding_dimension"
                )
            )

            results.append(saved)

        return results

    # =====================================
    # GET VECTOR METADATA BY CHUNK ID
    # =====================================

    @classmethod
    def get_by_chunk_id(cls, chunk_id):
        """
        Retrieve vector metadata for a chunk.

        Returns a dictionary or None.
        """

        cls.validate_id(
            chunk_id,
            "Chunk ID"
        )

        with get_session() as session:

            record = session.get(DocumentChunk, chunk_id)

            if record is None or record.vector_store_reference is None:
                return None

            return cls.to_dict(record)

    # =====================================
    # GET METADATA FOR KNOWLEDGE DOCUMENT
    # =====================================

    @classmethod
    def get_by_knowledge_document(
        cls,
        knowledge_doc_id
    ):
        """
        Retrieve all vector metadata associated
        with a knowledge document.

        Reads the
        vector columns on document_chunks.
        """

        cls.validate_id(
            knowledge_doc_id,
            "Knowledge Document ID"
        )

        with get_session() as session:

            statement = (
                select(DocumentChunk)
                .where(
                    DocumentChunk.knowledge_doc_id
                    == knowledge_doc_id,
                    DocumentChunk.vector_store_reference.is_not(None)
                )
                .order_by(
                    DocumentChunk.chunk_index,
                    DocumentChunk.chunk_id
                )
            )

            records = session.scalars(
                statement
            ).all()

            return [
                cls.to_dict(record)
                for record in records
            ]

    # =====================================
    # COUNT DOCUMENT VECTOR METADATA
    # =====================================

    @classmethod
    def count_document_vectors(
        cls,
        knowledge_doc_id
    ):
        """
        Count vector metadata records for
        a knowledge document.
        """

        cls.validate_id(
            knowledge_doc_id,
            "Knowledge Document ID"
        )

        with get_session() as session:

            count = session.scalar(
                select(func.count(DocumentChunk.chunk_id))
                .where(
                    DocumentChunk.knowledge_doc_id
                    == knowledge_doc_id,
                    DocumentChunk.vector_store_reference.is_not(None)
                )
            )

            return count or 0

    # =====================================
    # FIND CHUNKS WITHOUT VECTOR METADATA
    # =====================================

    @classmethod
    def get_unembedded_chunks(
        cls,
        knowledge_doc_id
    ):
        """
        Identify SQLite chunks without
        associated vector metadata.

        Uses an outer join.
        """

        cls.validate_id(
            knowledge_doc_id,
            "Knowledge Document ID"
        )

        with get_session() as session:

            statement = (
                select(DocumentChunk)
                .where(
                    DocumentChunk.knowledge_doc_id
                    == knowledge_doc_id,
                    DocumentChunk.vector_store_reference.is_(None)
                )
                .order_by(
                    DocumentChunk.chunk_index
                )
            )

            chunks = session.scalars(
                statement
            ).all()

            return [
                {
                    "chunk_id": chunk.chunk_id,
                    "knowledge_doc_id": (
                        chunk.knowledge_doc_id
                    ),
                    "chunk_index": chunk.chunk_index,
                    "chunk_text": chunk.chunk_text
                }
                for chunk in chunks
            ]

    # =====================================
    # DELETE METADATA
    # =====================================

    @staticmethod
    def _clear(*conditions):
        """Forget the vector of matching chunks; return how many had one."""
        with get_session() as session:
            with session.begin():
                return session.execute(
                    update(DocumentChunk)
                    .where(
                        DocumentChunk.vector_store_reference.is_not(None),
                        *conditions
                    )
                    .values(
                        vector_store_reference=None,
                        embedding_model=None,
                        embedding_dimension=None,
                        embedded_at=None
                    )
                ).rowcount

    @classmethod
    def delete_by_chunk_id(cls, chunk_id):
        """
        Delete SQLite vector metadata for one chunk.

        ChromaDB vector deletion must be coordinated
        by VectorSyncService.
        """
        cls.validate_id(chunk_id, "Chunk ID")
        return cls._clear(DocumentChunk.chunk_id == chunk_id)

    @classmethod
    def delete_by_chunk_ids(cls, chunk_ids):
        """Delete vector metadata for multiple chunk IDs."""
        if not isinstance(chunk_ids, list):
            raise TypeError("Chunk IDs must be a list.")
        if not chunk_ids:
            return 0
        for chunk_id in chunk_ids:
            cls.validate_id(chunk_id, "Chunk ID")
        return cls._clear(DocumentChunk.chunk_id.in_(chunk_ids))

    @classmethod
    def delete_by_knowledge_document(cls, knowledge_doc_id):
        """
        Delete metadata of all chunks of a knowledge document.

        Does not delete SQLite chunks or ChromaDB vectors.
        """
        cls.validate_id(knowledge_doc_id, "Knowledge Document ID")
        return cls._clear(
            DocumentChunk.knowledge_doc_id == knowledge_doc_id)


# =====================================
# STANDALONE READ-ONLY TEST
# =====================================

def main():

    print("\n" + "=" * 70)
    print("VECTOR METADATA REPOSITORY TEST")
    print("=" * 70)

    knowledge_doc_id = int(
        input(
            "\nEnter Knowledge Document ID: "
        ).strip()
    )

    metadata = (
        VectorRepository.get_by_knowledge_document(
            knowledge_doc_id
        )
    )

    unembedded = (
        VectorRepository.get_unembedded_chunks(
            knowledge_doc_id
        )
    )

    print("\nStored Vector Metadata:", len(metadata))

    print("Chunks Without Metadata:", len(unembedded))

    print("\n" + "=" * 70)


if __name__ == "__main__":
    main()