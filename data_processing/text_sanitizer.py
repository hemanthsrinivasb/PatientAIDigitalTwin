# data_processing/text_sanitizer.py

"""
Text Sanitization Module.

AI Patient Digital Twin Platform
Sprint 2 - ETL Sanitization

Responsibilities:
- Normalize whitespace
- Remove unwanted control characters
- Remove zero-width formatting characters
- Normalize line endings
- Preserve clinically meaningful symbols
- Preserve chunk metadata
- Generate sanitization statistics

Libraries:
- re
- unicodedata

Note:
Encoding repair is handled separately by
data_processing/encoding_fixer.py.
"""

import re
import unicodedata


class TextSanitizer:
    """
    Performs conservative text sanitization
    on extracted healthcare document chunks.

    Does not alter clinical values, units,
    or medical terminology.
    """

    # =====================================
    # CONFIGURATION
    # =====================================

    MAX_CONSECUTIVE_NEWLINES = 2

    # Preserve these clinically meaningful
    # Unicode formatting characters.

    PRESERVED_FORMAT_CHARACTERS = {
        "\u200d",  # Zero-width joiner
    }

    # =====================================
    # VALIDATE INPUT
    # =====================================

    @staticmethod
    def validate_text(text):
        """
        Ensure the supplied value is a string.
        """

        if not isinstance(text, str):
            raise TypeError(
                "TextSanitizer expects string input."
            )

        return text

    # =====================================
    # NORMALIZE LINE ENDINGS
    # =====================================

    @staticmethod
    def normalize_line_endings(text):
        """
        Convert Windows and legacy line endings
        into standard newline characters.
        """

        text = TextSanitizer.validate_text(text)

        return (
            text.replace("\r\n", "\n")
            .replace("\r", "\n")
        )

    # =====================================
    # REMOVE CONTROL CHARACTERS
    # =====================================

    @staticmethod
    def remove_control_characters(text):
        """
        Remove unwanted Unicode control
        and formatting characters.

        Preserve:
        - Newlines
        - Tabs
        - Clinically meaningful characters
        """

        text = TextSanitizer.validate_text(text)

        cleaned = []

        for character in text:

            category = unicodedata.category(
                character
            )

            # Preserve newline and tab.

            if character in ("\n", "\t"):
                cleaned.append(character)
                continue

            # Remove control characters.

            if category == "Cc":
                continue

            # Remove most invisible formatting
            # characters, except explicitly
            # preserved characters.

            if category == "Cf":

                if character in (
                    TextSanitizer
                    .PRESERVED_FORMAT_CHARACTERS
                ):
                    cleaned.append(character)

                continue

            cleaned.append(character)

        return "".join(cleaned)

    # =====================================
    # NORMALIZE UNICODE SPACES
    # =====================================

    @staticmethod
    def normalize_unicode_spaces(text):
        """
        Convert unusual Unicode spaces
        into ordinary spaces.

        Examples:
        - Non-breaking space
        - Thin space
        - En space
        - Em space
        """

        text = TextSanitizer.validate_text(text)

        normalized = []

        for character in text:

            if (
                unicodedata.category(character)
                == "Zs"
            ):
                normalized.append(" ")

            else:
                normalized.append(character)

        return "".join(normalized)

    # =====================================
    # NORMALIZE HORIZONTAL WHITESPACE
    # =====================================

    @staticmethod
    def normalize_horizontal_whitespace(text):
        """
        Replace repeated spaces and tabs
        with a single space.

        Preserve line boundaries.
        """

        text = TextSanitizer.validate_text(text)

        return re.sub(
            r"[ \t]+",
            " ",
            text
        )

    # =====================================
    # REMOVE SPACES AROUND NEWLINES
    # =====================================

    @staticmethod
    def trim_line_whitespace(text):
        """
        Remove leading and trailing spaces
        from individual lines.
        """

        text = TextSanitizer.validate_text(text)

        return re.sub(
            r" *\n *",
            "\n",
            text
        )

    # =====================================
    # NORMALIZE BLANK LINES
    # =====================================

    @classmethod
    def normalize_blank_lines(cls, text):
        """
        Limit consecutive newline characters.

        By default, retain at most one
        blank line between paragraphs.
        """

        text = cls.validate_text(text)

        return re.sub(
            r"\n{3,}",
            "\n" * cls.MAX_CONSECUTIVE_NEWLINES,
            text
        )

    # =====================================
    # REMOVE REPEATED DECORATIVE LINES
    # =====================================

    @staticmethod
    def remove_decorative_lines(text):
        """
        Remove lines consisting entirely
        of repeated decorative characters.

        Examples:
        --------------------
        ====================
        ********************

        Preserve meaningful separators
        appearing within clinical text.
        """

        text = TextSanitizer.validate_text(text)

        pattern = (
            r"(?m)^[ \t]*"
            r"([-=_*])\1{4,}"
            r"[ \t]*$"
        )

        return re.sub(
            pattern,
            "",
            text
        )

    # =====================================
    # COUNT UNWANTED CHARACTERS
    # =====================================

    @staticmethod
    def count_unwanted_characters(text):
        """
        Count control and invisible formatting
        characters before sanitization.
        """

        text = TextSanitizer.validate_text(text)

        count = 0

        for character in text:

            category = unicodedata.category(
                character
            )

            if (
                category == "Cc"
                and character not in "\n\t\r"
            ):
                count += 1

            elif (
                category == "Cf"
                and character not in
                TextSanitizer.PRESERVED_FORMAT_CHARACTERS
            ):
                count += 1

        return count

    # =====================================
    # MAIN SANITIZATION METHOD
    # =====================================

    @classmethod
    def sanitize_text(
        cls,
        text,
        remove_decorations=False
    ):
        """
        Execute complete text sanitization.

        Steps:
        1. Validate input
        2. Normalize line endings
        3. Remove unwanted control characters
        4. Normalize Unicode spaces
        5. Normalize repeated whitespace
        6. Trim line whitespace
        7. Normalize blank lines
        8. Optionally remove decorative lines

        Returns:
            Dictionary containing sanitized
            text and processing statistics.
        """

        original_text = cls.validate_text(text)

        original_length = len(original_text)

        unwanted_count = (
            cls.count_unwanted_characters(
                original_text
            )
        )

        cleaned = cls.normalize_line_endings(
            original_text
        )

        cleaned = cls.remove_control_characters(
            cleaned
        )

        cleaned = cls.normalize_unicode_spaces(
            cleaned
        )

        cleaned = cls.normalize_horizontal_whitespace(
            cleaned
        )

        cleaned = cls.trim_line_whitespace(
            cleaned
        )

        cleaned = cls.normalize_blank_lines(
            cleaned
        )

        if remove_decorations:

            cleaned = cls.remove_decorative_lines(
                cleaned
            )

            cleaned = cls.normalize_blank_lines(
                cleaned
            )

        cleaned = cleaned.strip()

        return {
            "original_text": original_text,
            "sanitized_text": cleaned,
            "was_modified": (
                original_text != cleaned
            ),
            "original_length": original_length,
            "sanitized_length": len(cleaned),
            "characters_removed": max(
                0,
                original_length - len(cleaned)
            ),
            "unwanted_characters_detected": (
                unwanted_count
            ),
            "is_empty": not bool(cleaned)
        }

    # =====================================
    # SANITIZE MULTIPLE CHUNKS
    # =====================================

    @classmethod
    def sanitize_chunks(
        cls,
        chunks,
        remove_decorations=False
    ):
        """
        Sanitize a list of document chunks.

        Preserves:
        - chunk_id
        - document_name
        - chapter
        - section
        - subsection
        - page
        - Other existing metadata

        Returns:
            List of sanitized chunk dictionaries.
        """

        if not isinstance(chunks, list):
            raise TypeError(
                "Chunks must be provided as a list."
            )

        sanitized_chunks = []

        for index, chunk in enumerate(chunks):

            if not isinstance(chunk, dict):
                raise TypeError(
                    f"Chunk {index} must be a dictionary."
                )

            text = chunk.get(
                "chunk_text",
                ""
            )

            result = cls.sanitize_text(
                text,
                remove_decorations=remove_decorations
            )

            updated_chunk = chunk.copy()

            updated_chunk["chunk_text"] = (
                result["sanitized_text"]
            )

            updated_chunk["sanitization_metadata"] = {
                "was_modified": result[
                    "was_modified"
                ],
                "original_length": result[
                    "original_length"
                ],
                "sanitized_length": result[
                    "sanitized_length"
                ],
                "characters_removed": result[
                    "characters_removed"
                ],
                "unwanted_characters_detected": result[
                    "unwanted_characters_detected"
                ],
                "is_empty": result["is_empty"]
            }

            sanitized_chunks.append(
                updated_chunk
            )

        return sanitized_chunks


