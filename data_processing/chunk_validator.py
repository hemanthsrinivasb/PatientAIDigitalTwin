"""
Chunk Quality Validation Module.

AI Patient Digital Twin Platform
Sprint 2 - ETL Sanitization

Responsibilities:
- Validate sanitized document chunks
- Check essential metadata
- Detect suspicious OCR content
- Preserve clinical measurements
- Generate rule-based quality scores
- Classify chunks as:
    VALID
    REVIEW_REQUIRED
    REJECTED
- Generate validation statistics

No database operations are performed here.
"""

import re
import unicodedata

from collections import Counter


class ChunkValidator:
    """
    Performs conservative quality validation
    on sanitized healthcare document chunks.

    Does not modify medical values.
    """

    # =====================================
    # CONFIGURATION
    # =====================================

    MIN_RECOMMENDED_LENGTH = 20

    MAX_RECOMMENDED_LENGTH = 5000

    MAX_SYMBOL_RATIO = 0.40

    MAX_REPLACEMENT_CHARACTERS = 0

    VALID_STATUSES = {
        "VALID",
        "REVIEW_REQUIRED",
        "REJECTED"
    }

    # Common short clinical expressions.
    # These should not be rejected simply
    # because they contain few characters.

    CLINICAL_PATTERNS = [
        r"\bBP\s*:\s*\d{2,3}/\d{2,3}\b",
        r"\bHbA1c\s*:\s*\d+(?:\.\d+)?\s*%",
        r"\bSpO2\s*:\s*\d+(?:\.\d+)?\s*%",
        r"\b(?:O|A|B|AB)[+-]\b",
        r"\b\d+(?:\.\d+)?\s*(?:mg|g|mcg|µg|mL|mmHg)\b",
        r"\b\d+(?:\.\d+)?\s*°C\b"
    ]

    # =====================================
    # VALIDATE CHUNK STRUCTURE
    # =====================================

    @staticmethod
    def validate_chunk_structure(chunk):
        """
        Ensure the chunk is a dictionary.

        Returns:
            List of validation issues.
        """

        issues = []

        if not isinstance(chunk, dict):

            issues.append({
                "code": "INVALID_STRUCTURE",
                "severity": "ERROR",
                "message": (
                    "Chunk must be a dictionary."
                )
            })

        return issues

    # =====================================
    # CHECK CLINICAL CONTENT
    # =====================================

    @classmethod
    def contains_clinical_pattern(cls, text):
        """
        Identify common clinical expressions.

        This is a heuristic only.
        """

        for pattern in cls.CLINICAL_PATTERNS:

            if re.search(
                pattern,
                text,
                flags=re.IGNORECASE
            ):
                return True

        return False

    # =====================================
    # COUNT REPLACEMENT CHARACTERS
    # =====================================

    @staticmethod
    def count_replacement_characters(text):
        """
        Count Unicode replacement characters.
        """

        return text.count("\uFFFD")

    # =====================================
    # COUNT CONTROL CHARACTERS
    # =====================================

    @staticmethod
    def count_control_characters(text):
        """
        Count unexpected control characters.

        Newlines and tabs are allowed.
        """

        count = 0

        for character in text:

            category = unicodedata.category(
                character
            )

            if (
                category == "Cc"
                and character not in "\n\r\t"
            ):
                count += 1

        return count

    # =====================================
    # CALCULATE SYMBOL RATIO
    # =====================================

    @staticmethod
    def calculate_symbol_ratio(text):
        """
        Calculate the proportion of
        punctuation and symbol characters.

        High values may indicate OCR noise.

        Clinical symbols are not removed.
        """

        if not text:
            return 0.0

        symbol_count = sum(
            1
            for character in text
            if unicodedata.category(character)[0]
            in ("P", "S")
        )

        return symbol_count / len(text)

    # =====================================
    # CHECK SOURCE METADATA
    # =====================================

    @staticmethod
    def validate_metadata(chunk):
        """
        Check source metadata.

        Accepts either:
        - knowledge_doc_id
        - document_id
        - document_name

        Existing metadata is preserved.
        """

        issues = []

        source_identity = (
            chunk.get("knowledge_doc_id")
            or chunk.get("document_id")
            or chunk.get("document_name")
        )

        if source_identity is None:

            issues.append({
                "code": "MISSING_DOCUMENT_REFERENCE",
                "severity": "ERROR",
                "message": (
                    "Chunk has no document reference."
                )
            })

        chunk_id = chunk.get("chunk_id")

        if chunk_id is None:

            issues.append({
                "code": "MISSING_CHUNK_ID",
                "severity": "WARNING",
                "message": (
                    "Chunk ID is missing."
                )
            })

        page = chunk.get(
            "page",
            chunk.get("page_number")
        )

        if page is not None:

            if (
                isinstance(page, bool)
                or not isinstance(page, int)
                or page <= 0
            ):

                issues.append({
                    "code": "INVALID_PAGE_NUMBER",
                    "severity": "WARNING",
                    "message": (
                        "Page number must be "
                        "a positive integer."
                    )
                })

        return issues

    # =====================================
    # VALIDATE TEXT QUALITY
    # =====================================

    @classmethod
    def validate_text_quality(cls, text):
        """
        Evaluate text quality without
        changing its content.

        Returns:
            List of issues.
        """

        issues = []

        if not isinstance(text, str):

            issues.append({
                "code": "INVALID_TEXT_TYPE",
                "severity": "ERROR",
                "message": (
                    "Chunk text must be a string."
                )
            })

            return issues

        if not text.strip():

            issues.append({
                "code": "EMPTY_CHUNK",
                "severity": "ERROR",
                "message": (
                    "Chunk contains no usable text."
                )
            })

            return issues

        # ---------------------------------
        # SHORT CONTENT
        # ---------------------------------

        if len(text.strip()) < cls.MIN_RECOMMENDED_LENGTH:

            if not cls.contains_clinical_pattern(text):

                issues.append({
                    "code": "SHORT_CONTENT",
                    "severity": "WARNING",
                    "message": (
                        "Chunk is shorter than "
                        "the recommended length."
                    )
                })

        # ---------------------------------
        # LONG CONTENT
        # ---------------------------------

        if len(text) > cls.MAX_RECOMMENDED_LENGTH:

            issues.append({
                "code": "LONG_CONTENT",
                "severity": "WARNING",
                "message": (
                    "Chunk exceeds the "
                    "recommended length."
                )
            })

        # ---------------------------------
        # UNICODE REPLACEMENT CHARACTERS
        # ---------------------------------

        replacement_count = (
            cls.count_replacement_characters(
                text
            )
        )

        if (
            replacement_count
            > cls.MAX_REPLACEMENT_CHARACTERS
        ):

            issues.append({
                "code": "REPLACEMENT_CHARACTERS",
                "severity": "WARNING",
                "message": (
                    f"Found {replacement_count} "
                    "Unicode replacement characters."
                )
            })

        # ---------------------------------
        # CONTROL CHARACTERS
        # ---------------------------------

        control_count = (
            cls.count_control_characters(
                text
            )
        )

        if control_count > 0:

            issues.append({
                "code": "CONTROL_CHARACTERS",
                "severity": "WARNING",
                "message": (
                    f"Found {control_count} "
                    "unexpected control characters."
                )
            })

        # ---------------------------------
        # SYMBOL RATIO
        # ---------------------------------

        symbol_ratio = (
            cls.calculate_symbol_ratio(
                text
            )
        )

        if symbol_ratio > cls.MAX_SYMBOL_RATIO:

            issues.append({
                "code": "HIGH_SYMBOL_RATIO",
                "severity": "WARNING",
                "message": (
                    "Chunk contains an unusually "
                    "high proportion of symbols."
                )
            })

        # ---------------------------------
        # SUSPICIOUS OCR CONTENT
        # ---------------------------------

        # Detect long sequences of repeated
        # punctuation often associated with
        # extraction artifacts.

        if re.search(
            r"[^\w\s]{8,}",
            text,
            flags=re.UNICODE
        ):

            issues.append({
                "code": "SUSPICIOUS_OCR_SYMBOLS",
                "severity": "WARNING",
                "message": (
                    "Chunk contains a long sequence "
                    "of punctuation or symbols."
                )
            })

        return issues

    # =====================================
    # CALCULATE QUALITY SCORE
    # =====================================

    @staticmethod
    def calculate_quality_score(issues):
        """
        Generate a rule-based quality score.

        Starting score: 1.0

        ERROR:   -0.50
        WARNING: -0.10

        This is not a clinical confidence score.
        """

        score = 1.0

        for issue in issues:

            severity = issue.get("severity")

            if severity == "ERROR":
                score -= 0.50

            elif severity == "WARNING":
                score -= 0.10

        return round(
            max(0.0, min(1.0, score)),
            2
        )

    # =====================================
    # DETERMINE VALIDATION STATUS
    # =====================================

    @staticmethod
    def determine_status(issues):
        """
        Determine final validation status.

        Any ERROR:
            REJECTED

        Any WARNING:
            REVIEW_REQUIRED

        No issues:
            VALID
        """

        severities = {
            issue.get("severity")
            for issue in issues
        }

        if "ERROR" in severities:
            return "REJECTED"

        if "WARNING" in severities:
            return "REVIEW_REQUIRED"

        return "VALID"

    # =====================================
    # VALIDATE SINGLE CHUNK
    # =====================================

    @classmethod
    def validate_chunk(cls, chunk):
        """
        Validate a single sanitized chunk.

        Preserves all original metadata.

        Returns:
            Chunk dictionary containing
            validation information.
        """

        structure_issues = (
            cls.validate_chunk_structure(
                chunk
            )
        )

        if structure_issues:

            return {
                "chunk_id": None,
                "chunk_text": "",
                "validation_status": "REJECTED",
                "quality_score": 0.0,
                "validation_issues": structure_issues
            }

        validated_chunk = chunk.copy()

        text = chunk.get(
            "chunk_text",
            ""
        )

        issues = []

        # Validate source metadata.

        issues.extend(
            cls.validate_metadata(
                chunk
            )
        )

        # Validate text quality.

        issues.extend(
            cls.validate_text_quality(
                text
            )
        )

        status = cls.determine_status(
            issues
        )

        score = cls.calculate_quality_score(
            issues
        )

        validated_chunk["validation_status"] = (
            status
        )

        validated_chunk["quality_score"] = (
            score
        )

        validated_chunk["validation_issues"] = (
            issues
        )

        return validated_chunk

    # =====================================
    # VALIDATE MULTIPLE CHUNKS
    # =====================================

    @classmethod
    def validate_chunks(cls, chunks):
        """
        Validate a collection of chunks.

        Returns:
            - all_chunks
            - valid_chunks
            - review_required_chunks
            - rejected_chunks
            - statistics
        """

        if not isinstance(chunks, list):
            raise TypeError(
                "Chunks must be provided as a list."
            )

        all_chunks = []

        valid_chunks = []

        review_required_chunks = []

        rejected_chunks = []

        for chunk in chunks:

            result = cls.validate_chunk(
                chunk
            )

            all_chunks.append(result)

            status = result[
                "validation_status"
            ]

            if status == "VALID":

                valid_chunks.append(
                    result
                )

            elif status == "REVIEW_REQUIRED":

                review_required_chunks.append(
                    result
                )

            else:

                rejected_chunks.append(
                    result
                )

        # ---------------------------------
        # ISSUE STATISTICS
        # ---------------------------------

        issue_counter = Counter()

        for chunk in all_chunks:

            for issue in chunk[
                "validation_issues"
            ]:

                issue_counter[
                    issue["code"]
                ] += 1

        statistics = {
            "total_chunks": len(all_chunks),
            "valid_chunks": len(valid_chunks),
            "review_required_chunks": len(
                review_required_chunks
            ),
            "rejected_chunks": len(
                rejected_chunks
            ),
            "issue_counts": dict(
                issue_counter
            )
        }

        return {
            "all_chunks": all_chunks,
            "valid_chunks": valid_chunks,
            "review_required_chunks": (
                review_required_chunks
            ),
            "rejected_chunks": rejected_chunks,
            "statistics": statistics
        }

    # =====================================
    # DISPLAY VALIDATION REPORT
    # =====================================

    @staticmethod
    def display_report(result):
        """
        Display chunk validation statistics.
        """

        statistics = result["statistics"]

        print("\n" + "=" * 60)
        print("CHUNK VALIDATION REPORT")
        print("=" * 60)

        print(
            "Total Chunks:",
            statistics["total_chunks"]
        )

        print(
            "Valid:",
            statistics["valid_chunks"]
        )

        print(
            "Review Required:",
            statistics["review_required_chunks"]
        )

        print(
            "Rejected:",
            statistics["rejected_chunks"]
        )

        print("\nISSUE SUMMARY")
        print("-" * 60)

        if not statistics["issue_counts"]:

            print("No validation issues found.")

        else:

            for code, count in (
                statistics["issue_counts"].items()
            ):

                print(
                    f"{code}: {count}"
                )

        print("=" * 60)


