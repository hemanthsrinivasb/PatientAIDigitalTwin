"""
ETL Validation Report Generator.

AI Patient Digital Twin Platform
Sprint 2 - Data Sanitization

Responsibilities:
- Aggregate ETL processing statistics
- Track encoding corrections
- Track text sanitization
- Track duplicate removal
- Summarize chunk validation results
- Generate structured JSON reports
- Preserve source references
- Avoid storing clinical text in reports

Libraries:
- json
- pathlib
- datetime
- collections

No database schema changes required.
"""

import json

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


class ValidationReport:
    """
    Generates validation reports for the
    document ETL sanitization pipeline.
    """

    PROJECT_ROOT = Path(__file__).resolve().parent.parent

    REPORT_ROOT = (
        PROJECT_ROOT / "data" / "sanitized"
    )

    REPORT_VERSION = "1.0"

    # =====================================
    # VALIDATE INPUT
    # =====================================

    @staticmethod
    def validate_input(value, name):
        """
        Ensure the supplied value is a dictionary.
        """

        if not isinstance(value, dict):
            raise TypeError(
                f"{name} must be a dictionary."
            )

        return value

    # =====================================
    # ENCODING STATISTICS
    # =====================================

    @staticmethod
    def get_encoding_statistics(chunks):
        """
        Summarize encoding repairs.

        Expected metadata:
        chunk["encoding_metadata"]
        """

        if not isinstance(chunks, list):
            raise TypeError(
                "Chunks must be a list."
            )

        modified_count = 0
        review_count = 0

        original_anomalies = Counter()
        remaining_anomalies = Counter()

        for chunk in chunks:

            metadata = chunk.get(
                "encoding_metadata", {}
            )

            if metadata.get("was_modified", False):
                modified_count += 1

            if metadata.get("requires_review", False):
                review_count += 1

            for key, value in metadata.get(
                "original_anomalies", {}
            ).items():

                if (
                    isinstance(value, int)
                    and not isinstance(value, bool)
                ):
                    original_anomalies[key] += value

            for key, value in metadata.get(
                "remaining_anomalies", {}
            ).items():

                if (
                    isinstance(value, int)
                    and not isinstance(value, bool)
                ):
                    remaining_anomalies[key] += value

        return {
            "chunks_modified": modified_count,
            "chunks_requiring_review": review_count,
            "original_anomalies": dict(
                original_anomalies
            ),
            "remaining_anomalies": dict(
                remaining_anomalies
            )
        }

    # =====================================
    # SANITIZATION STATISTICS
    # =====================================

    @staticmethod
    def get_sanitization_statistics(chunks):
        """
        Summarize text sanitization results.

        Expected metadata:
        chunk["sanitization_metadata"]
        """

        if not isinstance(chunks, list):
            raise TypeError(
                "Chunks must be a list."
            )

        modified_count = 0
        characters_removed = 0
        unwanted_characters = 0
        empty_chunks = 0

        for chunk in chunks:

            metadata = chunk.get(
                "sanitization_metadata", {}
            )

            if metadata.get("was_modified", False):
                modified_count += 1

            characters_removed += metadata.get(
                "characters_removed", 0
            )

            unwanted_characters += metadata.get(
                "unwanted_characters_detected", 0
            )

            if metadata.get("is_empty", False):
                empty_chunks += 1

        return {
            "chunks_modified": modified_count,
            "characters_removed": characters_removed,
            "unwanted_characters_detected": (
                unwanted_characters
            ),
            "empty_chunks_after_sanitization": (
                empty_chunks
            )
        }

    # =====================================
    # DEDUPLICATION STATISTICS
    # =====================================

    @staticmethod
    def get_deduplication_statistics(result):
        """
        Extract duplicate detection statistics.

        Expected:
        DuplicateDetector.remove_duplicates()
        """

        ValidationReport.validate_input(
            result,
            "Deduplication result"
        )

        statistics = result.get(
            "statistics", {}
        )

        duplicates = result.get(
            "duplicates", []
        )

        return {
            "total_input_chunks": statistics.get(
                "total_input_chunks", 0
            ),
            "total_unique_chunks": statistics.get(
                "total_unique_chunks", 0
            ),
            "total_duplicates": statistics.get(
                "total_duplicates", 0
            ),
            "exact_duplicates": statistics.get(
                "exact_duplicates", 0
            ),
            "normalized_duplicates": statistics.get(
                "normalized_duplicates", 0
            ),
            "scope": statistics.get(
                "scope", "document"
            ),
            "duplicate_chunk_ids": [
                item.get("chunk_id")
                for item in duplicates
            ],
            "duplicate_details": [
                {
                    "chunk_id": item.get("chunk_id"),
                    "duplicate_of": item.get(
                        "duplicate_of"
                    ),
                    "duplicate_type": item.get(
                        "duplicate_type"
                    )
                }
                for item in duplicates
            ]
        }

    # =====================================
    # VALIDATION STATISTICS
    # =====================================

    @staticmethod
    def get_validation_statistics(result):
        """
        Summarize chunk quality validation.

        Expected:
        ChunkValidator.validate_chunks()
        """

        ValidationReport.validate_input(
            result,
            "Validation result"
        )

        statistics = result.get(
            "statistics", {}
        )

        valid_chunks = result.get(
            "valid_chunks", []
        )

        review_chunks = result.get(
            "review_required_chunks", []
        )

        rejected_chunks = result.get(
            "rejected_chunks", []
        )

        total = statistics.get(
            "total_chunks", 0
        )

        valid_count = len(valid_chunks)
        review_count = len(review_chunks)
        rejected_count = len(rejected_chunks)

        valid_percentage = (
            round(valid_count / total * 100, 2)
            if total > 0
            else 0.0
        )

        return {
            "total_chunks": total,
            "valid_chunks": valid_count,
            "review_required_chunks": review_count,
            "rejected_chunks": rejected_count,
            "valid_percentage": valid_percentage,
            "issue_counts": statistics.get(
                "issue_counts", {}
            ),
            "review_required_chunk_ids": [
                chunk.get("chunk_id")
                for chunk in review_chunks
            ],
            "rejected_chunk_ids": [
                chunk.get("chunk_id")
                for chunk in rejected_chunks
            ]
        }

    # =====================================
    # GENERATE COMPLETE REPORT
    # =====================================

    @classmethod
    def generate_report(
        cls,
        document_info,
        encoded_chunks,
        sanitized_chunks,
        deduplication_result,
        validation_result
    ):
        """
        Generate the complete ETL report.

        Processing stages:
        1. Encoding repair
        2. Text sanitization
        3. Duplicate detection
        4. Chunk validation

        Returns:
            Structured report dictionary.
        """

        cls.validate_input(
            document_info,
            "Document information"
        )

        encoding_stats = (
            cls.get_encoding_statistics(
                encoded_chunks
            )
        )

        sanitization_stats = (
            cls.get_sanitization_statistics(
                sanitized_chunks
            )
        )

        duplicate_stats = (
            cls.get_deduplication_statistics(
                deduplication_result
            )
        )

        validation_stats = (
            cls.get_validation_statistics(
                validation_result
            )
        )

        total_input = duplicate_stats[
            "total_input_chunks"
        ]

        duplicate_count = duplicate_stats[
            "total_duplicates"
        ]

        valid_count = validation_stats[
            "valid_chunks"
        ]

        review_count = validation_stats[
            "review_required_chunks"
        ]

        rejected_count = validation_stats[
            "rejected_chunks"
        ]

        # =====================================
        # RECONCILE CHUNK COUNTS
        # =====================================

        reconciled_total = (
            duplicate_count
            + valid_count
            + review_count
            + rejected_count
        )

        if reconciled_total != total_input:
            raise ValueError(
                "ETL chunk reconciliation failed. "
                f"Input: {total_input}, "
                f"Reconciled: {reconciled_total}"
            )

        # =====================================
        # DETERMINE PROCESSING STATUS
        # =====================================

        if total_input == 0:

            processing_status = "NO_DATA"

        elif valid_count == 0:

            processing_status = "NO_VALID_CHUNKS"

        elif review_count > 0 or rejected_count > 0:

            processing_status = "COMPLETED_WITH_WARNINGS"

        else:

            processing_status = "COMPLETED"

        # =====================================
        # GENERATE REPORT
        # =====================================

        report = {
            "report_version": cls.REPORT_VERSION,
            "generated_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "processing_status": processing_status,

            "document": {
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
                )
            },

            "summary": {
                "total_input_chunks": total_input,
                "valid_chunks": valid_count,
                "review_required_chunks": review_count,
                "rejected_chunks": rejected_count,
                "duplicate_chunks": duplicate_count,
                "total_unique_chunks": duplicate_stats[
                    "total_unique_chunks"
                ],
                "valid_percentage": validation_stats[
                    "valid_percentage"
                ],
                "reconciliation_passed": True
            },

            "encoding": encoding_stats,

            "sanitization": sanitization_stats,

            "deduplication": duplicate_stats,

            "validation": validation_stats
        }

        return report

    # =====================================
    # SAVE REPORT AS JSON
    # =====================================

    @classmethod
    def save_report(
        cls,
        report,
        output_path=None
    ):
        """
        Save ETL validation report as JSON.

        Default location:
        reports/etl/knowledge_document_<id>_report.json

        Uses atomic file replacement.
        """

        cls.validate_input(
            report,
            "Validation report"
        )

        document_info = report.get(
            "document", {}
        )

        knowledge_doc_id = document_info.get(
            "knowledge_doc_id"
        )

        if output_path is None:

            if (
                isinstance(knowledge_doc_id, bool)
                or not isinstance(knowledge_doc_id, int)
                or knowledge_doc_id <= 0
            ):
                raise ValueError(
                    "A valid knowledge_doc_id is "
                    "required for the default report path."
                )

            output_path = (
                cls.REPORT_ROOT
                / f"knowledge_document_{knowledge_doc_id}_report.json"
            )

        path = Path(output_path).resolve()

        path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        temporary_path = path.with_name(
            path.name + ".tmp"
        )

        try:

            with temporary_path.open(
                "w",
                encoding="utf-8"
            ) as file:

                json.dump(
                    report,
                    file,
                    indent=4,
                    ensure_ascii=False
                )

            temporary_path.replace(
                path
            )

        finally:

            temporary_path.unlink(
                missing_ok=True
            )

        return str(path)

    # =====================================
    # LOAD EXISTING REPORT
    # =====================================

    @staticmethod
    def load_report(file_path):
        """
        Load a previously generated ETL report.
        """

        path = Path(file_path).resolve()

        if not path.is_file():
            raise FileNotFoundError(
                f"Report not found: {path}"
            )

        with path.open(
            "r",
            encoding="utf-8"
        ) as file:

            report = json.load(file)

        if not isinstance(report, dict):
            raise ValueError(
                "Invalid validation report format."
            )

        return report

    # =====================================
    # DISPLAY REPORT
    # =====================================

    @staticmethod
    def display_report(report):
        """
        Display ETL validation statistics.

        Does not print patient clinical text.
        """

        ValidationReport.validate_input(
            report,
            "Validation report"
        )

        document = report["document"]
        summary = report["summary"]

        print("\n" + "=" * 70)
        print("ETL VALIDATION REPORT")
        print("=" * 70)

        print(
            f"Knowledge Document ID : "
            f"{document['knowledge_doc_id']}"
        )

        print(
            f"Document Name         : "
            f"{document['document_name']}"
        )

        print(
            f"Processing Status     : "
            f"{report['processing_status']}"
        )

        print("\nCHUNK STATISTICS")
        print("-" * 70)

        print(
            f"Input Chunks          : "
            f"{summary['total_input_chunks']}"
        )

        print(
            f"Valid Chunks          : "
            f"{summary['valid_chunks']}"
        )

        print(
            f"Review Required       : "
            f"{summary['review_required_chunks']}"
        )

        print(
            f"Rejected Chunks       : "
            f"{summary['rejected_chunks']}"
        )

        print(
            f"Duplicate Chunks      : "
            f"{summary['duplicate_chunks']}"
        )

        print(
            f"Unique Chunks         : "
            f"{summary['total_unique_chunks']}"
        )

        print(
            f"Valid Percentage      : "
            f"{summary['valid_percentage']}%"
        )

        print("\nENCODING STATISTICS")
        print("-" * 70)

        print(
            "Chunks Modified:",
            report["encoding"]["chunks_modified"]
        )

        print(
            "Chunks Requiring Review:",
            report["encoding"][
                "chunks_requiring_review"
            ]
        )

        print("\nSANITIZATION STATISTICS")
        print("-" * 70)

        print(
            "Chunks Modified:",
            report["sanitization"]["chunks_modified"]
        )

        print(
            "Characters Removed:",
            report["sanitization"]["characters_removed"]
        )

        print(
            "Unwanted Characters:",
            report["sanitization"][
                "unwanted_characters_detected"
            ]
        )

        print("\nVALIDATION ISSUES")
        print("-" * 70)

        issue_counts = report[
            "validation"
        ]["issue_counts"]

        if not issue_counts:

            print("No validation issues detected.")

        else:

            for issue, count in issue_counts.items():

                print(
                    f"{issue}: {count}"
                )

        print("\n" + "=" * 70)


