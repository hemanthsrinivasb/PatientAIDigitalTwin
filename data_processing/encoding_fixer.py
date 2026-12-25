# data_processing/encoding_fixer.py

"""
Encoding Repair Module.

AI Patient Digital Twin Platform
Sprint 2 - ETL Sanitization

Responsibilities:
- Repair encoding anomalies
- Normalize Unicode
- Detect suspicious replacement characters
- Preserve clinically meaningful symbols
- Generate encoding correction statistics

Libraries:
- ftfy
- unicodedata
- re
"""

import re
import unicodedata

import ftfy


class EncodingFixer:
    """
    Repairs common text encoding problems
    in extracted healthcare document chunks.
    """

    NORMALIZATION_FORM = "NFC"

    # =====================================
    # VALIDATE INPUT
    # =====================================

    @staticmethod
    def validate_text(text):
        """
        Ensure the input is a string.
        """

        if not isinstance(text, str):
            raise TypeError(
                "EncodingFixer expects string input."
            )

        return text

    # =====================================
    # REPAIR ENCODING
    # =====================================

    @staticmethod
    def repair_encoding(text):
        """
        Repair common encoding anomalies.

        Example:
        Patientâ€™s -> Patient’s
        """

        text = EncodingFixer.validate_text(text)

        return ftfy.fix_text(
            text,
            normalization=None
        )

    # =====================================
    # NORMALIZE UNICODE
    # =====================================

    @staticmethod
    def normalize_unicode(text):
        """
        Apply NFC Unicode normalization.

        NFC preserves meaningful clinical
        symbols while standardizing equivalent
        Unicode representations.
        """

        text = EncodingFixer.validate_text(text)

        return unicodedata.normalize(
            EncodingFixer.NORMALIZATION_FORM,
            text
        )

    # =====================================
    # DETECT REPLACEMENT CHARACTERS
    # =====================================

    @staticmethod
    def count_replacement_characters(text):
        """
        Count Unicode replacement characters.

        The replacement character indicates
        that original text may have been lost.
        """

        text = EncodingFixer.validate_text(text)

        return text.count("\uFFFD")

    # =====================================
    # DETECT SUSPICIOUS CONTROL CHARACTERS
    # =====================================

    @staticmethod
    def count_control_characters(text):
        """
        Count unwanted control characters.

        Tabs, newlines, and carriage returns
        are preserved.
        """

        text = EncodingFixer.validate_text(text)

        count = 0

        for char in text:

            category = unicodedata.category(char)

            if (
                category == "Cc"
                and char not in "\n\r\t"
            ):
                count += 1

        return count

    # =====================================
    # REMOVE UNWANTED CONTROL CHARACTERS
    # =====================================

    @staticmethod
    def remove_control_characters(text):
        """
        Remove unwanted control characters.

        Preserve:
        - Newlines
        - Tabs
        - Carriage returns
        """

        text = EncodingFixer.validate_text(text)

        cleaned = []

        for char in text:

            category = unicodedata.category(char)

            if (
                category == "Cc"
                and char not in "\n\r\t"
            ):
                continue

            cleaned.append(char)

        return "".join(cleaned)

    # =====================================
    # DETECT ENCODING ANOMALIES
    # =====================================

    @staticmethod
    def detect_anomalies(text):
        """
        Identify common encoding problems.

        Returns a dictionary containing
        anomaly statistics.
        """

        text = EncodingFixer.validate_text(text)

        replacement_count = (
            EncodingFixer.count_replacement_characters(
                text
            )
        )

        control_count = (
            EncodingFixer.count_control_characters(
                text
            )
        )

        suspicious_patterns = [
            r"â€™",
            r"â€œ",
            r"â€",
            r"Ã©",
            r"Ã±",
            r"Â "
        ]

        suspicious_count = 0

        for pattern in suspicious_patterns:

            suspicious_count += len(
                re.findall(
                    pattern,
                    text
                )
            )

        return {
            "replacement_characters": replacement_count,
            "control_characters": control_count,
            "suspicious_patterns": suspicious_count,
            "has_anomalies": (
                replacement_count > 0
                or control_count > 0
                or suspicious_count > 0
            )
        }

    # =====================================
    # MAIN ENCODING FIXER
    # =====================================

    @classmethod
    def fix_text(cls, text):
        """
        Execute complete encoding repair.

        Steps:
        1. Validate input
        2. Detect original anomalies
        3. Repair encoding
        4. Normalize Unicode
        5. Remove unwanted control characters
        6. Detect remaining anomalies
        7. Return text and statistics
        """

        original_text = cls.validate_text(text)

        original_anomalies = cls.detect_anomalies(
            original_text
        )

        repaired_text = cls.repair_encoding(
            original_text
        )

        normalized_text = cls.normalize_unicode(
            repaired_text
        )

        cleaned_text = cls.remove_control_characters(
            normalized_text
        )

        remaining_anomalies = cls.detect_anomalies(
            cleaned_text
        )

        return {
            "original_text": original_text,
            "cleaned_text": cleaned_text,
            "was_modified": (
                original_text != cleaned_text
            ),
            "original_length": len(original_text),
            "cleaned_length": len(cleaned_text),
            "original_anomalies": original_anomalies,
            "remaining_anomalies": remaining_anomalies,
            "requires_review": (
                remaining_anomalies[
                    "replacement_characters"
                ] > 0
                or remaining_anomalies[
                    "suspicious_patterns"
                ] > 0
            )
        }

    # =====================================
    # FIX MULTIPLE CHUNKS
    # =====================================

    @classmethod
    def fix_chunks(cls, chunks):
        """
        Repair encoding in multiple chunks.

        Input:
        List of dictionaries containing
        chunk_text.

        Preserves all original metadata.
        """

        if not isinstance(chunks, list):
            raise TypeError(
                "Chunks must be provided as a list."
            )

        processed_chunks = []

        for chunk in chunks:

            if not isinstance(chunk, dict):
                raise TypeError(
                    "Each chunk must be a dictionary."
                )

            text = chunk.get("chunk_text", "")

            result = cls.fix_text(text)

            updated_chunk = chunk.copy()

            updated_chunk["chunk_text"] = (
                result["cleaned_text"]
            )

            updated_chunk["encoding_metadata"] = {
                "was_modified": result["was_modified"],
                "requires_review": result["requires_review"],
                "original_anomalies": result[
                    "original_anomalies"
                ],
                "remaining_anomalies": result[
                    "remaining_anomalies"
                ]
            }

            processed_chunks.append(
                updated_chunk
            )

        return processed_chunks


# =====================================
# STANDALONE TEST
# =====================================

def main():

    print("\n" + "=" * 60)
    print("ENCODING FIXER TEST")
    print("=" * 60)

    sample_texts = [
        "Patientâ€™s medical history",
        "Temperature: 37°C",
        "Dosage: 500 µg",
        "Blood Pressure: 120/80 mmHg",
        "Patient\x00Name: Rahul",
        "Unrecoverable character: \uFFFD"
    ]

    for text in sample_texts:

        result = EncodingFixer.fix_text(text)

        print("\nOriginal:")
        print(result["original_text"])

        print("\nCleaned:")
        print(result["cleaned_text"])

        print(
            "Modified:",
            result["was_modified"]
        )

        print(
            "Requires Review:",
            result["requires_review"]
        )

        print("-" * 60)


if __name__ == "__main__":
    main()