# =====================================
# STANDALONE TEST
# =====================================

def main():

    print("\n" + "=" * 60)
    print("CHUNK VALIDATOR TEST")
    print("=" * 60)

    sample_chunks = [
        {
            "chunk_id": 101,
            "document_id": 1,
            "page": 1,
            "chunk_text": (
                "Patient has a history of "
                "hypertension and diabetes."
            )
        },
        {
            "chunk_id": 102,
            "document_id": 1,
            "page": 2,
            "chunk_text": "BP: 120/80"
        },
        {
            "chunk_id": 103,
            "document_id": 1,
            "page": 3,
            "chunk_text": ""
        },
        {
            "chunk_id": 104,
            "document_id": 1,
            "page": 4,
            "chunk_text": (
                "Patient\uFFFD medical history"
            )
        },
        {
            "chunk_id": 105,
            "document_id": 1,
            "page": -1,
            "chunk_text": (
                "Clinical assessment indicates "
                "the need for follow-up."
            )
        },
        {
            "chunk_id": 106,
            "document_id": 1,
            "page": 5,
            "chunk_text": "##########"
        }
    ]

    result = ChunkValidator.validate_chunks(
        sample_chunks
    )

    ChunkValidator.display_report(
        result
    )

    print("\nINDIVIDUAL RESULTS")
    print("-" * 60)

    for chunk in result["all_chunks"]:

        print(
            f"\nChunk ID: {chunk.get('chunk_id')}"
        )

        print(
            "Status:",
            chunk["validation_status"]
        )

        print(
            "Quality Score:",
            chunk["quality_score"]
        )

        print(
            "Issues:",
            [
                issue["code"]
                for issue in chunk[
                    "validation_issues"
                ]
            ]
        )


if __name__ == "__main__":
    main()