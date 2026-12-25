"""
Patient Document ETL Service.

AI Patient Digital Twin Platform
Sprint 2 - ETL Sanitization

Responsibilities:
- Verify authenticated patient
- Verify document ownership
- Resolve knowledge document
- Execute ETL sanitization
- Generate sanitized JSON
- Generate validation report
- Support document reprocessing

Database:
SQLAlchemy ORM

This service does not modify original chunks.
"""
import logging

from services.document_ingestion_service import (
    DocumentIngestionService
)

from data_processing.etl_pipeline import (
    ETLPipeline
)

from repository.document_chunk_repository import (
    DocumentChunkRepository
)


logger = logging.getLogger(__name__)

class ETLService:
    """
    Patient-authorized ETL orchestration service.
    """

    # =====================================
    # VALIDATE DOCUMENT ID
    # =====================================

    @staticmethod
    def validate_document_id(document_id):
        """
        Validate healthcare document ID.
        """

        if (
            isinstance(document_id, bool)
            or not isinstance(document_id, int)
            or document_id <= 0
        ):
            raise ValueError(
                "Document ID must be a positive integer."
            )

        return document_id

    # =====================================
    # GENERATE KNOWLEDGE REFERENCE
    # =====================================

    @staticmethod
    def get_knowledge_reference(document_id):
        """
        Generate the existing stable reference
        used by the document data_processing service.
        """

        ETLService.validate_document_id(
            document_id
        )

        return (
            f"healthcare-document://{document_id}"
        )

    # =====================================
    # RESOLVE KNOWLEDGE DOCUMENT
    # =====================================

    @staticmethod
    def get_knowledge_document_id(document_id):
        """
        Resolve healthcare document ID to
        its corresponding knowledge document.

        Uses existing DocumentChunkRepository.

        Authorization must occur before
        invoking this method.
        """

        # =====================================
        # GENERATE STABLE REFERENCE
        # =====================================

        reference = ETLService.get_knowledge_reference(
            document_id
        )

        # =====================================
        # RETRIEVE KNOWLEDGE DOCUMENT
        # =====================================

        knowledge_document = (
            DocumentChunkRepository.get_document_by_path(
                reference
            )
        )

        # =====================================
        # VERIFY INGESTION
        # =====================================

        if knowledge_document is None:

            raise ValueError(
                "Document has not been ingested. "
                "Process the document first."
            )

        # =====================================
        # RETURN KNOWLEDGE DOCUMENT ID
        # =====================================

        return knowledge_document["knowledge_doc_id"]

    # =====================================
    # VERIFY PATIENT DOCUMENT
    # =====================================

    @staticmethod
    def get_authorized_document(
        user_data,
        document_id
    ):
        """
        Verify patient ownership before ETL.

        Reject deleted or inactive documents.
        """

        ETLService.validate_document_id(
            document_id
        )

        document = (
            DocumentIngestionService
            .get_authorized_document(
                user_data,
                document_id
            )
        )

        if document["status"] != "ACTIVE":
            raise PermissionError(
                "Document is not active."
            )

        return document

    # =====================================
    # PROCESS PATIENT DOCUMENT
    # =====================================

    @classmethod
    def process_document(
        cls,
        user_data,
        document_id,
        save_output=True
    ):
        """
        Execute ETL for an authorized document.

        Workflow:
        1. Verify ownership
        2. Resolve knowledge document
        3. Load chunks using SQLAlchemy
        4. Run ETL pipeline
        5. Save sanitized output and report
        """

        document = cls.get_authorized_document(
            user_data,
            document_id
        )

        knowledge_doc_id = (
            cls.get_knowledge_document_id(
                document_id
            )
        )

        logger.info(
            "Starting ETL for document %s",
            document_id
        )

        result = ETLPipeline.process_document(
            knowledge_doc_id=knowledge_doc_id,
            save_output=save_output
        )

        return {
            "success": result["success"],
            "document_id": document_id,
            "patient_id": document["patient_id"],
            "document_name": document["file_name"],
            "knowledge_doc_id": knowledge_doc_id,
            "processing_status": result[
                "processing_status"
            ],
            "input_chunks": result[
                "input_chunks"
            ],
            "valid_chunks": result[
                "valid_chunks"
            ],
            "review_required_chunks": result[
                "review_required_chunks"
            ],
            "rejected_chunks": result[
                "rejected_chunks"
            ],
            "duplicate_chunks": result[
                "duplicate_chunks"
            ],
            "sanitized_output_path": result[
                "sanitized_output_path"
            ],
            "validation_report_path": result[
                "validation_report_path"
            ]
        }

    # =====================================
    # REPROCESS DOCUMENT ETL
    # =====================================

    @classmethod
    def reprocess_document(
        cls,
        user_data,
        document_id
    ):
        """
        Re-run ETL on the document's current
        stored chunks.

        Existing sanitized output is replaced.
        """

        return cls.process_document(
            user_data=user_data,
            document_id=document_id,
            save_output=True
        )

    # =====================================
    # DISPLAY ETL RESULT
    # =====================================

    @staticmethod
    def display_result(result):
        """
        Display ETL summary without
        printing sensitive clinical text.
        """

        print("\n" + "=" * 70)
        print("DOCUMENT ETL SANITIZATION RESULT")
        print("=" * 70)

        print(
            f"Document ID          : "
            f"{result['document_id']}"
        )

        print(
            f"Document Name        : "
            f"{result['document_name']}"
        )

        print(
            f"Knowledge Document ID: "
            f"{result['knowledge_doc_id']}"
        )

        print(
            f"Processing Status    : "
            f"{result['processing_status']}"
        )

        print(
            f"Input Chunks         : "
            f"{result['input_chunks']}"
        )

        print(
            f"Valid Chunks         : "
            f"{result['valid_chunks']}"
        )

        print(
            f"Review Required      : "
            f"{result['review_required_chunks']}"
        )

        print(
            f"Rejected Chunks      : "
            f"{result['rejected_chunks']}"
        )

        print(
            f"Duplicates Removed   : "
            f"{result['duplicate_chunks']}"
        )

        print(
            f"Sanitized JSON       : "
            f"{result['sanitized_output_path']}"
        )

        print(
            f"Validation Report    : "
            f"{result['validation_report_path']}"
        )

        print("=" * 70)

    # =====================================
    # PATIENT CONSOLE ENTRY POINT
    # =====================================

    @classmethod
    def process_document_menu(
        cls,
        user_data
    ):
        """
        Patient-facing ETL processing menu.

        Requires an authenticated patient session.
        """

        print("\n" + "=" * 60)
        print("DOCUMENT ETL SANITIZATION")
        print("=" * 60)

        while True:

            document_id_input = input(
                "\nEnter Document ID: "
            ).strip()

            if (
                document_id_input.isdigit()
                and int(document_id_input) > 0
            ):
                document_id = int(
                    document_id_input
                )
                break

            print(
                "\nInvalid Document ID."
            )

        try:

            result = cls.process_document(
                user_data=user_data,
                document_id=document_id
            )

            cls.display_result(
                result
            )

        except (
            ValueError,
            PermissionError,
            FileNotFoundError
        ) as error:

            print(
                f"\nETL processing failed: {error}"
            )

        except Exception:

            logger.exception(
                "Patient ETL processing failed."
            )

            print(
                "\nETL processing failed. "
                "Please check the application logs."
            )