# =====================================
# STANDALONE TEST
# =====================================

def main():
    """
    Run a synthetic validation report test.

    No real patient data or database
    operations are involved.
    """

    print("\n" + "=" * 70)
    print("ETL VALIDATION REPORT TEST")
    print("=" * 70)

    document_info = {
        "knowledge_doc_id": 999,
        "document_name": "synthetic_patient_report.pdf",
        "document_type": "PDF",
        "source_reference": "synthetic-test-document"
    }

    encoded_chunks = [
        {
            "chunk_id": 101,
            "encoding_metadata": {
                "was_modified": True,
                "requires_review": False,
                "original_anomalies": {
                    "replacement_characters": 0,
                    "control_characters": 1,
                    "suspicious_patterns": 1,
                    "has_anomalies": True
                },
                "remaining_anomalies": {
                    "replacement_characters": 0,
                    "control_characters": 0,
                    "suspicious_patterns": 0,
                    "has_anomalies": False
                }
            }
        },
        {
            "chunk_id": 102,
            "encoding_metadata": {
                "was_modified": False,
                "requires_review": False,
                "original_anomalies": {},
                "remaining_anomalies": {}
            }
        },
        {
            "chunk_id": 103,
            "encoding_metadata": {
                "was_modified": False,
                "requires_review": False,
                "original_anomalies": {},
                "remaining_anomalies": {}
            }
        }
    ]

    sanitized_chunks = [
        {
            "chunk_id": 101,
            "sanitization_metadata": {
                "was_modified": True,
                "characters_removed": 5,
                "unwanted_characters_detected": 1,
                "is_empty": False
            }
        },
        {
            "chunk_id": 102,
            "sanitization_metadata": {
                "was_modified": False,
                "characters_removed": 0,
                "unwanted_characters_detected": 0,
                "is_empty": False
            }
        },
        {
            "chunk_id": 103,
            "sanitization_metadata": {
                "was_modified": False,
                "characters_removed": 0,
                "unwanted_characters_detected": 0,
                "is_empty": False
            }
        }
    ]

    deduplication_result = {
        "statistics": {
            "total_input_chunks": 3,
            "total_unique_chunks": 2,
            "total_duplicates": 1,
            "exact_duplicates": 1,
            "normalized_duplicates": 0,
            "scope": "document"
        },
        "duplicates": [
            {
                "chunk_id": 103,
                "duplicate_of": 101,
                "duplicate_type": "EXACT"
            }
        ]
    }

    validation_result = {
        "statistics": {
            "total_chunks": 2,
            "valid_chunks": 1,
            "review_required_chunks": 1,
            "rejected_chunks": 0,
            "issue_counts": {
                "SHORT_CONTENT": 1
            }
        },
        "valid_chunks": [
            {
                "chunk_id": 101,
                "validation_status": "VALID"
            }
        ],
        "review_required_chunks": [
            {
                "chunk_id": 102,
                "validation_status": "REVIEW_REQUIRED"
            }
        ],
        "rejected_chunks": []
    }

    report = ValidationReport.generate_report(
        document_info=document_info,
        encoded_chunks=encoded_chunks,
        sanitized_chunks=sanitized_chunks,
        deduplication_result=deduplication_result,
        validation_result=validation_result
    )

    ValidationReport.display_report(
        report
    )

    output_path = ValidationReport.save_report(
        report
    )

    print("\nReport saved successfully:")
    print(output_path)


if __name__ == "__main__":
    main()