"""
Automated ETL Sanitization Pipeline.

AI Patient Digital Twin Platform
Day 25 - Automated Ingestion Pipeline

Responsibilities:
- Accept newly extracted document chunks
- Load existing chunks through SQLAlchemy
- Repair encoding anomalies
- Sanitize unwanted characters
- Remove duplicate chunks
- Validate chunk quality
- Separate valid and invalid chunks
- Generate sanitized JSON output
- Generate validation reports
- Return clean chunks for SQLAlchemy persistence

This module does not modify database records.

Pipeline:
Extracted Chunks
    -> Encoding Repair
    -> Text Sanitization
    -> Duplicate Removal
    -> Quality Validation
    -> Validated Chunks
    -> SQLAlchemy Persistence (service layer)
"""

import copy
import json
import logging
import os
import tempfile

from datetime import datetime, timezone
from pathlib import Path

from utils import config

from data_processing.chunk_loader import ChunkLoader
from data_processing.encoding_fixer import EncodingFixer
from data_processing.text_sanitizer import TextSanitizer
from data_processing.duplicate_detector import DuplicateDetector
from data_processing.chunk_validator import ChunkValidator
from data_processing.validation_report import ValidationReport


logger = logging.getLogger(__name__)


class ETLPipeline:
    """
    Coordinates document chunk sanitization.

    Supports:
    - Newly extracted in-memory chunks
    - Existing SQLAlchemy-stored chunks
    """

    PROJECT_ROOT = Path(__file__).resolve().parent.parent

    SANITIZED_ROOT = config.DATA_ROOT / "sanitized"

    PIPELINE_VERSION = "2.0"

    # =====================================
    # VALIDATE DOCUMENT INFORMATION
    # =====================================

    @staticmethod
    def validate_document_info(document_info):
        """
        Validate document identity and metadata.

        For new uploads, knowledge_doc_id may
        not exist until SQLAlchemy persistence.
        """

        if not isinstance(document_info, dict):
            raise TypeError(
                "Document information must be a dictionary."
            )

        knowledge_doc_id = document_info.get(
            "knowledge_doc_id"
        )

        if knowledge_doc_id is not None:

            if (
                isinstance(knowledge_doc_id, bool)
                or not isinstance(knowledge_doc_id, int)
                or knowledge_doc_id <= 0
            ):
                raise ValueError(
                    "Knowledge document ID must be "
                    "a positive integer."
                )

        document_id = document_info.get(
            "document_id"
        )

        if document_id is not None:

            if (
                isinstance(document_id, bool)
                or not isinstance(document_id, int)
                or document_id <= 0
            ):
                raise ValueError(
                    "Document ID must be a positive integer."
                )

        source_reference = document_info.get(
            "source_reference"
        )

        document_name = document_info.get(
            "document_name"
        )

        if (
            knowledge_doc_id is None
            and document_id is None
            and not source_reference
        ):
            raise ValueError(
                "A document ID or source reference "
                "is required."
            )

        if (
            not isinstance(document_name, str)
            or not document_name.strip()
        ):
            raise ValueError(
                "Document name is required."
            )

        return document_info

    # =====================================
    # VALIDATE INPUT CHUNKS
    # =====================================

    @staticmethod
    def validate_input_chunks(chunks):
        """
        Validate the chunk collection.

        Empty individual chunks are allowed
        so ChunkValidator can reject them.
        """

        if not isinstance(chunks, list):
            raise TypeError(
                "Chunks must be a list."
            )

        for index, chunk in enumerate(chunks):

            if not isinstance(chunk, dict):
                raise TypeError(
                    f"Chunk {index} must be a dictionary."
                )

        return chunks

    # =====================================
    # PREPARE CHUNK METADATA
    # =====================================

    @classmethod
    def prepare_chunks(
        cls,
        document_info,
        chunks
    ):
        """
        Attach document identity and metadata
        to newly extracted chunks.

        Preserve existing chunk IDs,
        chapter, section, subsection, and page.
        """

        cls.validate_document_info(
            document_info
        )

        cls.validate_input_chunks(
            chunks
        )

        prepared_chunks = []

        for index, chunk in enumerate(chunks):

            prepared = copy.deepcopy(chunk)

            # Preserve existing values when
            # they are already available.

            prepared.setdefault(
                "chunk_index",
                index
            )

            prepared.setdefault(
                "document_name",
                document_info.get(
                    "document_name"
                )
            )

            prepared.setdefault(
                "document_type",
                document_info.get(
                    "document_type"
                )
            )

            prepared.setdefault(
                "source_reference",
                document_info.get(
                    "source_reference"
                )
            )

            if (
                document_info.get("document_id")
                is not None
            ):
                prepared.setdefault(
                    "document_id",
                    document_info["document_id"]
                )

            if (
                document_info.get("knowledge_doc_id")
                is not None
            ):
                prepared.setdefault(
                    "knowledge_doc_id",
                    document_info["knowledge_doc_id"]
                )

            prepared_chunks.append(
                prepared
            )

        return prepared_chunks

    # =====================================
    # PREPARE OUTPUT CHUNK
    # =====================================

    @staticmethod
    def prepare_output_chunk(chunk):
        """
        Preserve sanitized content,
        source metadata, and validation results.
        """

        return {
            "chunk_id": chunk.get("chunk_id"),
            "knowledge_doc_id": chunk.get(
                "knowledge_doc_id"
            ),
            "document_id": chunk.get(
                "document_id"
            ),
            "document_name": chunk.get(
                "document_name"
            ),
            "document_type": chunk.get(
                "document_type"
            ),
            "source_reference": chunk.get(
                "source_reference"
            ),
            "chunk_index": chunk.get(
                "chunk_index"
            ),
            "page": chunk.get(
                "page",
                chunk.get("page_number")
            ),
            "chapter": chunk.get("chapter"),
            "section": chunk.get("section"),
            "subsection": chunk.get("subsection"),
            "chunk_text": chunk.get(
                "chunk_text", ""
            ),
            "validation_status": chunk.get(
                "validation_status"
            ),
            "quality_score": chunk.get(
                "quality_score"
            ),
            "validation_issues": chunk.get(
                "validation_issues", []
            ),
            "encoding_metadata": chunk.get(
                "encoding_metadata", {}
            ),
            "sanitization_metadata": chunk.get(
                "sanitization_metadata", {}
            )
        }

    # =====================================
    # GET OUTPUT DIRECTORY
    # =====================================

    @classmethod
    def get_output_directory(
        cls,
        document_info
    ):
        """
        Return a stable output directory.

        Existing knowledge document:
            knowledge_document_<id>

        New healthcare document:
            document_<id>
        """

        cls.validate_document_info(
            document_info
        )

        knowledge_doc_id = document_info.get(
            "knowledge_doc_id"
        )

        if knowledge_doc_id is not None:

            folder_name = (
                f"knowledge_document_{knowledge_doc_id}"
            )

        else:

            document_id = document_info.get(
                "document_id"
            )

            if document_id is None:
                raise ValueError(
                    "A persisted document ID is required "
                    "to save ETL output."
                )

            folder_name = (
                f"document_{document_id}"
            )

        return cls.SANITIZED_ROOT / folder_name

    # =====================================
    # SAVE JSON ATOMICALLY
    # =====================================

    @staticmethod
    def save_json(data, output_path):
        """
        Write JSON to a temporary file.

        Replace the destination only after
        serialization succeeds.
        """

        path = Path(output_path).resolve()

        path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        temporary_path = None

        try:

            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                suffix=".tmp",
                prefix=path.stem + "_",
                dir=path.parent,
                delete=False
            ) as file:

                temporary_path = Path(file.name)

                json.dump(
                    data,
                    file,
                    indent=4,
                    ensure_ascii=False
                )

            os.replace(
                temporary_path,
                path
            )

        finally:

            if temporary_path is not None:
                temporary_path.unlink(
                    missing_ok=True
                )

        return str(path)

    # =====================================
    # PROCESS CHUNKS IN MEMORY
    # =====================================

    @classmethod
    def process_chunks(
        cls,
        document_info,
        chunks,
        save_output=False
    ):
        """
        Execute ETL without database writes.

        This is the primary Day 25 method.

        Returns:
        - Validated chunks
        - Review-required chunks
        - Rejected chunks
        - Duplicate statistics
        - Validation report
        """

        cls.validate_document_info(
            document_info
        )

        cls.validate_input_chunks(
            chunks
        )

        # ---------------------------------
        # STEP 1: PREPARE METADATA
        # ---------------------------------

        prepared_chunks = cls.prepare_chunks(
            document_info,
            chunks
        )

        # ---------------------------------
        # STEP 2: ENCODING REPAIR
        # ---------------------------------

        encoded_chunks = EncodingFixer.fix_chunks(
            prepared_chunks
        )

        # ---------------------------------
        # STEP 3: TEXT SANITIZATION
        # ---------------------------------

        sanitized_chunks = (
            TextSanitizer.sanitize_chunks(
                encoded_chunks,
                remove_decorations=False
            )
        )

        # ---------------------------------
        # STEP 4: DUPLICATE REMOVAL
        # ---------------------------------

        deduplication_result = (
            DuplicateDetector.remove_duplicates(
                sanitized_chunks,
                scope="document"
            )
        )

        unique_chunks = deduplication_result[
            "unique_chunks"
        ]

        # ---------------------------------
        # STEP 5: QUALITY VALIDATION
        # ---------------------------------

        validation_result = (
            ChunkValidator.validate_chunks(
                unique_chunks
            )
        )

        valid_chunks = validation_result[
            "valid_chunks"
        ]

        review_chunks = validation_result[
            "review_required_chunks"
        ]

        rejected_chunks = validation_result[
            "rejected_chunks"
        ]

        # ---------------------------------
        # STEP 6: GENERATE VALIDATION REPORT
        # ---------------------------------

        report = ValidationReport.generate_report(
            document_info=document_info,
            encoded_chunks=encoded_chunks,
            sanitized_chunks=sanitized_chunks,
            deduplication_result=deduplication_result,
            validation_result=validation_result
        )

        # ---------------------------------
        # STEP 7: PREPARE FINAL OUTPUT
        # ---------------------------------

        output = {
            "pipeline_version": cls.PIPELINE_VERSION,
            "document_id": document_info.get(
                "document_id"
            ),
            "knowledge_doc_id": document_info.get(
                "knowledge_doc_id"
            ),
            "document_name": document_info.get(
                "document_name"
            ),
            "document_type": document_info.get(
                "document_type"
            ),
            "source_reference": document_info.get(
                "source_reference"
            ),
            "processed_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "processing_status": report[
                "processing_status"
            ],
            "summary": {
                "input_chunks": len(chunks),
                "unique_chunks": len(unique_chunks),
                "valid_chunks": len(valid_chunks),
                "review_required_chunks": len(
                    review_chunks
                ),
                "rejected_chunks": len(
                    rejected_chunks
                ),
                "duplicate_chunks": len(
                    deduplication_result[
                        "duplicates"
                    ]
                )
            },
            "chunks": [
                cls.prepare_output_chunk(chunk)
                for chunk in valid_chunks
            ],
            "review_required_chunks": [
                cls.prepare_output_chunk(chunk)
                for chunk in review_chunks
            ],
            "rejected_chunks": [
                cls.prepare_output_chunk(chunk)
                for chunk in rejected_chunks
            ]
        }

        # ---------------------------------
        # STEP 8: OPTIONAL FILE OUTPUT
        # ---------------------------------

        sanitized_output_path = None
        validation_report_path = None

        if save_output:

            output_directory = (
                cls.get_output_directory(
                    document_info
                )
            )

            sanitized_output_path = cls.save_json(
                output,
                output_directory / "sanitized_chunks.json"
            )

            validation_report_path = cls.save_json(
                report,
                output_directory / "validation_report.json"
            )

        # ---------------------------------
        # STEP 9: RETURN RESULTS
        # ---------------------------------

        return {
            "success": True,
            "document_id": document_info.get(
                "document_id"
            ),
            "knowledge_doc_id": document_info.get(
                "knowledge_doc_id"
            ),
            "processing_status": report[
                "processing_status"
            ],
            "input_chunks": len(chunks),
            "valid_chunks": len(valid_chunks),
            "review_required_chunks": len(
                review_chunks
            ),
            "rejected_chunks": len(
                rejected_chunks
            ),
            "duplicate_chunks": len(
                deduplication_result[
                    "duplicates"
                ]
            ),
            "validated_chunks": output["chunks"],
            "review_chunks": output[
                "review_required_chunks"
            ],
            "rejected_chunk_data": output[
                "rejected_chunks"
            ],
            "sanitized_output_path": (
                sanitized_output_path
            ),
            "validation_report_path": (
                validation_report_path
            ),
            "output": output,
            "report": report
        }

    # =====================================
    # PROCESS EXISTING KNOWLEDGE DOCUMENT
    # =====================================

    @classmethod
    def process_document(
        cls,
        knowledge_doc_id,
        save_output=True
    ):
        """
        Compatibility method for Day 24.

        Loads existing chunks through SQLAlchemy
        and sanitizes them without database writes.
        """

        ChunkLoader.validate_document_id(
            knowledge_doc_id
        )

        loaded = ChunkLoader.load_chunks(
            knowledge_doc_id
        )

        document_info = {
            "knowledge_doc_id": loaded[
                "knowledge_doc_id"
            ],
            "document_name": loaded[
                "document_name"
            ],
            "document_type": loaded[
                "document_type"
            ],
            "source_reference": loaded[
                "source_reference"
            ]
        }

        return cls.process_chunks(
            document_info=document_info,
            chunks=loaded["chunks"],
            save_output=save_output
        )

    # =====================================
    # FINALIZE OUTPUT AFTER PERSISTENCE
    # =====================================

    @classmethod
    def finalize_output(
        cls,
        etl_result,
        knowledge_doc_id
    ):
        """
        Save ETL results after successful
        SQLAlchemy persistence.

        Called by the ingestion service
        after database commit.

        Does not modify database records.
        """

        ChunkLoader.validate_document_id(
            knowledge_doc_id
        )

        if not isinstance(etl_result, dict):
            raise TypeError(
                "ETL result must be a dictionary."
            )

        output = copy.deepcopy(
            etl_result["output"]
        )

        report = copy.deepcopy(
            etl_result["report"]
        )

        output["knowledge_doc_id"] = (
            knowledge_doc_id
        )

        output["processed_at"] = datetime.now(
            timezone.utc
        ).isoformat()

        report["document"][
            "knowledge_doc_id"
        ] = knowledge_doc_id

        # Update document-level references
        # without changing source chunk IDs.

        for category in (
            "chunks",
            "review_required_chunks",
            "rejected_chunks"
        ):

            for chunk in output.get(
                category, []
            ):

                chunk["knowledge_doc_id"] = (
                    knowledge_doc_id
                )

        document_info = {
            "knowledge_doc_id": knowledge_doc_id,
            "document_name": output.get(
                "document_name"
            ),
            "source_reference": output.get(
                "source_reference"
            )
        }

        output_directory = (
            cls.get_output_directory(
                document_info
            )
        )

        sanitized_path = cls.save_json(
            output,
            output_directory / "sanitized_chunks.json"
        )

        report_path = cls.save_json(
            report,
            output_directory / "validation_report.json"
        )

        return {
            "sanitized_output_path": sanitized_path,
            "validation_report_path": report_path
        }

    # =====================================
    # DISPLAY RESULT
    # =====================================

    @staticmethod
    def display_result(result):
        """
        Display ETL processing statistics.
        """

        print("\n" + "=" * 70)
        print("ETL SANITIZATION RESULT")
        print("=" * 70)

        print(
            "Processing Status:",
            result["processing_status"]
        )

        print(
            "Input Chunks:",
            result["input_chunks"]
        )

        print(
            "Valid Chunks:",
            result["valid_chunks"]
        )

        print(
            "Review Required:",
            result["review_required_chunks"]
        )

        print(
            "Rejected Chunks:",
            result["rejected_chunks"]
        )

        print(
            "Duplicates Removed:",
            result["duplicate_chunks"]
        )

        print("=" * 70)


# =====================================
# STANDALONE TEST
# =====================================

def main():

    print("\n" + "=" * 70)
    print("DAY 25 ETL PIPELINE TEST")
    print("=" * 70)

    document_info = {
        "document_id": 999,
        "document_name": "synthetic_report.pdf",
        "document_type": "PDF",
        "source_reference": "synthetic://document-999"
    }

    chunks = [
        {
            "chunk_index": 0,
            "chunk_text": (
                "Patientâ€™s medical history "
                "includes hypertension."
            )
        },
        {
            "chunk_index": 1,
            "chunk_text": (
                "Blood   Pressure: 120/80 mmHg"
            )
        },
        {
            "chunk_index": 2,
            "chunk_text": (
                "Blood Pressure: 120/80 mmHg"
            )
        },
        {
            "chunk_index": 3,
            "chunk_text": ""
        }
    ]

    result = ETLPipeline.process_chunks(
        document_info=document_info,
        chunks=chunks,
        save_output=False
    )

    ETLPipeline.display_result(
        result
    )

    print("\nValidated Chunks:")

    for chunk in result["validated_chunks"]:

        print(
            chunk["chunk_text"]
        )


if __name__ == "__main__":
    main()