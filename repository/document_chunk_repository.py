"""
Document Chunk Repository.

AI Patient Digital Twin Platform
Day 25 - Automated Ingestion and Vector Integration

Responsibilities:
- Store validated document chunks
- Use SQLAlchemy ORM
- Create or reuse knowledge documents
- Replace chunks transactionally
- Prevent duplicate chunk accumulation
- Retrieve and search stored chunks
- Preserve source-to-database chunk mapping
- Capture obsolete vector references
- Support individual chunk deletion
- Support document-level chunk deletion
- Verify stored chunk counts

Existing ORM Models:
- KnowledgeDocument
- DocumentChunk

Database:
SQLite through SQLAlchemy ORM

No database schema changes required.

IMPORTANT:
This repository manages SQLite records only.

ChromaDB synchronization must be handled
by VectorSyncService.

Patient authorization must be verified
by the calling service.
"""

import logging

from datetime import datetime, timezone

from sqlalchemy import (
    select,
    func,
    delete
)

from database import get_session

from models.repository_entities import (
    KnowledgeDocument,
    DocumentChunk
)


logger = logging.getLogger(__name__)


class DocumentChunkRepository:
    """
    SQLAlchemy repository for knowledge
    documents and validated chunks.
    """

    # =====================================
    # GET CURRENT CHUNKS FOR VECTOR SYNC
    # =====================================

    @staticmethod
    def get_current_chunks_for_sync(knowledge_doc_id):
        """
        Retrieve current SQLite document chunks.

        SQLite is the source of truth.

        Returns a list of dictionaries containing:
        - chunk_id
        - knowledge_doc_id
        - chunk_index
        - chunk_text
        """

        with get_session() as session:

            # =====================================
            # VERIFY KNOWLEDGE DOCUMENT
            # =====================================

            document = session.get(
                KnowledgeDocument,
                knowledge_doc_id
            )

            if document is None:

                raise ValueError(
                    "Knowledge document not found."
                )

            # =====================================
            # RETRIEVE CURRENT CHUNKS
            # =====================================

            stmt = (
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

            rows = session.scalars(stmt).all()

            # =====================================
            # RETURN INDEPENDENT DICTIONARIES
            # =====================================

            return [
                {
                    "chunk_id": row.chunk_id,
                    "knowledge_doc_id": row.knowledge_doc_id,
                    "chunk_index": row.chunk_index,
                    "chunk_text": row.chunk_text,
                    "page_start": row.page_start,
                    "page_end": row.page_end,
                    "section": row.section
                }
                for row in rows
            ]


    # =====================================
    # VALIDATE POSITIVE ID
    # =====================================

    @staticmethod
    def validate_document_id(knowledge_doc_id):

        if (
            isinstance(knowledge_doc_id, bool)
            or not isinstance(knowledge_doc_id, int)
            or knowledge_doc_id <= 0
        ):
            raise ValueError(
                "ID must be a positive integer."
            )

        return knowledge_doc_id

    # =====================================
    # VALIDATE DOCUMENT METADATA
    # =====================================

    @staticmethod
    def validate_document_metadata(
        title,
        source_type,
        file_path
    ):
        """
        Validate knowledge document metadata.
        """

        if (
            not isinstance(title, str)
            or not title.strip()
        ):
            raise ValueError(
                "Document title is required."
            )

        if (
            not isinstance(source_type, str)
            or not source_type.strip()
        ):
            raise ValueError(
                "Document source type is required."
            )

        if (
            not isinstance(file_path, str)
            or not file_path.strip()
        ):
            raise ValueError(
                "Document reference is required."
            )

        return {
            "title": title.strip(),
            "source_type": source_type.strip(),
            "file_path": file_path.strip()
        }
    # =====================================
    # SOURCE LOCATION (FOR CITATIONS)
    # =====================================

    @staticmethod
    def source_location(chunk):
        """Page range and section of a chunk; None where unknown."""
        pages = [
            page for page in (chunk.get("source_pages") or [chunk.get("page")])
            if isinstance(page, int) and page > 0]
        heading = (chunk.get("subsection") or chunk.get("section")
                   or chunk.get("chapter"))
        return {
            "page_start": min(pages) if pages else None,
            "page_end": max(pages) if pages else None,
            "section": str(heading)[:200] if heading else None}


    # =====================================
    # VALIDATE CHUNKS
    # =====================================

    @staticmethod
    def validate_chunks(chunks):
        """
        Validate sanitized chunks before storage.

        Only VALID chunks are accepted.

        Preserves:
        - Source chunk ID
        - Source chunk index
        - Sanitized chunk text

        Does not modify input dictionaries.
        """

        if not isinstance(chunks, list):
            raise TypeError(
                "Chunks must be a list."
            )

        if not chunks:
            raise ValueError(
                "No validated chunks available."
            )

        validated = []

        for position, chunk in enumerate(chunks):

            if not isinstance(chunk, dict):
                raise TypeError(
                    f"Chunk {position} must be a dictionary."
                )

            if chunk.get("validation_status") != "VALID":
                raise ValueError(
                    f"Chunk {position} is not VALID."
                )

            text = chunk.get("chunk_text")

            if (
                not isinstance(text, str)
                or not text.strip()
            ):
                raise ValueError(
                    f"Chunk {position} contains empty text."
                )

            source_index = chunk.get(
                "chunk_index",
                position
            )

            if (
                isinstance(source_index, bool)
                or not isinstance(source_index, int)
                or source_index < 0
            ):
                raise ValueError(
                    f"Chunk {position} has an invalid index."
                )

            source_chunk_id = chunk.get("chunk_id")

            if source_chunk_id is not None:

                if (
                    isinstance(source_chunk_id, bool)
                    or not isinstance(source_chunk_id, int)
                    or source_chunk_id <= 0
                ):
                    raise ValueError(
                        f"Chunk {position} has an invalid "
                        "source chunk ID."
                    )

            validated.append({
                "source_chunk_id": source_chunk_id,
                "source_chunk_index": source_index,
                "chunk_text": text.strip(),
                **DocumentChunkRepository.source_location(chunk)
            })

        return validated

    # =====================================
    # GET DOCUMENT BY PATH
    # =====================================

    @staticmethod
    def get_document_by_path(file_path):
        """
        Find an existing knowledge document
        using its stable source reference.

        Returns:
            Dictionary or None.
        """

        if (
            not isinstance(file_path, str)
            or not file_path.strip()
        ):
            raise ValueError(
                "Document reference is required."
            )

        with get_session() as session:

            document = session.scalar(
                select(KnowledgeDocument)
                .where(
                    KnowledgeDocument.file_path
                    == file_path.strip()
                )
                .order_by(
                    KnowledgeDocument.knowledge_doc_id
                )
            )

            if document is None:
                return None

            return {
                "knowledge_doc_id": document.knowledge_doc_id,
                "title": document.title,
                "source_type": document.source_type,
                "file_path": document.file_path
            }

    # =====================================
    # CREATE KNOWLEDGE DOCUMENT
    # =====================================

    @classmethod
    def create_knowledge_document(
        cls,
        title,
        source_type,
        file_path
    ):
        """
        Create or reuse a knowledge document.

        Returns:
            knowledge_doc_id
        """

        metadata = cls.validate_document_metadata(
            title,
            source_type,
            file_path
        )

        with get_session() as session:

            with session.begin():

                existing = session.scalar(
                    select(KnowledgeDocument)
                    .where(
                        KnowledgeDocument.file_path
                        == metadata["file_path"]
                    )
                    .order_by(
                        KnowledgeDocument.knowledge_doc_id
                    )
                )

                if existing is not None:
                    knowledge_doc_id = (
                        existing.knowledge_doc_id
                    )

                else:

                    document = KnowledgeDocument(
                        title=metadata["title"],
                        source_type=metadata["source_type"],
                        file_path=metadata["file_path"],
                        uploaded_at=datetime.now(
                            timezone.utc
                        ).replace(tzinfo=None)
                    )

                    session.add(document)
                    session.flush()

                    knowledge_doc_id = (
                        document.knowledge_doc_id
                    )

        return knowledge_doc_id

    # =====================================
    # GET CHUNKS BY DOCUMENT
    # =====================================

    @classmethod
    def get_chunks_by_document(
        cls,
        knowledge_doc_id
    ):
        """
        Retrieve chunks ordered by index.

        Caller must verify patient authorization.
        """

        cls.validate_document_id(
            knowledge_doc_id
        )

        with get_session() as session:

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

            return [
                {
                    "chunk_id": row.chunk_id,
                    "knowledge_doc_id": row.knowledge_doc_id,
                    "chunk_index": row.chunk_index,
                    "chunk_text": row.chunk_text,
                    "page_start": row.page_start,
                    "page_end": row.page_end,
                    "section": row.section
                }
                for row in rows
            ]

    # =====================================
    # COUNT CHUNKS
    # =====================================

    @classmethod
    def count_chunks(
        cls,
        knowledge_doc_id
    ):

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
    # GET CHUNK/VECTOR REFERENCES
    # =====================================

    @classmethod
    def get_document_vector_references(
        cls,
        knowledge_doc_id
    ):
        """
        Retrieve current chunk IDs and
        associated vector references.

        Useful before:
        - Reprocessing
        - Chunk replacement
        - Chunk deletion
        - Document deletion

        Read-only operation.
        """

        cls.validate_document_id(
            knowledge_doc_id
        )

        with get_session() as session:

            statement = (
                select(
                    DocumentChunk.chunk_id,
                    DocumentChunk.chunk_index,
                    DocumentChunk.vector_store_reference
                )
                .where(
                    DocumentChunk.knowledge_doc_id
                    == knowledge_doc_id
                )
                .order_by(
                    DocumentChunk.chunk_index,
                    DocumentChunk.chunk_id
                )
            )

            rows = session.execute(
                statement
            ).all()

            return [
                {
                    "chunk_id": row.chunk_id,
                    "chunk_index": row.chunk_index,
                    "vector_store_reference": (
                        row.vector_store_reference
                    )
                }
                for row in rows
            ]

    # =====================================
    # INSERT VALIDATED CHUNKS
    # =====================================

    @classmethod
    def insert_chunks(
        cls,
        knowledge_doc_id,
        chunks
    ):
        """
        Insert validated chunks into an
        existing knowledge document.

        Reject insertion if chunks already exist.

        Returns:
            Number of inserted chunks.
        """

        cls.validate_document_id(
            knowledge_doc_id
        )

        validated = cls.validate_chunks(
            chunks
        )

        with get_session() as session:

            with session.begin():

                document = session.get(
                    KnowledgeDocument,
                    knowledge_doc_id
                )

                if document is None:
                    raise ValueError(
                        "Knowledge document not found."
                    )

                existing_count = session.scalar(
                    select(func.count())
                    .select_from(DocumentChunk)
                    .where(
                        DocumentChunk.knowledge_doc_id
                        == knowledge_doc_id
                    )
                )

                if existing_count:
                    raise ValueError(
                        "Document already contains chunks. "
                        "Use replacement instead."
                    )

                for position, chunk in enumerate(validated):

                    new_chunk = DocumentChunk(
                        knowledge_doc_id=knowledge_doc_id,
                        chunk_index=position,
                        chunk_text=chunk["chunk_text"],
                        page_start=chunk["page_start"],
                        page_end=chunk["page_end"],
                        section=chunk["section"]
                    )

                    session.add(new_chunk)

                session.flush()

        return len(validated)

    # =====================================
    # REPLACE DOCUMENT CHUNKS
    # =====================================

    @classmethod
    def replace_document_chunks(
        cls,
        knowledge_doc_id,
        chunks
    ):
        """
        Replace validated chunks transactionally.

        SQLite vector metadata is removed
        before old chunks are deleted.

        IMPORTANT:
        This compatibility method returns
        only the stored chunk count.

        Prefer save_validated_document()
        for vector-aware synchronization.
        """

        cls.validate_document_id(
            knowledge_doc_id
        )

        validated = cls.validate_chunks(
            chunks
        )

        with get_session() as session:

            with session.begin():

                document = session.get(
                    KnowledgeDocument,
                    knowledge_doc_id
                )

                if document is None:
                    raise ValueError(
                        "Knowledge document not found."
                    )

                old_chunk_ids = session.scalars(
                    select(DocumentChunk.chunk_id)
                    .where(
                        DocumentChunk.knowledge_doc_id
                        == knowledge_doc_id
                    )
                ).all()

                if old_chunk_ids:

                    session.execute(
                        delete(DocumentChunk)
                        .where(
                            DocumentChunk.knowledge_doc_id
                            == knowledge_doc_id
                        )
                    )

                for position, chunk in enumerate(validated):

                    session.add(
                        DocumentChunk(
                            knowledge_doc_id=knowledge_doc_id,
                            chunk_index=position,
                            chunk_text=chunk["chunk_text"],
                            page_start=chunk["page_start"],
                            page_end=chunk["page_end"],
                            section=chunk["section"]
                        )
                    )

                session.flush()

        return len(validated)

    # =====================================
    # SAVE VALIDATED DOCUMENT
    # =====================================

    @classmethod
    def save_validated_document(
        cls,
        title,
        source_type,
        file_path,
        chunks
    ):
        """
        Main Day 25 persistence method.

        Transaction:
        1. Find or create knowledge document.
        2. Capture old chunk/vector references.
        3. Delete old SQLite vector metadata.
        4. Delete old chunks.
        5. Insert validated chunks.
        6. Generate source-to-stored mapping.
        7. Commit transaction.

        Returns:
            - Knowledge document ID
            - Stored chunk count
            - Old vector references
            - New chunk ID mapping
            - Vector synchronization status

        ChromaDB synchronization must occur
        after this transaction commits.
        """

        metadata = cls.validate_document_metadata(
            title,
            source_type,
            file_path
        )

        validated = cls.validate_chunks(
            chunks
        )

        old_references = []
        mapping = []

        with get_session() as session:

            with session.begin():

                # ---------------------------------
                # FIND OR CREATE DOCUMENT
                # ---------------------------------

                document = session.scalar(
                    select(KnowledgeDocument)
                    .where(
                        KnowledgeDocument.file_path
                        == metadata["file_path"]
                    )
                    .order_by(
                        KnowledgeDocument.knowledge_doc_id
                    )
                )

                if document is None:

                    document = KnowledgeDocument(
                        title=metadata["title"],
                        source_type=metadata["source_type"],
                        file_path=metadata["file_path"],
                        uploaded_at=datetime.now(
                            timezone.utc
                        ).replace(tzinfo=None)
                    )

                    session.add(document)
                    session.flush()

                    operation = "CREATED"

                else:

                    operation = "UPDATED"

                    document.title = metadata["title"]
                    document.source_type = metadata["source_type"]

                knowledge_doc_id = (
                    document.knowledge_doc_id
                )

                # ---------------------------------
                # CAPTURE OLD REFERENCES
                # ---------------------------------

                rows = session.execute(
                    select(
                        DocumentChunk.chunk_id,
                        DocumentChunk.chunk_index,
                        DocumentChunk.vector_store_reference
                    )
                    .where(
                        DocumentChunk.knowledge_doc_id
                        == knowledge_doc_id
                    )
                    .order_by(
                        DocumentChunk.chunk_index,
                        DocumentChunk.chunk_id
                    )
                ).all()

                old_references = [
                    {
                        "chunk_id": row.chunk_id,
                        "chunk_index": row.chunk_index,
                        "vector_store_reference": (
                            row.vector_store_reference
                        )
                    }
                    for row in rows
                ]

                old_chunk_ids = sorted({
                    item["chunk_id"]
                    for item in old_references
                })

                # ---------------------------------
                # DELETE OLD CHUNKS
                # ---------------------------------

                session.execute(
                    delete(DocumentChunk)
                    .where(
                        DocumentChunk.knowledge_doc_id
                        == knowledge_doc_id
                    )
                )

                # ---------------------------------
                # INSERT VALIDATED CHUNKS
                # ---------------------------------

                for position, chunk in enumerate(validated):

                    new_chunk = DocumentChunk(
                        knowledge_doc_id=knowledge_doc_id,
                        chunk_index=position,
                        chunk_text=chunk["chunk_text"],
                        page_start=chunk["page_start"],
                        page_end=chunk["page_end"],
                        section=chunk["section"]
                    )

                    session.add(new_chunk)
                    session.flush()

                    mapping.append({
                        "source_chunk_id": chunk[
                            "source_chunk_id"
                        ],
                        "source_chunk_index": chunk[
                            "source_chunk_index"
                        ],
                        "stored_chunk_id": new_chunk.chunk_id,
                        "stored_chunk_index": position
                    })

                # Transaction commits after
                # exiting session.begin().

        logger.info(
            "Stored %s validated chunks for knowledge document %s",
            len(validated),
            knowledge_doc_id
        )

        return {
            "knowledge_doc_id": knowledge_doc_id,
            "chunks_saved": len(validated),
            "operation": operation,
            "old_vector_references": old_references,
            "chunk_mapping": mapping,
            "vector_sync_status": "PENDING"
        }

    # =====================================
    # SEARCH DOCUMENT CHUNKS
    # =====================================

    @classmethod
    def search_chunks(
        cls,
        keyword,
        knowledge_doc_id,
        limit=20
    ):
        """
        Search chunks within one
        knowledge document.

        Caller must verify patient ownership.
        """

        cls.validate_document_id(
            knowledge_doc_id
        )

        if (
            not isinstance(keyword, str)
            or not keyword.strip()
        ):
            return []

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

            statement = (
                select(DocumentChunk)
                .where(
                    DocumentChunk.knowledge_doc_id
                    == knowledge_doc_id,
                    DocumentChunk.chunk_text.contains(
                        keyword.strip()
                    )
                )
                .order_by(
                    DocumentChunk.chunk_index,
                    DocumentChunk.chunk_id
                )
                .limit(limit)
            )

            rows = session.scalars(
                statement
            ).all()

            return [
                {
                    "chunk_id": row.chunk_id,
                    "chunk_index": row.chunk_index,
                    "chunk_text": row.chunk_text,
                    "page_start": row.page_start,
                    "page_end": row.page_end,
                    "section": row.section
                }
                for row in rows
            ]

    # =====================================
    # RESOLVE KNOWLEDGE DOCUMENT ID
    # =====================================

    @classmethod
    def get_knowledge_id_by_document_id(
        cls,
        document_id
    ):
        """
        Resolve healthcare document ID to
        knowledge document ID.

        Internal method.

        Does not perform patient authorization.
        """

        cls.validate_document_id(
            document_id
        )

        reference = (
            f"healthcare-document://{document_id}"
        )

        document = cls.get_document_by_path(
            reference
        )

        if document is None:
            return None

        return document["knowledge_doc_id"]

    # =====================================
    # DELETE INDIVIDUAL CHUNK
    # =====================================

    @classmethod
    def delete_chunk(
        cls,
        chunk_id,
        knowledge_doc_id
    ):
        """
        Delete one chunk transactionally.

        Returns obsolete vector references.

        Caller must verify patient ownership.

        ChromaDB cleanup must be coordinated
        by VectorSyncService.
        """

        cls.validate_document_id(
            chunk_id
        )

        cls.validate_document_id(
            knowledge_doc_id
        )

        vector_references = []

        with get_session() as session:

            with session.begin():

                chunk = session.scalar(
                    select(DocumentChunk)
                    .where(
                        DocumentChunk.chunk_id
                        == chunk_id,
                        DocumentChunk.knowledge_doc_id
                        == knowledge_doc_id
                    )
                )

                if chunk is None:
                    raise ValueError(
                        "Chunk not found in selected document."
                    )

                vector_references = [chunk.vector_store_reference]

                session.delete(chunk)

                session.flush()

        return {
            "chunk_id": chunk_id,
            "knowledge_doc_id": knowledge_doc_id,
            "vector_references": [
                reference
                for reference in vector_references
                if reference
            ],
            "vector_sync_status": "PENDING"
        }

    # =====================================
    # DELETE DOCUMENT CHUNKS
    # =====================================

    @classmethod
    def delete_document_chunks(
        cls,
        knowledge_doc_id
    ):
        """
        Delete all chunks associated with
        a knowledge document.

        Intended for authorized permanent
        cleanup, not routine soft deletion.

        Returns obsolete vector references.
        """

        cls.validate_document_id(
            knowledge_doc_id
        )

        references = []
        deleted_count = 0

        with get_session() as session:

            with session.begin():

                rows = session.execute(
                    select(
                        DocumentChunk.chunk_id,
                        DocumentChunk.vector_store_reference
                    )
                    .where(
                        DocumentChunk.knowledge_doc_id
                        == knowledge_doc_id
                    )
                ).all()

                references = [
                    {
                        "chunk_id": row.chunk_id,
                        "vector_store_reference": (
                            row.vector_store_reference
                        )
                    }
                    for row in rows
                ]

                chunk_ids = sorted({
                    item["chunk_id"]
                    for item in references
                })

                deleted_count = len(chunk_ids)

                if chunk_ids:

                    session.execute(
                        delete(DocumentChunk)
                        .where(
                            DocumentChunk.knowledge_doc_id
                            == knowledge_doc_id
                        )
                    )

        return {
            "knowledge_doc_id": knowledge_doc_id,
            "deleted_chunks": deleted_count,
            "old_vector_references": references,
            "vector_sync_status": "PENDING"
        }

    # =====================================
    # DELETE KNOWLEDGE DOCUMENT
    # =====================================

    @classmethod
    def delete_knowledge_document(
        cls,
        knowledge_doc_id
    ):
        """
        Permanently delete a knowledge
        document and dependent SQLite records.

        Internal cleanup operation only.

        Does not delete ChromaDB vectors.

        Returns obsolete vector references.
        """

        cls.validate_document_id(
            knowledge_doc_id
        )

        references = []

        with get_session() as session:

            with session.begin():

                document = session.get(
                    KnowledgeDocument,
                    knowledge_doc_id
                )

                if document is None:
                    return {
                        "knowledge_doc_id": knowledge_doc_id,
                        "deleted": False,
                        "old_vector_references": [],
                        "vector_sync_status": "NOT_REQUIRED"
                    }

                rows = session.execute(
                    select(
                        DocumentChunk.chunk_id,
                        DocumentChunk.vector_store_reference
                    )
                    .where(
                        DocumentChunk.knowledge_doc_id
                        == knowledge_doc_id
                    )
                ).all()

                references = [
                    {
                        "chunk_id": row.chunk_id,
                        "vector_store_reference": (
                            row.vector_store_reference
                        )
                    }
                    for row in rows
                ]

                chunk_ids = sorted({
                    item["chunk_id"]
                    for item in references
                })

                if chunk_ids:

                    session.execute(
                        delete(DocumentChunk)
                        .where(
                            DocumentChunk.knowledge_doc_id
                            == knowledge_doc_id
                        )
                    )

                session.delete(document)

                session.flush()

        return {
            "knowledge_doc_id": knowledge_doc_id,
            "deleted": True,
            "old_vector_references": references,
            "vector_sync_status": "PENDING"
        }

    # =====================================
    # VERIFY STORED CHUNKS
    # =====================================

    @classmethod
    def verify_stored_chunks(
        cls,
        knowledge_doc_id,
        expected_count
    ):
        """
        Verify stored SQLite chunk count.
        """

        cls.validate_document_id(
            knowledge_doc_id
        )

        if (
            isinstance(expected_count, bool)
            or not isinstance(expected_count, int)
            or expected_count < 0
        ):
            raise ValueError(
                "Expected count must be "
                "a nonnegative integer."
            )

        stored_count = cls.count_chunks(
            knowledge_doc_id
        )

        return {
            "knowledge_doc_id": knowledge_doc_id,
            "expected_chunks": expected_count,
            "stored_chunks": stored_count,
            "validation_passed": (
                expected_count == stored_count
            )
        }