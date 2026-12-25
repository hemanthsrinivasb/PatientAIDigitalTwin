"""
Automated Document Ingestion Service.

AI Patient Digital Twin Platform
Day 25 - Automated Ingestion Pipeline

Responsibilities:
- Validate patient sessions
- Verify patient document ownership
- Validate stored document paths
- Extract and chunk documents
- Run ETL before database persistence
- Store only validated chunks using SQLAlchemy
- Generate sanitized JSON and validation reports
- Support reprocessing
- Retrieve ingestion status and chunks

Pipeline:
Document
    -> Extraction
    -> Chunking
    -> ETL Sanitization
    -> Validation
    -> SQLAlchemy Persistence
    -> Sanitized JSON + Validation Report
"""

import logging

from pathlib import Path

from utils import config, file_crypto

from services.vector_sync_service import VectorSyncService

from data_processing.processor import DocumentProcessor

from data_processing.etl_pipeline import ETLPipeline

from data_processing.clinical_extractor import ClinicalExtractor

from repository.extraction_repository import ExtractionRepository

from rag.vector_store import VectorStore

from repository.document_chunk_repository import (
    DocumentChunkRepository
)

from repository.document_ingestion_repository import (
    DocumentIngestionRepository
)


logger = logging.getLogger(__name__)


