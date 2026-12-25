"""
ChromaDB Vector Store.

AI Patient Digital Twin Platform
Vector Database Integration

Responsibilities:
- Initialize persistent ChromaDB
- Store document chunk embeddings
- Update existing embeddings
- Search vectors using cosine similarity
- Delete individual chunk vectors
- Delete all vectors belonging to a document
- Verify vector counts

Embedding backend:
HashingVectorizer, 1024 dimensions.

Patient authorization is enforced by the
service/retrieval layer, not this repository.
"""

from pathlib import Path

import chromadb

from rag.embedding_service import EmbeddingService

from utils import config


class VectorStore:
    """
    Persistent ChromaDB vector storage.

    All vector IDs are derived from SQLite
    document chunk primary keys.
    """

    PROJECT_ROOT = Path(__file__).resolve().parent.parent

    VECTOR_DB_PATH = config.VECTOR_DB_PATH

    COLLECTION_NAME = "patient_document_chunks"
    # Structured records indexed for hybrid search (rag/hybrid.py).
    RECORD_COLLECTION_NAME = "healthcare_records"

    _client = None
    _collection = None

    # =====================================
    # INITIALIZE COLLECTION
    # =====================================

    @classmethod
    def get_collection(cls):
        """
        Initialize ChromaDB once.

        Uses persistent local storage.
        """

        if (cls._collection is not None
                and cls._collection.name == cls.collection_name(cls.COLLECTION_NAME)):
            return cls._collection

        cls.VECTOR_DB_PATH.mkdir(
            parents=True,
            exist_ok=True
        )

        cls._collection = cls.open_collection(cls.COLLECTION_NAME)

        return cls._collection

    @classmethod
    def collection_name(cls, base):
        """Keep vectors from different embedding models apart."""
        if not EmbeddingService.is_semantic():
            return base
        suffix = "".join(
            ch if ch.isalnum() else "_"
            for ch in EmbeddingService.MODEL_NAME
        )
        return f"{base}__{suffix}"

    @classmethod
    def open_collection(cls, base_name):
        """Open (or create) a cosine collection in the persistent store."""
        if cls._client is None:
            cls.VECTOR_DB_PATH.mkdir(parents=True, exist_ok=True)
            cls._client = chromadb.PersistentClient(
                path=str(cls.VECTOR_DB_PATH)
            )

        return cls._client.get_or_create_collection(
            name=cls.collection_name(base_name),
            metadata={"hnsw:space": "cosine"}
        )

    @classmethod
    def every_collection(cls, base_name):
        """
        The collections of every embedding model used so far. Deletions go to
        all of them, so no vectors of removed data stay behind.
        """
        cls.open_collection(base_name)
        return [
            cls._client.get_collection(name)
            for name in (
                getattr(item, "name", item)
                for item in cls._client.list_collections())
            if name == base_name or name.startswith(f"{base_name}__")]

    # =====================================
    # VALIDATE POSITIVE ID
    # =====================================

    @staticmethod
    def validate_id(value, name):
        """
        Validate SQLite identifiers.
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
    # GENERATE VECTOR ID
    # =====================================

    @classmethod
    def get_vector_id(cls, chunk_id):
        """
        Generate stable ChromaDB vector ID.
        """

        cls.validate_id(chunk_id, "Chunk ID")

        return f"chunk_{chunk_id}"

    # =====================================
    # VALIDATE EMBEDDING
    # =====================================

    @staticmethod
    def validate_embedding(embedding):
        """
        Validate vector dimensions and values.
        """

        import math

        if not isinstance(embedding, (list, tuple)):
            raise TypeError(
                "Embedding must be a list or tuple."
            )

        if len(embedding) != EmbeddingService.EMBEDDING_DIMENSION:
            raise ValueError(
                "Embedding dimension mismatch."
            )

        if not all(
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
            for value in embedding
        ):
            raise ValueError(
                "Embedding contains invalid values."
            )

        if not any(value != 0 for value in embedding):
            raise ValueError(
                "Embedding cannot be a zero vector."
            )

        return [float(value) for value in embedding]

    # =====================================
    # UPSERT VECTORS
    # =====================================

    @classmethod
    def upsert_vectors(
        cls,
        embedded_chunks,
        patient_id,
        document_id
    ):
        """
        Insert or update chunk vectors.

        Each embedded chunk must contain:
        - chunk_id
        - knowledge_doc_id
        - chunk_index
        - chunk_text
        - embedding

        Returns:
            Number of vectors upserted.
        """

        cls.validate_id(patient_id, "Patient ID")
        cls.validate_id(document_id, "Document ID")

        if not isinstance(embedded_chunks, list):
            raise TypeError(
                "Embedded chunks must be a list."
            )

        if not embedded_chunks:
            return 0

        ids = []
        embeddings = []
        documents = []
        metadatas = []

        seen_ids = set()

        for chunk in embedded_chunks:

            if not isinstance(chunk, dict):
                raise TypeError(
                    "Each embedded chunk must be a dictionary."
                )

            chunk_id = cls.validate_id(
                chunk.get("chunk_id"),
                "Chunk ID"
            )

            knowledge_doc_id = cls.validate_id(
                chunk.get("knowledge_doc_id"),
                "Knowledge Document ID"
            )

            chunk_index = chunk.get("chunk_index")

            if (
                isinstance(chunk_index, bool)
                or not isinstance(chunk_index, int)
                or chunk_index < 0
            ):
                raise ValueError(
                    "Chunk index must be a nonnegative integer."
                )

            chunk_text = chunk.get("chunk_text")

            if (
                not isinstance(chunk_text, str)
                or not chunk_text.strip()
            ):
                raise ValueError(
                    "Chunk text cannot be empty."
                )

            vector_id = cls.get_vector_id(chunk_id)

            if vector_id in seen_ids:
                raise ValueError(
                    "Duplicate chunk ID in vector batch."
                )

            seen_ids.add(vector_id)

            embedding = cls.validate_embedding(
                chunk.get("embedding")
            )

            model_name = chunk.get(
                "embedding_model",
                EmbeddingService.MODEL_NAME
            )

            if model_name != EmbeddingService.MODEL_NAME:
                raise ValueError(
                    "Embedding model mismatch."
                )

            ids.append(vector_id)
            embeddings.append(embedding)
            documents.append(chunk_text)

            metadatas.append({
                "chunk_id": chunk_id,
                "knowledge_doc_id": knowledge_doc_id,
                "patient_id": patient_id,
                "document_id": document_id,
                "chunk_index": chunk_index,
                "embedding_model": model_name,
                "embedding_dimension": len(embedding)
            })

        collection = cls.get_collection()

        collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas
        )

        return len(ids)

    # =====================================
    # GET VECTOR
    # =====================================

    @classmethod
    def get_vector(cls, chunk_id):
        """
        Retrieve one vector record by chunk ID.
        """

        vector_id = cls.get_vector_id(chunk_id)

        result = cls.get_collection().get(
            ids=[vector_id],
            include=[
                "embeddings",
                "documents",
                "metadatas"
            ]
        )

        if not result["ids"]:
            return None

        return {
            "vector_id": result["ids"][0],
            "chunk_id": chunk_id,
            "document": result["documents"][0],
            "metadata": result["metadatas"][0],
            "embedding": result["embeddings"][0].tolist()
        }

    # =====================================
    # SEARCH VECTORS
    # =====================================

    @classmethod
    def search_vectors(
        cls,
        query_embedding,
        patient_id,
        limit=5
    ):
        """
        Search vectors belonging to one patient.

        Returns nearest vector records.

        IMPORTANT:
        Patient metadata filtering is not
        a substitute for authorization.
        """

        cls.validate_id(patient_id, "Patient ID")

        embedding = cls.validate_embedding(
            query_embedding
        )

        if (
            isinstance(limit, bool)
            or not isinstance(limit, int)
            or limit < 1
            or limit > 100
        ):
            raise ValueError(
                "Limit must be between 1 and 100."
            )

        collection = cls.get_collection()

        if collection.count() == 0:
            return []

        result = collection.query(
            query_embeddings=[embedding],
            n_results=limit,
            where={
                "patient_id": patient_id
            },
            include=[
                "documents",
                "metadatas",
                "distances"
            ]
        )

        matches = []

        for index, vector_id in enumerate(
            result["ids"][0]
        ):

            matches.append({
                "vector_id": vector_id,
                "chunk_text": result["documents"][0][index],
                "metadata": result["metadatas"][0][index],
                "distance": result["distances"][0][index]
            })

        return matches

    # =====================================
    # DELETE INDIVIDUAL CHUNK VECTOR
    # =====================================

    @classmethod
    def delete_chunk(cls, chunk_id):
        """
        Delete one vector by SQLite chunk ID.
        """

        vector_id = cls.get_vector_id(chunk_id)

        for collection in cls.every_collection(cls.COLLECTION_NAME):
            collection.delete(
                ids=[vector_id]
            )

    # =====================================
    # DROP ONE PATIENT'S RECORD VECTORS
    # =====================================

    @classmethod
    def forget_patient_records(cls, patient_id):
        """
        Drop the patient's record vectors so removed data does not linger.
        They are rebuilt from SQLite on the next search.
        """

        cls.validate_id(patient_id, "Patient ID")

        for collection in cls.every_collection(cls.RECORD_COLLECTION_NAME):
            collection.delete(
                where={"scope": f"patient:{patient_id}"}
            )

    # =====================================
    # DELETE DOCUMENT VECTORS
    # =====================================

    @classmethod
    def delete_document_vectors(
        cls,
        document_id,
        patient_id
    ):
        """
        Delete all vectors for an authorized
        document identity.

        Caller must verify ownership first.
        """

        cls.validate_id(document_id, "Document ID")
        cls.validate_id(patient_id, "Patient ID")

        deleted = set()

        for collection in cls.every_collection(cls.COLLECTION_NAME):

            vector_ids = collection.get(
                where={
                    "$and": [
                        {"document_id": document_id},
                        {"patient_id": patient_id}
                    ]
                }
            )["ids"]

            if vector_ids:
                collection.delete(
                    ids=vector_ids
                )
                deleted.update(vector_ids)

        return len(deleted)

    # =====================================
    # COUNT DOCUMENT VECTORS
    # =====================================

    @classmethod
    def count_document_vectors(
        cls,
        document_id,
        patient_id
    ):
        """
        Count vectors belonging to a document.
        """

        cls.validate_id(document_id, "Document ID")
        cls.validate_id(patient_id, "Patient ID")

        result = cls.get_collection().get(
            where={
                "$and": [
                    {"document_id": document_id},
                    {"patient_id": patient_id}
                ]
            }
        )

        return len(result["ids"])

    # =====================================
    # VERIFY DOCUMENT VECTORS
    # =====================================

    @classmethod
    def verify_document_vectors(
        cls,
        document_id,
        patient_id,
        expected_count
    ):
        """
        Verify stored vector count.
        """

        if (
            isinstance(expected_count, bool)
            or not isinstance(expected_count, int)
            or expected_count < 0
        ):
            raise ValueError(
                "Expected count must be nonnegative."
            )

        actual_count = cls.count_document_vectors(
            document_id,
            patient_id
        )

        return {
            "document_id": document_id,
            "patient_id": patient_id,
            "expected_count": expected_count,
            "actual_count": actual_count,
            "synchronized": actual_count == expected_count
        }


# =====================================
# STANDALONE TEST
# =====================================

def main():
    """
    Test ChromaDB using synthetic chunks.

    Uses reserved synthetic identifiers.
    """

    print("\n" + "=" * 70)
    print("CHROMADB VECTOR STORE TEST")
    print("=" * 70)

    patient_id = 999999
    document_id = 999999

    chunks = [
        {
            "chunk_id": 999991,
            "knowledge_doc_id": 999999,
            "chunk_index": 0,
            "chunk_text": "Synthetic patient has hypertension.",
            "validation_status": "VALID"
        },
        {
            "chunk_id": 999992,
            "knowledge_doc_id": 999999,
            "chunk_index": 1,
            "chunk_text": "Synthetic blood pressure is 120/80 mmHg.",
            "validation_status": "VALID"
        }
    ]

    embeddings = EmbeddingService.embed_chunks(
        chunks
    )

    try:
        count = VectorStore.upsert_vectors(
            embedded_chunks=embeddings,
            patient_id=patient_id,
            document_id=document_id
        )

        print("\nVectors Stored:", count)

        query_embedding = (
            EmbeddingService.generate_embedding(
                "blood pressure"
            )
        )

        results = VectorStore.search_vectors(
            query_embedding=query_embedding,
            patient_id=patient_id,
            limit=5
        )

        print("\nSearch Results:")

        for result in results:
            print(
                result["vector_id"],
                result["distance"]
            )

        verification = (
            VectorStore.verify_document_vectors(
                document_id=document_id,
                patient_id=patient_id,
                expected_count=2
            )
        )

        print("\nSynchronization:", verification)

    finally:
        deleted = VectorStore.delete_document_vectors(
            document_id=document_id,
            patient_id=patient_id
        )

        print("\nSynthetic Vectors Deleted:", deleted)


if __name__ == "__main__":
    main()