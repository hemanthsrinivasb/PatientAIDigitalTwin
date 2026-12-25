# data_processing/duplicate_detector.py

"""
Duplicate Chunk Detection Module.

AI Patient Digital Twin Platform
Sprint 2 - ETL Sanitization

Responsibilities:
- Detect exact duplicate chunks
- Detect normalized duplicate chunks
- Generate SHA-256 fingerprints
- Preserve document metadata
- Preserve sliding-window overlap
- Record duplicate chunk IDs
- Generate deduplication statistics

Libraries:
- hashlib
- re
- unicodedata

Important:
This module does not use fuzzy similarity.

Clinically similar text is not necessarily
clinically equivalent.
"""

import hashlib
import re
import unicodedata


class DuplicateDetector:
    """
    Detects and removes duplicate document chunks.

    Exact duplicates:
        Identical chunk text.

    Normalized duplicates:
        Text differing only in whitespace
        or letter casing.

    Similar chunks containing different
    clinical information are preserved.
    """

    # =====================================
    # VALIDATE TEXT
    # =====================================

    @staticmethod
    def validate_text(text):
        """
        Validate chunk text.
        """

        if not isinstance(text, str):
            raise TypeError(
                "Chunk text must be a string."
            )

        return text

    # =====================================
    # NORMALIZE TEXT
    # =====================================

    @staticmethod
    def normalize_text(text):
        """
        Normalize text for duplicate comparison.

        Steps:
        1. Normalize Unicode to NFC.
        2. Normalize line endings.
        3. Collapse repeated whitespace.
        4. Remove leading/trailing whitespace.
        5. Apply case-insensitive comparison.

        Clinical punctuation, numerical values,
        and units remain unchanged.
        """

        text = DuplicateDetector.validate_text(
            text
        )

        normalized = unicodedata.normalize(
            "NFC",
            text
        )

        normalized = normalized.replace(
            "\r\n",
            "\n"
        ).replace(
            "\r",
            "\n"
        )

        normalized = re.sub(
            r"\s+",
            " ",
            normalized
        )

        normalized = normalized.strip()

        return normalized.casefold()

    # =====================================
    # GENERATE EXACT HASH
    # =====================================

    @staticmethod
    def generate_exact_hash(text):
        """
        Generate SHA-256 from original text.

        Used to detect exact duplicates.
        """

        text = DuplicateDetector.validate_text(
            text
        )

        return hashlib.sha256(
            text.encode("utf-8")
        ).hexdigest()

    # =====================================
    # GENERATE NORMALIZED HASH
    # =====================================

    @classmethod
    def generate_normalized_hash(cls, text):
        """
        Generate SHA-256 from normalized text.

        Used to detect formatting-only
        duplicates.
        """

        normalized = cls.normalize_text(text)

        return hashlib.sha256(
            normalized.encode("utf-8")
        ).hexdigest()

    # =====================================
    # CHECK EXACT DUPLICATES
    # =====================================

    @classmethod
    def are_exact_duplicates(
        cls,
        text1,
        text2
    ):
        """
        Return True if both texts
        are exactly identical.
        """

        return (
            cls.generate_exact_hash(text1)
            == cls.generate_exact_hash(text2)
        )

    # =====================================
    # CHECK NORMALIZED DUPLICATES
    # =====================================

    @classmethod
    def are_normalized_duplicates(
        cls,
        text1,
        text2
    ):
        """
        Return True if both texts are
        equivalent after normalization.
        """

        return (
            cls.generate_normalized_hash(text1)
            == cls.generate_normalized_hash(text2)
        )

    # =====================================
    # DEDUPLICATE CHUNKS
    # =====================================

    @classmethod
    def remove_duplicates(
        cls,
        chunks,
        scope="document"
    ):
        """
        Remove duplicate document chunks.

        Args:
            chunks:
                List of chunk dictionaries.

            scope:
                "document" - Compare within each
                document identity.

                "global" - Compare across all
                supplied chunks.

        Returns:
            Dictionary containing:
            - unique_chunks
            - duplicates
            - statistics

        The first occurrence is retained.

        Original chunk IDs and metadata
        are preserved.
        """

        if not isinstance(chunks, list):
            raise TypeError(
                "Chunks must be provided as a list."
            )

        if scope not in ("document", "global"):
            raise ValueError(
                "Scope must be 'document' or 'global'."
            )

        unique_chunks = []
        duplicates = []

        # Maps normalized hashes to
        # previously retained chunks.
        seen_hashes = {}

        for position, chunk in enumerate(chunks):

            if not isinstance(chunk, dict):
                raise TypeError(
                    f"Chunk at position {position} "
                    "must be a dictionary."
                )

            text = chunk.get("chunk_text", "")

            cls.validate_text(text)

            # Empty chunks are handled later
            # by ChunkValidator.
            if not text.strip():
                unique_chunks.append(
                    chunk.copy()
                )
                continue

            exact_hash = cls.generate_exact_hash(
                text
            )

            normalized_hash = (
                cls.generate_normalized_hash(
                    text
                )
            )

            # ---------------------------------
            # DOCUMENT IDENTITY
            # ---------------------------------

            if scope == "document":

                document_identity = (
                    chunk.get("knowledge_doc_id")
                    or chunk.get("document_id")
                    or chunk.get("document_name")
                )

                if document_identity is None:
                    raise ValueError(
                        "Document identity is required "
                        "for document-scoped deduplication."
                    )

            else:
                document_identity = "__GLOBAL__"

            key = (
                str(document_identity),
                normalized_hash
            )

            # ---------------------------------
            # FIRST OCCURRENCE
            # ---------------------------------

            if key not in seen_hashes:

                retained = chunk.copy()

                seen_hashes[key] = {
                    "chunk": retained,
                    "exact_hash": exact_hash
                }

                unique_chunks.append(retained)

                continue

            # ---------------------------------
            # DUPLICATE DETECTED
            # ---------------------------------

            original = seen_hashes[key]

            retained_chunk = original["chunk"]

            duplicate_type = (
                "EXACT"
                if exact_hash == original["exact_hash"]
                else "NORMALIZED"
            )

            duplicates.append({
                "chunk_id": chunk.get("chunk_id"),
                "chunk_index": chunk.get(
                    "chunk_index"
                ),
                "duplicate_of": retained_chunk.get(
                    "chunk_id"
                ),
                "duplicate_type": duplicate_type,
                "document_identity": (
                    document_identity
                ),
                "normalized_hash": normalized_hash,
                "source_position": position
            })

        # =====================================
        # STATISTICS
        # =====================================

        exact_duplicates = sum(
            1
            for item in duplicates
            if item["duplicate_type"] == "EXACT"
        )

        normalized_duplicates = sum(
            1
            for item in duplicates
            if item["duplicate_type"] == "NORMALIZED"
        )

        return {
            "unique_chunks": unique_chunks,
            "duplicates": duplicates,
            "statistics": {
                "total_input_chunks": len(chunks),
                "total_unique_chunks": len(
                    unique_chunks
                ),
                "total_duplicates": len(
                    duplicates
                ),
                "exact_duplicates": exact_duplicates,
                "normalized_duplicates": (
                    normalized_duplicates
                ),
                "scope": scope
            }
        }

    # =====================================
    # DETECT DUPLICATES WITHOUT REMOVAL
    # =====================================

    @classmethod
    def detect_duplicates(
        cls,
        chunks,
        scope="document"
    ):
        """
        Identify duplicates without modifying
        the supplied chunk collection.
        """

        result = cls.remove_duplicates(
            chunks,
            scope=scope
        )

        return result["duplicates"]

    # =====================================
    # PRINT DEDUPLICATION REPORT
    # =====================================

    @staticmethod
    def display_report(result):
        """
        Display deduplication statistics.
        """

        statistics = result["statistics"]

        print("\n" + "=" * 60)
        print("CHUNK DEDUPLICATION REPORT")
        print("=" * 60)

        print(
            "Input Chunks:",
            statistics["total_input_chunks"]
        )

        print(
            "Unique Chunks:",
            statistics["total_unique_chunks"]
        )

        print(
            "Duplicates Removed:",
            statistics["total_duplicates"]
        )

        print(
            "Exact Duplicates:",
            statistics["exact_duplicates"]
        )

        print(
            "Normalized Duplicates:",
            statistics["normalized_duplicates"]
        )

        print(
            "Deduplication Scope:",
            statistics["scope"]
        )

        if result["duplicates"]:

            print("\nREMOVED DUPLICATES")
            print("-" * 60)

            for duplicate in result["duplicates"]:

                print(
                    f"Chunk {duplicate['chunk_id']} "
                    f"duplicates "
                    f"{duplicate['duplicate_of']} "
                    f"({duplicate['duplicate_type']})"
                )

        print("=" * 60)


