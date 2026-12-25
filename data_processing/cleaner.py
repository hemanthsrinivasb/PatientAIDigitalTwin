# data_processing/cleaner.py

"""
Text cleaning module for AI Patient Digital Twin Platform.

Responsibilities:
- Normalize extracted document text
- Remove unnecessary whitespace
- Remove control characters
- Preserve medical information
- Preserve document hierarchy
- Prepare text for semantic chunking

Supports:
- PDF extraction output
- DOCX extraction output
- OCR extraction output

No third-party dependencies required.
"""

import re
import unicodedata
from typing import Any


class TextCleaner:
    """
    Reusable text cleaning service.

    Designed for healthcare document data_processing
    and RAG preprocessing.
    """

    MAX_CONSECUTIVE_NEWLINES = 2

    # =====================================
    # NORMALIZE UNICODE
    # =====================================

    @staticmethod
    def normalize_unicode(text: str) -> str:
        """
        Normalize Unicode without unnecessarily
        changing medical symbols.

        NFC normalization preserves characters
        such as:
        - µ
        - °
        - ±
        - ≥
        - ≤
        """

        if not isinstance(text, str):
            raise TypeError(
                "Text must be a string."
            )

        return unicodedata.normalize(
            "NFC",
            text
        )

    # =====================================
    # NORMALIZE LINE ENDINGS
    # =====================================

    @staticmethod
    def normalize_line_endings(text: str) -> str:
        """
        Convert Windows and older Mac line
        endings into standard newlines.
        """

        return (
            text.replace("\r\n", "\n")
                .replace("\r", "\n")
        )

    # =====================================
    # REMOVE CONTROL CHARACTERS
    # =====================================

    @staticmethod
    def remove_control_characters(text: str) -> str:
        """
        Remove non-printable control characters.

        Preserve:
        - Newlines
        - Tabs

        Remove:
        - Null bytes
        - Backspace
        - Other unwanted control characters
        """

        return "".join(
            char
            for char in text
            if (
                char in "\n\t"
                or not unicodedata.category(
                    char
                ).startswith("C")
            )
        )

    # =====================================
    # NORMALIZE WHITESPACE
    # =====================================

    @staticmethod
    def normalize_whitespace(text: str) -> str:
        """
        Remove duplicate horizontal spaces.

        Preserve newlines because they may
        indicate paragraphs or headings.
        """

        lines = text.split("\n")

        cleaned_lines = []

        for line in lines:

            line = line.replace(
                "\t",
                " "
            )

            line = re.sub(
                r"[^\S\n]+",
                " ",
                line
            )

            cleaned_lines.append(
                line.strip()
            )

        return "\n".join(
            cleaned_lines
        )

    # =====================================
    # REMOVE EXCESSIVE BLANK LINES
    # =====================================

    @staticmethod
    def remove_extra_blank_lines(text: str) -> str:
        """
        Preserve paragraph separation while
        removing excessive blank lines.
        """

        return re.sub(
            r"\n{3,}",
            "\n" * TextCleaner.MAX_CONSECUTIVE_NEWLINES,
            text
        )

    # =====================================
    # REMOVE PAGE NUMBER LINES
    # =====================================

    @staticmethod
    def remove_page_numbers(text: str) -> str:
        """
        Remove standalone page-number labels.

        Examples:
            Page 1
            Page 2 of 10

        This is optional because some documents
        may contain meaningful page references.
        """

        pattern = (
            r"(?im)^\s*"
            r"page\s+\d+"
            r"(?:\s+of\s+\d+)?"
            r"\s*$"
        )

        return re.sub(
            pattern,
            "",
            text
        )

    # =====================================
    # CLEAN TEXT
    # =====================================

    @staticmethod
    def clean(
        text: str,
        remove_page_numbers: bool = False
    ) -> str:
        """
        Apply the complete cleaning pipeline.

        Args:
            text:
                Extracted document text.

            remove_page_numbers:
                Whether to remove standalone
                page-number lines.

        Returns:
            Cleaned text.
        """

        if not isinstance(text, str):
            raise TypeError(
                "Text must be a string."
            )

        if not text:
            return ""

        cleaned_text = (
            TextCleaner.normalize_unicode(
                text
            )
        )

        cleaned_text = (
            TextCleaner.normalize_line_endings(
                cleaned_text
            )
        )

        cleaned_text = (
            TextCleaner.remove_control_characters(
                cleaned_text
            )
        )

        cleaned_text = (
            TextCleaner.normalize_whitespace(
                cleaned_text
            )
        )

        if remove_page_numbers:

            cleaned_text = (
                TextCleaner.remove_page_numbers(
                    cleaned_text
                )
            )

        cleaned_text = (
            TextCleaner.remove_extra_blank_lines(
                cleaned_text
            )
        )

        return cleaned_text.strip()

    # =====================================
    # CLEAN DOCUMENT ELEMENT
    # =====================================

    @staticmethod
    def clean_element(
        element: dict[str, Any]
    ) -> dict[str, Any]:
        """
        Clean one extracted document element.

        Preserve metadata such as:
        - document_name
        - page
        - chapter
        - section
        - subsection
        - heading_level
        - element_type

        Returns a new dictionary.
        """

        if not isinstance(element, dict):
            raise TypeError(
                "Document element must be a dictionary."
            )

        cleaned_element = element.copy()

        text = cleaned_element.get(
            "text",
            ""
        )

        if text is None:
            text = ""

        cleaned_element["text"] = (
            TextCleaner.clean(text)
        )

        cleaned_element["character_count"] = len(
            cleaned_element["text"]
        )

        return cleaned_element

    # =====================================
    # CLEAN DOCUMENT ELEMENTS
    # =====================================

    @staticmethod
    def clean_elements(
        elements: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """
        Clean extracted PDF, DOCX, or OCR elements.

        Empty elements are excluded.

        Original input dictionaries are not modified.
        """

        if not isinstance(elements, list):
            raise TypeError(
                "Elements must be provided as a list."
            )

        cleaned_elements = []

        for element in elements:

            cleaned_element = (
                TextCleaner.clean_element(
                    element
                )
            )

            if not cleaned_element["text"]:
                continue

            cleaned_elements.append(
                cleaned_element
            )

        return cleaned_elements

    # =====================================
    # CLEAN PDF PAGES
    # =====================================

    @staticmethod
    def clean_pages(
        pages: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """
        Clean page-level extraction output.

        Unlike clean_elements(), this method
        preserves empty pages to maintain
        page-number alignment.
        """

        if not isinstance(pages, list):
            raise TypeError(
                "Pages must be provided as a list."
            )

        return [
            TextCleaner.clean_element(page)
            for page in pages
        ]

    # =====================================
    # CLEANING SUMMARY
    # =====================================

    @staticmethod
    def get_cleaning_summary(
        original_text: str,
        cleaned_text: str
    ) -> dict:
        """
        Generate cleaning statistics.
        """

        original_length = len(
            original_text
        )

        cleaned_length = len(
            cleaned_text
        )

        removed_characters = max(
            0,
            original_length - cleaned_length
        )

        reduction_percentage = (
            removed_characters / original_length * 100
            if original_length > 0
            else 0.0
        )

        return {
            "original_characters": original_length,
            "cleaned_characters": cleaned_length,
            "removed_characters": removed_characters,
            "reduction_percentage": round(
                reduction_percentage,
                2
            )
        }