class DocumentIngestionService:
    """
    Coordinates patient-authorized
    automated document ingestion.
    """

    PROJECT_ROOT = Path(__file__).resolve().parent.parent

    DOCUMENT_ROOT = (
        config.DATA_ROOT / "input"
    ).resolve()

    PROCESSED_ROOT = (
        config.DATA_ROOT / "processed"
    ).resolve()

    DEFAULT_CHUNK_SIZE = 1000
    DEFAULT_OVERLAP = 200

    # =====================================
    # VALIDATE PATIENT SESSION
    # =====================================

    @staticmethod
    def validate_patient_session(user_data):
        """
        Validate authenticated patient session.
        """

        if not isinstance(user_data, dict):
            raise PermissionError(
                "Invalid session."
            )

        if user_data.get("role") != "PATIENT":
            raise PermissionError(
                "Patient authorization required."
            )

        user_id = user_data.get("user_id")

        if (
            isinstance(user_id, bool)
            or not isinstance(user_id, int)
            or user_id <= 0
        ):
            raise PermissionError(
                "Invalid patient session."
            )

        return user_id

    # =====================================
    # GET PATIENT ID
    # =====================================

    @classmethod
    def get_patient_id(cls, user_data):
        """
        Resolve an authorized patient ID.

        Validation:
        - Valid patient session
        - Active user account
        - Assigned PATIENT role
        - Existing patient profile
        """

        # =====================================
        # VALIDATE PATIENT SESSION
        # =====================================

        user_id = cls.validate_patient_session(
            user_data
        )

        # =====================================
        # RETRIEVE AUTHORIZED PATIENT
        # =====================================

        patient_id = (
            DocumentIngestionRepository
            .get_authorized_patient_id(
                user_id
            )
        )

        # =====================================
        # VERIFY PATIENT EXISTS
        # =====================================

        if patient_id is None:

            raise PermissionError(
                "Active patient account not found."
            )

        return patient_id

    
    # =====================================
    # GET AUTHORIZED DOCUMENT
    # =====================================

    @classmethod
    def get_authorized_document(
        cls,
        user_data,
        document_id
    ):
        """
        Retrieve healthcare document metadata
        only when the authenticated patient
        owns the requested document.
        """

        # =====================================
        # VALIDATE PATIENT
        # =====================================

        patient_id = cls.get_patient_id(
            user_data
        )

        # =====================================
        # VALIDATE DOCUMENT ID
        # =====================================

        if (
            isinstance(document_id, bool)
            or not isinstance(document_id, int)
            or document_id <= 0
        ):

            raise ValueError(
                "Invalid document ID."
            )

        # =====================================
        # RETRIEVE AUTHORIZED DOCUMENT
        # =====================================

        document = (
            DocumentIngestionRepository
            .get_authorized_document(
                document_id=document_id,
                patient_id=patient_id
            )
        )

        # =====================================
        # VERIFY DOCUMENT OWNERSHIP
        # =====================================

        if document is None:

            raise PermissionError(
                "Document not found or access denied."
            )

        return document
    
    # =====================================
    # VALIDATE DOCUMENT PATH
    # =====================================

    @classmethod
    def validate_document_path(
        cls,
        file_path
    ):
        """
        Ensure the file belongs to the
        application's managed storage.
        """

        if not file_path:
            raise ValueError(
                "Document path is missing."
            )

        path = Path(file_path)

        if not path.is_absolute():
            path = cls.PROJECT_ROOT / path

        path = path.resolve()

        try:
            path.relative_to(cls.DOCUMENT_ROOT)

        except ValueError:
            raise PermissionError(
                "Document path is outside "
                "approved storage."
            )

        if not path.is_file():
            raise FileNotFoundError(
                "Stored document does not exist."
            )

        if path.suffix.lower() not in (
            DocumentProcessor.SUPPORTED_FORMATS
        ):
            raise ValueError(
                "Unsupported document format."
            )

        return path

    # =====================================
    # KNOWLEDGE DOCUMENT REFERENCE
    # =====================================

    @staticmethod
    def get_knowledge_reference(document_id):
        """
        Stable reference linking a healthcare
        document to its knowledge record.
        """

        return (
            f"healthcare-document://{document_id}"
        )

    # =====================================
    # FIND KNOWLEDGE DOCUMENT
    # =====================================

    @classmethod
    def find_existing_knowledge_document(
        cls,
        document_id
    ):
        """
        Retrieve existing knowledge document.
        """

        reference = cls.get_knowledge_reference(
            document_id
        )

        return (
            DocumentChunkRepository
            .get_document_by_path(reference)
        )

    # =====================================
    # PROCESS DOCUMENT
    # =====================================

    @classmethod
    def process_document(
        cls,
        user_data,
        document_id,
        chunk_size=1000,
        overlap=200
    ):
        """
        Execute complete automated ingestion.

        Steps:
        1. Verify authorization
        2. Extract and chunk
        3. Run ETL sanitization
        4. Validate clean chunks
        5. Persist using SQLAlchemy
        6. Finalize JSON outputs
        """

        # ---------------------------------
        # STEP 1: AUTHORIZE DOCUMENT
        # ---------------------------------

        document = cls.get_authorized_document(
            user_data,
            document_id
        )

        if document["status"] != "ACTIVE":
            raise PermissionError(
                "Document is not active."
            )

        # ---------------------------------
        # STEP 2: VALIDATE STORED FILE
        # ---------------------------------

        file_path = cls.validate_document_path(
            document["file_path"]
        )

        output_directory = (
            cls.PROCESSED_ROOT
            / f"patient_{document['patient_id']}"
            / f"document_{document_id}"
        )

        # ---------------------------------
        # STEP 3: DOCUMENT EXTRACTION
        # ---------------------------------

        logger.info(
            "Starting extraction for document %s",
            document_id
        )

        # Uploads may be encrypted on disk; processing needs plain content.
        with file_crypto.readable(file_path) as plain_path:
            DocumentProcessor.validate_document(plain_path)
            processing_result = DocumentProcessor.process(
                file_path=plain_path,
                chunk_size=chunk_size,
                overlap=overlap,
                output_dir=output_directory,
                save_json=True
            )

        raw_chunks = processing_result.get(
            "chunks",
            []
        )

        if not raw_chunks:
            raise ValueError(
                "Document extraction produced no chunks."
            )

        # ---------------------------------
        # STEP 4: PREPARE ETL INPUT
        # ---------------------------------

        reference = cls.get_knowledge_reference(
            document_id
        )

        document_info = {
            "document_id": document_id,
            "document_name": document["file_name"],
            "document_type": processing_result[
                "document_type"
            ],
            "source_reference": reference
        }

        # ---------------------------------
        # STEP 5: RUN ETL IN MEMORY
        # ---------------------------------

        logger.info(
            "Starting ETL for document %s",
            document_id
        )

        etl_result = ETLPipeline.process_chunks(
            document_info=document_info,
            chunks=raw_chunks,
            save_output=False
        )

        validated_chunks = etl_result[
            "validated_chunks"
        ]

        if not validated_chunks:
            raise ValueError(
                "ETL produced no valid chunks. "
                "Existing stored chunks were preserved."
            )

        # ---------------------------------
        # STEP 6: SQLALCHEMY PERSISTENCE
        # ---------------------------------

        saved = (
            DocumentChunkRepository
            .save_validated_document(
                title=document["file_name"],
                source_type=processing_result[
                    "document_type"
                ],
                file_path=reference,
                chunks=validated_chunks
            )
        )

        # =====================================
        # VERIFY DATABASE PERSISTENCE
        # =====================================

        verification = (
            DocumentChunkRepository.verify_stored_chunks(
                knowledge_doc_id=saved["knowledge_doc_id"],
                expected_count=len(validated_chunks)
            )
        )

        if not verification["validation_passed"]:
            raise RuntimeError(
                "Pipeline validation failed. "
                "Stored chunk count does not match "
                "the number of validated chunks."
            )

        logger.info(
            "Database verification successful. "
            "Expected: %s, Stored: %s",
            verification["expected_chunks"],
            verification["stored_chunks"]
        )

        knowledge_doc_id = saved[
            "knowledge_doc_id"
        ]

        # ---------------------------------
        # STEP 7: FINALIZE ETL OUTPUT
        # ---------------------------------

        try:

            finalized = ETLPipeline.finalize_output(
                etl_result=etl_result,
                knowledge_doc_id=knowledge_doc_id
            )

            output_status = "SAVED"

        except Exception:

            logger.exception(
                "ETL output finalization failed."
            )

            finalized = {
                "sanitized_output_path": None,
                "validation_report_path": None
            }

            output_status = "FAILED"

        # =====================================
        # STRUCTURED FIELD EXTRACTION
        # =====================================

        try:
            extraction = cls.extract_fields(
                patient_id=document["patient_id"],
                document_id=document_id,
                knowledge_doc_id=knowledge_doc_id
            )
            extraction_status = "SAVED"
            extraction_method = extraction["method"]

        except Exception:
            logger.exception(
                "Field extraction failed for document %s",
                document_id
            )
            # Never keep fields from an earlier version of the file.
            ExtractionRepository.delete(document_id)
            extraction_status = "FAILED"
            extraction_method = None

        # =====================================
        # STEP 8: VECTOR SYNCHRONIZATION
        # =====================================

        logger.info(
            "Starting vector synchronization "
            "for document %s",
            document_id
        )

        vector_result = None
        vector_status = "PENDING"

        try:
            vector_result = VectorSyncService.sync_document(
                patient_id=document["patient_id"],
                document_id=document_id,
                knowledge_doc_id=knowledge_doc_id
            )

            vector_status = (
                "SYNCHRONIZED"
                if vector_result["synchronized"]
                else "FAILED"
            )

            logger.info(
                "Vector synchronization completed "
                "for document %s",
                document_id
            )

        except Exception:
            logger.exception(
                "Vector synchronization failed "
                "for document %s",
                document_id
            )

            vector_status = "FAILED"

            print(
                "\nDocument ingestion and ETL completed, "
                "but vector synchronization failed."
            )

            print(
                "Validated SQLite chunks are preserved. "
                "Vector synchronization can be retried."
            )

        # ---------------------------------
        # STEP 8: RETURN RESULT
        # ---------------------------------

        return {
            "success": True,
            "document_id": document_id,
            "patient_id": document["patient_id"],
            "document_name": document["file_name"],
            "document_type": processing_result[
                "document_type"
            ],
            "knowledge_doc_id": knowledge_doc_id,
            "chunks_generated": len(raw_chunks),
            "chunks_saved": saved["chunks_saved"],
            "operation": saved["operation"],
            "chunk_mapping": saved["chunk_mapping"],
            "etl_status": etl_result[
                "processing_status"
            ],
            "valid_chunks": etl_result[
                "valid_chunks"
            ],
            "review_required_chunks": etl_result[
                "review_required_chunks"
            ],
            "rejected_chunks": etl_result[
                "rejected_chunks"
            ],
            "duplicate_chunks": etl_result[
                "duplicate_chunks"
            ],
            "output_status": output_status,
            "output_path": processing_result.get(
                "output_path"
            ),
            "sanitized_output_path": finalized[
                "sanitized_output_path"
            ],
            "validation_report_path": finalized[
                "validation_report_path"
            ],
            "vector_status": vector_status,
            "vector_result": vector_result,
            "extraction_status": extraction_status,
            "extraction_method": extraction_method,
            "summary": processing_result.get(
                "summary", {}
            ),
        }

    # =====================================
    # STRUCTURED FIELD EXTRACTION
    # =====================================

    @classmethod
    def extract_fields(
        cls,
        patient_id,
        document_id,
        knowledge_doc_id
    ):
        """
        Extract clinical fields from the stored chunks, save them to
        clinical_extractions and write ehr_extraction.json.

        Caller must verify authorization.
        """

        chunks = (
            DocumentChunkRepository
            .get_current_chunks_for_sync(knowledge_doc_id)
        )

        extraction = ClinicalExtractor.extract(chunks)

        ExtractionRepository.save(
            document_id, patient_id, extraction
        )

        ETLPipeline.save_json(
            {
                "document_id": document_id,
                "knowledge_doc_id": knowledge_doc_id,
                "verification_status": "UNVERIFIED",
                **extraction
            },
            ETLPipeline.SANITIZED_ROOT
            / f"knowledge_document_{knowledge_doc_id}"
            / "ehr_extraction.json"
        )

        return extraction

    # =====================================
    # PURGE DERIVED DATA
    # =====================================

    @classmethod
    def purge_derived_data(cls, patient_id, document_id):
        """
        Remove chunks, vectors and extracted fields of a document
        whose source file was replaced.

        Caller must verify authorization.
        """

        ExtractionRepository.delete(document_id)

        VectorStore.forget_patient_records(patient_id)

        existing = cls.find_existing_knowledge_document(document_id)

        VectorStore.delete_document_vectors(
            document_id=document_id,
            patient_id=patient_id
        )

        if existing is not None:
            DocumentChunkRepository.delete_document_chunks(
                existing["knowledge_doc_id"]
            )

    # =====================================
    # REPROCESS DOCUMENT
    # =====================================

    @classmethod
    def reprocess_document(
        cls,
        user_data,
        document_id,
        chunk_size=1000,
        overlap=200
    ):
        """
        Re-run the complete automated pipeline.
        """

        return cls.process_document(
            user_data=user_data,
            document_id=document_id,
            chunk_size=chunk_size,
            overlap=overlap
        )

    # =====================================
    # GET INGESTION STATUS
    # =====================================

    @classmethod
    def get_ingestion_status(
        cls,
        user_data,
        document_id
    ):
        """
        Retrieve stored chunk status.
        """

        document = cls.get_authorized_document(
            user_data,
            document_id
        )

        if document["status"] != "ACTIVE":
            raise PermissionError(
                "Document is not active."
            )

        existing = (
            cls.find_existing_knowledge_document(
                document_id
            )
        )

        if existing is None:
            return {
                "document_id": document_id,
                "document_name": document["file_name"],
                "status": "NOT_PROCESSED",
                "knowledge_doc_id": None,
                "chunk_count": 0
            }

        knowledge_doc_id = existing[
            "knowledge_doc_id"
        ]

        chunk_count = (
            DocumentChunkRepository.count_chunks(
                knowledge_doc_id
            )
        )

        return {
            "document_id": document_id,
            "document_name": document["file_name"],
            "status": (
                "PROCESSED"
                if chunk_count > 0
                else "NO_CHUNKS"
            ),
            "knowledge_doc_id": knowledge_doc_id,
            "chunk_count": chunk_count
        }

    # =====================================
    # GET DOCUMENT CHUNKS
    # =====================================

    @classmethod
    def get_document_chunks(
        cls,
        user_data,
        document_id
    ):
        """
        Retrieve chunks after ownership check.
        """

        document = cls.get_authorized_document(
            user_data,
            document_id
        )

        if document["status"] != "ACTIVE":
            raise PermissionError(
                "Document is not active."
            )

        existing = (
            cls.find_existing_knowledge_document(
                document_id
            )
        )

        if existing is None:
            return []

        return (
            DocumentChunkRepository
            .get_chunks_by_document(
                existing["knowledge_doc_id"]
            )
        )

    # =====================================
    # SEARCH DOCUMENT CHUNKS
    # =====================================

    @classmethod
    def search_document(
        cls,
        user_data,
        document_id,
        keyword,
        limit=20
    ):
        """
        Search only within an authorized
        patient's document.
        """

        document = cls.get_authorized_document(
            user_data,
            document_id
        )

        if document["status"] != "ACTIVE":
            raise PermissionError(
                "Document is not active."
            )

        existing = (
            cls.find_existing_knowledge_document(
                document_id
            )
        )

        if existing is None:
            return []

        return (
            DocumentChunkRepository.search_chunks(
                keyword=keyword,
                knowledge_doc_id=existing[
                    "knowledge_doc_id"
                ],
                limit=limit
            )
        )

    # =====================================
    # DISPLAY PROCESSING RESULT
    # =====================================

    @staticmethod
    def display_processing_result(result):
        """
        Display ingestion, ETL and vector
        synchronization results.
        """

        width = 70

        def section(title):
            print()
            print(f" {title}")
            print("-" * width)

        def field(label, value):
            print(f" {label:<24}: {value}")

        print("\n" + "=" * width)
        print(
            "AUTOMATED DOCUMENT PROCESSING RESULT".center(width)
        )
        print("=" * width)

        section("DOCUMENT INFORMATION")

        field("Document ID", result["document_id"])
        field("Document Name", result["document_name"])
        field(
            "Knowledge Document ID",
            result["knowledge_doc_id"]
        )

        summary = result.get("summary") or {}

        section("TEXT EXTRACTION")

        field("Extraction Status", "SUCCESS")
        field("Format", result.get("document_type", "n/a"))
        field("Elements Extracted", summary.get("extracted_elements", "n/a"))
        field("Pages Read By OCR", summary.get("ocr_pages", 0))

        section("CHUNK PROCESSING")

        field("Chunks Generated", result["chunks_generated"])
        field("Valid Chunks", result["valid_chunks"])
        field("Chunks Stored", result["chunks_saved"])
        field("Review Required", result["review_required_chunks"])
        field("Rejected Chunks", result["rejected_chunks"])
        field("Duplicates Removed", result["duplicate_chunks"])

        section("PIPELINE STATUS")

        field("Database", f"STORED ({result['chunks_saved']} chunks verified)")

        field("ETL Status", result["etl_status"])
        field("JSON Output", result["output_status"])
        field(
            "EHR Extraction",
            f"{result.get('extraction_status', 'NOT_STARTED')}"
            f" ({result.get('extraction_method') or 'n/a'})"
        )
        field(
            "Vector Status",
            result.get("vector_status", "NOT_STARTED")
        )

        vector_result = result.get("vector_result")

        if vector_result:
            section("VECTOR DATABASE")

            field(
                "Vectors Saved",
                vector_result["vectors_saved"]
            )

            field(
                "Vector Metadata Saved",
                vector_result["metadata_saved"]
            )

            field(
                "Stale Vectors Removed",
                vector_result["stale_vectors_removed"]
            )

            field(
                "Synchronized",
                vector_result["synchronized"]
            )

        print("\n" + "=" * width)

    # =====================================
    # COMPATIBILITY ALIASES
    # =====================================

    @classmethod
    def get_data_processing_status(
        cls,
        user_data,
        document_id
    ):
        """
        Compatibility alias for older menus.
        """

        return cls.get_ingestion_status(
            user_data,
            document_id
        )

    @classmethod
    def process_document_menu(
        cls,
        user_data
    ):
        """
        Console entry point for reprocessing.
        """

        value = input(
            "\nEnter Document ID: "
        ).strip()

        if not value.isdigit() or int(value) <= 0:
            print("\nInvalid Document ID.")
            return

        try:

            result = cls.process_document(
                user_data=user_data,
                document_id=int(value)
            )

            cls.display_processing_result(
                result
            )

        except (
            ValueError,
            FileNotFoundError,
            PermissionError
        ) as error:

            print(
                f"\nDocument processing failed: {error}"
            )

        except Exception:

            logger.exception(
                "Automated document processing failed."
            )

            print(
                "\nDocument processing failed. "
                "Check application logs."
            )