# =====================================
# STANDALONE TEST
# =====================================

def main():

    print("\n" + "=" * 60)
    print("DUPLICATE DETECTOR TEST")
    print("=" * 60)

    sample_chunks = [
        {
            "chunk_id": 101,
            "document_name": "patient_report.pdf",
            "page": 1,
            "chunk_text": "Patient has hypertension."
        },
        {
            "chunk_id": 102,
            "document_name": "patient_report.pdf",
            "page": 2,
            "chunk_text": "Patient has hypertension."
        },
        {
            "chunk_id": 103,
            "document_name": "patient_report.pdf",
            "page": 2,
            "chunk_text": "Patient   has hypertension."
        },
        {
            "chunk_id": 104,
            "document_name": "patient_report.pdf",
            "page": 3,
            "chunk_text": "Patient has diabetes."
        },
        {
            "chunk_id": 105,
            "document_name": "patient_report.pdf",
            "page": 3,
            "chunk_text": (
                "Patient has hypertension "
                "and diabetes."
            )
        }
    ]

    result = DuplicateDetector.remove_duplicates(
        sample_chunks
    )

    DuplicateDetector.display_report(
        result
    )

    print("\nRETAINED CHUNKS")
    print("-" * 60)

    for chunk in result["unique_chunks"]:

        print(
            f"Chunk {chunk['chunk_id']}: "
            f"{chunk['chunk_text']}"
        )


if __name__ == "__main__":
    main()