# =====================================
# STANDALONE TEST
# =====================================

def main():

    print("\n" + "=" * 60)
    print("TEXT SANITIZER TEST")
    print("=" * 60)

    sample_text = (
        "Patient   Name:     Rahul Sharma\n\n\n"
        "Blood Pressure:    120/80 mmHg\n"
        "HbA1c:   6.5%\n"
        "Blood Group:  O+\n"
        "Temperature:   37°C\n"
        "Dosage:  500 µg\n"
        "Patient\x00Record"
    )

    result = TextSanitizer.sanitize_text(
        sample_text
    )

    print("\nORIGINAL TEXT")
    print("-" * 60)
    print(result["original_text"])

    print("\nSANITIZED TEXT")
    print("-" * 60)
    print(result["sanitized_text"])

    print("\nSANITIZATION STATISTICS")
    print("-" * 60)

    print(
        "Modified:",
        result["was_modified"]
    )

    print(
        "Original Length:",
        result["original_length"]
    )

    print(
        "Sanitized Length:",
        result["sanitized_length"]
    )

    print(
        "Characters Removed:",
        result["characters_removed"]
    )

    print(
        "Unwanted Characters:",
        result["unwanted_characters_detected"]
    )

    print(
        "Is Empty:",
        result["is_empty"]
    )


if __name__ == "__main__":
    main()