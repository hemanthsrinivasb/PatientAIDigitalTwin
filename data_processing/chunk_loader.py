"""
Chunk Loader Module.

AI Patient Digital Twin Platform
Sprint 2 - ETL Sanitization

Responsibilities:
- Retrieve previously extracted chunks
- Use existing SQLAlchemy ORM models
- Preserve document and chunk metadata
- Validate knowledge document IDs
- Support loading multiple documents
- Provide read-only database access

Existing ORM Models:
- KnowledgeDocument
- DocumentChunk

Database:
- healthcare.db

No schema changes required.
"""

from sqlalchemy import select, func

from database import get_session

from models.repository_entities import (
    KnowledgeDocument,
    DocumentChunk
)


class ChunkLoader:
    """
    Loads extracted document chunks from
    SQLite using SQLAlchemy ORM.

    This class performs read-only operations.
    """

    # =====================================
    # VALIDATE KNOWLEDGE DOCUMENT ID
    # =====================================

    @staticmethod
    def validate_document_id(knowledge_doc_id):

        if (
            isinstance(knowledge_doc_id, bool)
            or not isinstance(knowledge_doc_id, int)
            or knowledge_doc_id <= 0
        ):
            raise ValueError(
                "Knowledge document ID must be "
                "a positive integer."
            )

        return knowledge_doc_id

    # =====================================
    # GET KNOWLEDGE DOCUMENT
    # =====================================

    @classmethod
    def get_knowledge_document(
        cls,
        knowledge_doc_id
    ):
        """
        Retrieve knowledge document metadata.
        """

        cls.validate_document_id(
            knowledge_doc_id
        )

        with get_session() as session:

            document = session.get(
                KnowledgeDocument,
                knowledge_doc_id
            )

            if document is None:
                return None

            return {
                "knowledge_doc_id": document.knowledge_doc_id,
                "document_name": document.title,
                "document_type": document.source_type,
                "source_reference": document.file_path,
                "uploaded_at": (
                    document.uploaded_at.isoformat()
                    if document.uploaded_at
                    else None
                )
            }

    # =====================================
    # LOAD DOCUMENT CHUNKS
    # =====================================

    @classmethod
    def load_chunks(
        cls,
        knowledge_doc_id
    ):
        """
        Retrieve chunks associated with
        a knowledge document.

        Returns standardized dictionaries.
        """

        cls.validate_document_id(
            knowledge_doc_id
        )

        with get_session() as session:

            document = session.get(
                KnowledgeDocument,
                knowledge_doc_id
            )

            if document is None:
                raise ValueError(
                    "Knowledge document not found."
                )

            statement = (
                select(DocumentChunk)
                .where(
                    DocumentChunk.knowledge_doc_id
                    == knowledge_doc_id
                )
                .order_by(
                    DocumentChunk.chunk_index,
                    DocumentChunk.chunk_id
                )
            )

            rows = session.scalars(
                statement
            ).all()

            chunks = []

            for row in rows:

                chunks.append({
                    "chunk_id": row.chunk_id,
                    "knowledge_doc_id": row.knowledge_doc_id,
                    "document_name": document.title,
                    "document_type": document.source_type,
                    "source_reference": document.file_path,
                    "chunk_index": row.chunk_index,
                    "chunk_text": row.chunk_text or ""
                })

            return {
                "knowledge_doc_id": knowledge_doc_id,
                "document_name": document.title,
                "document_type": document.source_type,
                "source_reference": document.file_path,
                "total_chunks": len(chunks),
                "chunks": chunks
            }

    # =====================================
    # COUNT CHUNKS
    # =====================================

    @classmethod
    def count_chunks(
        cls,
        knowledge_doc_id
    ):
        """
        Count chunks for a knowledge document.
        """

        cls.validate_document_id(
            knowledge_doc_id
        )

        with get_session() as session:

            count = session.scalar(
                select(func.count())
                .select_from(DocumentChunk)
                .where(
                    DocumentChunk.knowledge_doc_id
                    == knowledge_doc_id
                )
            )

            return count or 0

    # =====================================
    # LOAD MULTIPLE DOCUMENTS
    # =====================================

    @classmethod
    def load_multiple_documents(
        cls,
        knowledge_doc_ids
    ):
        """
        Load chunks for multiple documents.
        """

        if not isinstance(
            knowledge_doc_ids,
            (list, tuple)
        ):
            raise TypeError(
                "Document IDs must be a list or tuple."
            )

        results = []

        for knowledge_doc_id in knowledge_doc_ids:

            result = cls.load_chunks(
                knowledge_doc_id
            )

            results.append(result)

        return results

    # =====================================
    # LIST KNOWLEDGE DOCUMENTS
    # =====================================

    @staticmethod
    def list_knowledge_documents(limit=20):
        """
        List knowledge documents for
        internal testing only.

        Do not expose this method directly
        through the patient portal.
        """

        if (
            isinstance(limit, bool)
            or not isinstance(limit, int)
            or limit < 1
            or limit > 100
        ):
            raise ValueError(
                "Limit must be between 1 and 100."
            )

        with get_session() as session:

            documents = session.scalars(
                select(KnowledgeDocument)
                .order_by(
                    KnowledgeDocument.knowledge_doc_id.desc()
                )
                .limit(limit)
            ).all()

            return [
                {
                    "knowledge_doc_id": document.knowledge_doc_id,
                    "document_name": document.title,
                    "document_type": document.source_type,
                    "source_reference": document.file_path
                }
                for document in documents
            ]

    # =====================================
    # DISPLAY CHUNKS
    # =====================================

    @staticmethod
    def display_chunks(
        result,
        preview_length=250
    ):
        """
        Display retrieved chunks.

        Intended for synthetic test data.
        """

        print("\n" + "=" * 70)
        print("SQLALCHEMY CHUNK LOADER")
        print("=" * 70)

        print(
            f"Knowledge Document ID : "
            f"{result['knowledge_doc_id']}"
        )

        print(
            f"Document Name         : "
            f"{result['document_name']}"
        )

        print(
            f"Document Type         : "
            f"{result['document_type']}"
        )

        print(
            f"Total Chunks          : "
            f"{result['total_chunks']}"
        )

        for chunk in result["chunks"]:

            print("\n" + "-" * 70)

            print(
                f"Chunk ID    : {chunk['chunk_id']}"
            )

            print(
                f"Chunk Index : {chunk['chunk_index']}"
            )

            print("\nText Preview:")

            print(
                chunk["chunk_text"][:preview_length]
            )

        print("\n" + "=" * 70)


# =====================================
# STANDALONE TEST
# =====================================

def main():

    print("\n" + "=" * 60)
    print("CHUNK LOADER TEST")
    print("=" * 60)

    try:

        value = input(
            "\nEnter Knowledge Document ID: "
        ).strip()

        if not value.isdigit():
            raise ValueError(
                "Please enter a numeric document ID."
            )

        knowledge_doc_id = int(value)

        result = ChunkLoader.load_chunks(
            knowledge_doc_id
        )

        ChunkLoader.display_chunks(
            result
        )

    except ValueError as error:

        print(
            f"\nValidation Error: {error}"
        )

    except Exception as error:

        print(
            f"\nChunk loading failed: "
            f"{type(error).__name__}: {error}"
        )


if __name__ == "__main__":
    main()