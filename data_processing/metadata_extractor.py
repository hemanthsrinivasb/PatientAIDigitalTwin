# data_processing/metadata_extractor.py

"""
Document Metadata Extraction Module.

AI Patient Digital Twin Platform - Sprint 2

Responsibilities:
- Identify chapters
- Identify sections
- Identify subsections
- Preserve page numbers
- Preserve document names
- Track document hierarchy
- Prepare structured elements for chunking

Supports:
- PDFLoader output
- DOCXLoader output
- OCRLoader output
- TextCleaner output
"""

import re
from pathlib import Path
from typing import Any


class MetadataExtractor:
    """
    Extracts structural metadata from document text.

    Uses:
    - Numbered heading patterns
    - DOCX heading styles
    - Existing document metadata
    - Page-level information
    """

    # =====================================
    # HEADING PATTERNS
    # =====================================

    NUMBERED_HEADING_PATTERN = re.compile(
        r"^(\d+(?:\.\d+)*)(?:\.)?\s+(.+)$"
    )

    CHAPTER_PATTERN = re.compile(
        r"^(?:chapter|part)\s+\d+"
        r"(?:\s*[:.\-]\s*|\s+)?"
        r".*$",
        re.IGNORECASE
    )

    # A numbered line is a heading only if the rest reads like a title, so
    # doses, dates and numbered medicine lists are not taken for chapters.
    NOT_A_TITLE = re.compile(
        r"\d|[.!?;:,]$|\b(?:mg|mcg|ml|g|tablets?|capsules?|daily|twice|weekly|"
        r"days?|weeks?|months?|january|february|march|april|may|june|july|"
        r"august|september|october|november|december)\b",
        re.IGNORECASE
    )

    @staticmethod
    def is_numbered_title(numbering, title):
        return (
            all(len(part) <= 2 for part in numbering.split("."))
            and title[:1].isupper()
            and len(title.split()) <= 8
            and not MetadataExtractor.NOT_A_TITLE.search(title)
        )

    # =====================================
    # DETECT HEADING
    # =====================================

    @staticmethod
    def detect_heading_level(
        text: str,
        heading_level: int | None = None
    ) -> int | None:
        """
        Detect heading hierarchy.

        Returns:
            1: Chapter
            2: Section
            3: Subsection
            None: Regular content

        DOCX heading styles take priority.
        """

        if not isinstance(text, str):
            return None

        text = text.strip()

        if not text:
            return None

        # Use Word heading styles first.
        if heading_level is not None:

            if isinstance(heading_level, int):

                if 1 <= heading_level <= 3:
                    return heading_level

            return None

        # Detect explicit chapter headings.
        if MetadataExtractor.CHAPTER_PATTERN.fullmatch(
            text
        ):
            return 1

        # Detect numbered headings.
        match = (
            MetadataExtractor.NUMBERED_HEADING_PATTERN
            .fullmatch(text)
        )

        if match:

            numbering = match.group(1)

            # Avoid treating long sentences as headings.
            if len(text) > 120:
                return None

            if not MetadataExtractor.is_numbered_title(
                numbering, match.group(2).strip()
            ):
                return None

            depth = len(
                numbering.split(".")
            )

            return min(depth, 3)

        return None

    # =====================================
    # EXTRACT HEADING TITLE
    # =====================================

    @staticmethod
    def extract_heading_title(
        text: str
    ) -> str:
        """
        Remove numbering from heading text.

        Example:
            1.2 Authentication

        Returns:
            Authentication
        """

        text = text.strip()

        match = (
            MetadataExtractor.NUMBERED_HEADING_PATTERN
            .fullmatch(text)
        )

        if match:
            return match.group(2).strip()

        return text

    # =====================================
    # CREATE METADATA
    # =====================================

    @staticmethod
    def create_metadata(
        document_name: str,
        chapter: str | None = None,
        section: str | None = None,
        subsection: str | None = None,
        page: int | None = None,
        element_type: str = "paragraph",
        heading_level: int | None = None
    ) -> dict[str, Any]:
        """
        Create standardized metadata.
        """

        return {
            "document_name": document_name,
            "chapter": chapter,
            "section": section,
            "subsection": subsection,
            "page": page,
            "element_type": element_type,
            "heading_level": heading_level
        }

    # =====================================
    # PROCESS STRUCTURED ELEMENTS
    # =====================================

    @staticmethod
    def extract_from_elements(
        elements: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """
        Extract metadata from structured elements.

        Preserves:
        - Document name
        - Page number
        - Element order
        - Chapter
        - Section
        - Subsection

        Supports PDF, DOCX, and OCR elements.
        """

        if not isinstance(elements, list):
            raise TypeError(
                "Elements must be a list."
            )

        processed_elements = []

        chapter = None
        section = None
        subsection = None

        element_counter = 0

        for element in elements:

            if not isinstance(element, dict):
                raise TypeError(
                    "Each element must be a dictionary."
                )

            text = element.get(
                "text",
                ""
            )

            if not isinstance(text, str):
                continue

            text = text.strip()

            if not text:
                continue

            document_name = element.get(
                "document_name",
                "unknown"
            )

            page = element.get(
                "page"
            )

            existing_heading_level = element.get(
                "heading_level"
            )

            element_type = element.get(
                "element_type",
                "paragraph"
            )

            # ---------------------------------
            # Preserve DOCX hierarchy
            # ---------------------------------

            if element.get("chapter"):
                chapter = element["chapter"]

            if element.get("section"):
                section = element["section"]

            if element.get("subsection"):
                subsection = element["subsection"]

            # ---------------------------------
            # Detect headings
            # ---------------------------------

            detected_level = (
                MetadataExtractor.detect_heading_level(
                    text,
                    existing_heading_level
                )
            )

            if detected_level == 1:

                chapter = (
                    MetadataExtractor
                    .extract_heading_title(text)
                )

                section = None
                subsection = None

                element_type = "heading"

            elif detected_level == 2:

                section = (
                    MetadataExtractor
                    .extract_heading_title(text)
                )

                subsection = None

                element_type = "heading"

            elif detected_level == 3:

                subsection = (
                    MetadataExtractor
                    .extract_heading_title(text)
                )

                element_type = "heading"

            element_counter += 1

            metadata = (
                MetadataExtractor.create_metadata(
                    document_name=document_name,
                    chapter=chapter,
                    section=section,
                    subsection=subsection,
                    page=page,
                    element_type=element_type,
                    heading_level=detected_level
                )
            )

            processed_element = {
                "element_id": element_counter,
                "text": text,
                **metadata
            }

            # Preserve useful existing fields.
            for key in (
                "rows",
                "ocr_performed",
                "ocr_confidence",
                "requires_ocr",
                "text_blocks"
            ):

                if key in element:
                    processed_element[key] = element[key]

            processed_elements.append(
                processed_element
            )

        return processed_elements

    # =====================================
    # PROCESS PAGE-LEVEL TEXT
    # =====================================

    @staticmethod
    def extract_from_pages(
        pages: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """
        Process PDF or OCR page output.

        Splits page text into lines so that
        numbered headings can be detected.

        Page numbers are preserved.
        """

        if not isinstance(pages, list):
            raise TypeError(
                "Pages must be a list."
            )

        elements = []

        for page in pages:

            text = page.get(
                "text",
                ""
            )

            if not isinstance(text, str):
                continue

            lines = text.splitlines()

            # Heading lines recognised from the font, with their level.
            headings = page.get("headings") or {}

            for line in lines:

                line = line.strip()

                if not line:
                    continue

                elements.append({
                    "document_name": page.get(
                        "document_name",
                        "unknown"
                    ),
                    "page": page.get("page"),
                    "text": line,
                    "element_type": "paragraph",
                    "heading_level": headings.get(" ".join(line.split())),
                    "ocr_performed": page.get(
                        "ocr_performed",
                        False
                    ),
                    "ocr_confidence": page.get(
                        "ocr_confidence"
                    )
                })

        return (
            MetadataExtractor.extract_from_elements(
                elements
            )
        )

    # =====================================
    # PROCESS RAW TEXT
    # =====================================

    @staticmethod
    def extract_from_text(
        text: str,
        document_name: str,
        page: int | None = None
    ) -> list[dict[str, Any]]:
        """
        Extract metadata from raw text.

        Useful for testing and documents
        without structured loader output.
        """

        if not isinstance(text, str):
            raise TypeError(
                "Text must be a string."
            )

        lines = text.splitlines()

        elements = []

        for line in lines:

            line = line.strip()

            if not line:
                continue

            elements.append({
                "document_name": document_name,
                "page": page,
                "text": line,
                "element_type": "paragraph",
                "heading_level": None
            })

        return (
            MetadataExtractor.extract_from_elements(
                elements
            )
        )

    # =====================================
    # METADATA SUMMARY
    # =====================================

    @staticmethod
    def get_metadata_summary(
        elements: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """
        Generate metadata extraction statistics.
        """

        chapters = set()
        sections = set()
        subsections = set()
        pages = set()

        heading_count = 0

        for element in elements:

            if element.get("chapter"):
                chapters.add(
                    element["chapter"]
                )

            if element.get("section"):
                sections.add(
                    element["section"]
                )

            if element.get("subsection"):
                subsections.add(
                    element["subsection"]
                )

            if element.get("page") is not None:
                pages.add(
                    element["page"]
                )

            if element.get(
                "element_type"
            ) == "heading":

                heading_count += 1

        return {
            "total_elements": len(elements),
            "total_headings": heading_count,
            "total_chapters": len(chapters),
            "total_sections": len(sections),
            "total_subsections": len(subsections),
            "pages_processed": len(pages)
        }