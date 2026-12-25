"""
Patient-Authorized RAG Retriever.

AI Patient Digital Twin Platform
Vector Database Integration

Responsibilities:
- Validate authenticated patient
- Generate query embeddings
- Search ChromaDB
- Verify SQLite document ownership
- Exclude deleted documents
- Exclude obsolete chunks
- Verify vector metadata
- Return authorized retrieval results

SQLite is the source of truth.

This module performs retrieval only.
It does not generate LLM responses.
"""

import logging

from sqlalchemy import select

from database import get_session

from models.healthcare_document import HealthcareDocument

from models.repository_entities import (
    KnowledgeDocument,
    DocumentChunk,
)

from services.document_ingestion_service import (
    DocumentIngestionService
)

from rag.embedding_service import EmbeddingService
from rag.vector_store import VectorStore


logger = logging.getLogger(__name__)


class RAGRetriever:
    """
    Patient-authorized vector retriever.

    Every ChromaDB result is verified against
    current SQLAlchemy database records.
    """

    MAX_RESULTS = 20
    DEFAULT_RESULTS = 5

    # =====================================
    # VALIDATE QUERY
    # =====================================

    @staticmethod
    def validate_query(query):
        """
        Validate a patient search query.
        """

        if not isinstance(query, str):
            raise TypeError(
                "Search query must be a string."
            )

        query = query.strip()

        if not query:
            raise ValueError(
                "Search query cannot be empty."
            )

        if len(query) > 2000:
            raise ValueError(
                "Search query exceeds 2000 characters."
            )

        return query

    # =====================================
    # VALIDATE RESULT LIMIT
    # =====================================

    @classmethod
    def validate_limit(cls, limit):

        if (
            isinstance(limit, bool)
            or not isinstance(limit, int)
            or not 1 <= limit <= cls.MAX_RESULTS
        ):
            raise ValueError(
                "Result limit must be between 1 and 20."
            )

        return limit

    # =====================================
    # VERIFY PATIENT
    # =====================================

    @staticmethod
    def get_authorized_patient_id(user_data):
        """
        Resolve the authenticated patient
        using existing application authorization.
        """

        return DocumentIngestionService.get_patient_id(
            user_data
        )

    # =====================================
    # VERIFY VECTOR SEARCH RESULT
    # =====================================

    @staticmethod
    def verify_result(
        session,
        match,
        patient_id
    ):
        """
        Verify one ChromaDB result against SQLite.

        Checks:
        - Metadata structure
        - Patient identity
        - Active healthcare document
        - Knowledge document association
        - Current chunk existence
        - Vector metadata consistency
        - Embedding model compatibility

        Returns:
            Authorized result or None.
        """

        metadata = match.get("metadata")

        if not isinstance(metadata, dict):
            return None

        chunk_id = metadata.get("chunk_id")
        document_id = metadata.get("document_id")
        knowledge_doc_id = metadata.get(
            "knowledge_doc_id"
        )

        for value in (
            chunk_id,
            document_id,
            knowledge_doc_id
        ):
            if (
                isinstance(value, bool)
                or not isinstance(value, int)
                or value <= 0
            ):
                return None

        if metadata.get("patient_id") != patient_id:
            return None

        if (
            metadata.get("embedding_model")
            != EmbeddingService.MODEL_NAME
        ):
            return None

        if (
            metadata.get("embedding_dimension")
            != EmbeddingService.EMBEDDING_DIMENSION
        ):
            return None

        expected_vector_id = (
            VectorStore.get_vector_id(chunk_id)
        )

        if match.get("vector_id") != expected_vector_id:
            return None

        # =====================================
        # VERIFY ACTIVE DOCUMENT OWNERSHIP
        # =====================================

        document = session.scalar(
            select(HealthcareDocument).where(
                HealthcareDocument.document_id
                == document_id,

                HealthcareDocument.patient_id
                == patient_id,

                HealthcareDocument.status
                == "ACTIVE"
            )
        )

        if document is None:
            return None

        # =====================================
        # VERIFY KNOWLEDGE DOCUMENT LINK
        # =====================================

        knowledge_document = session.scalar(
            select(KnowledgeDocument).where(
                KnowledgeDocument.knowledge_doc_id
                == knowledge_doc_id,

                KnowledgeDocument.file_path
                == f"healthcare-document://{document_id}"
            )
        )

        if knowledge_document is None:
            return None

        # =====================================
        # VERIFY CURRENT SQLITE CHUNK
        # =====================================

        chunk = session.scalar(
            select(DocumentChunk).where(
                DocumentChunk.chunk_id == chunk_id,
                DocumentChunk.knowledge_doc_id
                == knowledge_doc_id
            )
        )

        if chunk is None:
            return None

        if (
            not isinstance(chunk.chunk_text, str)
            or not chunk.chunk_text.strip()
        ):
            return None

        # Ensure vector text matches current
        # SQLite chunk text.

        if match.get("chunk_text") != chunk.chunk_text:
            return None

        # =====================================
        # VERIFY SQLITE VECTOR METADATA
        # =====================================

        if (
            chunk.vector_store_reference != expected_vector_id
            or chunk.embedding_model != EmbeddingService.MODEL_NAME
            or chunk.embedding_dimension
            != EmbeddingService.EMBEDDING_DIMENSION
        ):
            return None

        distance = match.get("distance")

        if (
            not isinstance(distance, (int, float))
            or isinstance(distance, bool)
        ):
            return None

        return {
            "chunk_id": chunk.chunk_id,
            "chunk_index": chunk.chunk_index,
            "knowledge_doc_id": knowledge_doc_id,
            "document_id": document_id,
            "document_name": document.file_name,
            "document_type": document.document_type,
            "chunk_text": chunk.chunk_text,
            "vector_id": expected_vector_id,
            "distance": float(distance),
            "embedding_model": (
                EmbeddingService.MODEL_NAME
            )
        }

    # =====================================
    # SEARCH PATIENT DOCUMENTS
    # =====================================

    @classmethod
    def search(
        cls,
        user_data,
        query,
        limit=5
    ):
        """
        Search authorized patient documents.

        Workflow:
        1. Validate query
        2. Authenticate patient
        3. Generate query embedding
        4. Search ChromaDB
        5. Verify each match against SQLite
        6. Return authorized results
        """

        query = cls.validate_query(query)
        limit = cls.validate_limit(limit)

        patient_id = cls.get_authorized_patient_id(
            user_data
        )

        query_embedding = (
            EmbeddingService.generate_embedding(
                query
            )
        )

        # Retrieve more candidates than requested
        # because some may be stale or unauthorized.

        candidate_limit = min(
            cls.MAX_RESULTS * 5,
            max(limit * 5, limit)
        )

        matches = VectorStore.search_vectors(
            query_embedding=query_embedding,
            patient_id=patient_id,
            limit=candidate_limit
        )

        authorized_results = []
        seen_chunks = set()

        with get_session() as session:

            for match in matches:

                result = cls.verify_result(
                    session=session,
                    match=match,
                    patient_id=patient_id
                )

                if result is None:
                    continue

                chunk_id = result["chunk_id"]

                if chunk_id in seen_chunks:
                    continue

                seen_chunks.add(chunk_id)

                authorized_results.append(result)

                if len(authorized_results) >= limit:
                    break

        return {
            "patient_id": patient_id,
            "query": query,
            "total_results": len(
                authorized_results
            ),
            "results": authorized_results
        }

    # =====================================
    # DISPLAY SEARCH RESULTS
    # =====================================

    @staticmethod
    def display_results(result):
        """
        Display authorized retrieval results.

        Intended for the authenticated
        patient console.
        """

        width = 70

        print("\n" + "=" * width)
        print(
            "PATIENT DOCUMENT SEARCH RESULTS".center(
                width
            )
        )
        print("=" * width)

        print(
            f"\nQuery: {result['query']}"
        )

        print(
            f"Results Found: {result['total_results']}"
        )

        if not result["results"]:
            print(
                "\nNo relevant authorized "
                "document chunks found."
            )
            print("=" * width)
            return

        for index, chunk in enumerate(
            result["results"],
            start=1
        ):

            print("\n" + "-" * width)

            print(f"Result       : {index}")
            print(
                f"Document     : "
                f"{chunk['document_name']}"
            )
            print(
                f"Document ID  : "
                f"{chunk['document_id']}"
            )
            print(
                f"Chunk ID     : "
                f"{chunk['chunk_id']}"
            )
            print(
                f"Chunk Index  : "
                f"{chunk['chunk_index']}"
            )
            print(
                f"Distance     : "
                f"{chunk['distance']:.4f}"
            )

            print("\nRelevant Text:")
            print(chunk["chunk_text"])

        print("\n" + "=" * width)


# =====================================
# SAFE IMPORT TEST
# =====================================

if __name__ == "__main__":
    print(
        "RAGRetriever loaded successfully."
    )
    print(
        "Search must be invoked through "
        "an authenticated patient session."
    )