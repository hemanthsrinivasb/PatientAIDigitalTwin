"""
PDF Document Extraction Service.

AI Patient Digital Twin Platform

Responsibilities:
- Validate PDF files
- Extract searchable text using PyMuPDF
- Identify pages requiring OCR
- Avoid unnecessary EasyOCR initialization
- Preserve page-level metadata
- Support searchable, scanned, and mixed PDFs

EasyOCR is not initialized in this module.
"""

from collections import Counter
from pathlib import Path

import pymupdf as fitz


class PDFLoader:

    # Minimum amount of selectable text
    # used when evaluating image-heavy pages.

    MIN_TEXT_LENGTH = 20

    # Minimum fraction of page area covered
    # by raster images before considering OCR.

    MIN_IMAGE_COVERAGE = 0.50

    # =====================================
    # VALIDATE PDF
    # =====================================

    @staticmethod
    def validate_pdf(file_path):

        path = Path(file_path).expanduser().resolve()

        if not path.is_file():
            raise FileNotFoundError(
                f"PDF file not found: {path}"
            )

        if path.suffix.lower() != ".pdf":
            raise ValueError(
                "Invalid document format. Expected PDF."
            )

        return path

    # =====================================
    # DETECT IMAGE COVERAGE
    # =====================================

    @staticmethod
    def get_image_coverage(page):
        """
        Estimate the proportion of the PDF page
        occupied by raster images.

        This is a heuristic for scanned pages.
        """

        page_area = page.rect.get_area()

        if page_area <= 0:
            return 0.0

        image_rectangles = []

        for image_info in page.get_image_info():

            bbox = image_info.get("bbox")

            if not bbox:
                continue

            image_rect = fitz.Rect(bbox)

            visible_rect = (
                image_rect & page.rect
            )

            if visible_rect.is_empty:
                continue

            image_rectangles.append(
                visible_rect
            )

        if not image_rectangles:
            return 0.0

        # Sum image areas as an estimate.
        # Overlapping images can cause double
        # counting, so cap coverage at 1.0.

        image_area = sum(
            rect.get_area()
            for rect in image_rectangles
        )

        return min(
            image_area / page_area,
            1.0
        )

    # =====================================
    # DETERMINE WHETHER OCR IS REQUIRED
    # =====================================

    @classmethod
    def page_requires_ocr(
        cls,
        extracted_text,
        image_coverage
    ):
        """
        Decide whether a page requires OCR.

        Rules:
        1. Sufficient selectable text:
           No OCR.

        2. No selectable text and substantial
           raster image coverage:
           OCR required.

        3. Short selectable text with substantial
           raster image coverage:
           OCR candidate.

        4. Blank pages:
           No OCR.
        """

        text = extracted_text.strip()

        character_count = len(text)

        if character_count >= cls.MIN_TEXT_LENGTH:
            return False

        if image_coverage >= cls.MIN_IMAGE_COVERAGE:
            return True

        return False

    # =====================================
    # DETECT HEADINGS FROM THE FONT
    # =====================================

    @staticmethod
    def find_headings(pages_lines):
        """
        pages_lines: per page, [(text, size, bold)].
        Returns per page {line text: level}. A heading is short and clearly
        larger (or bold) compared with the body text. The first one in the
        document is its title (level 1), the others are sections (level 2).
        """
        sizes = Counter()
        for lines in pages_lines:
            for text, size, _ in lines:
                sizes[size] += len(text)
        if not sizes:
            return [{} for _ in pages_lines]
        body = sizes.most_common(1)[0][0]

        found, titled = [], False
        for lines in pages_lines:
            headings = {}
            for text, size, bold in lines:
                if (len(text) > 80 or text.endswith((".", ",", ";", ":"))
                        or not any(c.isalpha() for c in text)):
                    continue
                if size >= body + 1.5 or (bold and size >= body and ":" not in text):
                    headings[text] = 2 if titled else 1
                    titled = True
            found.append(headings)
        return found

    @staticmethod
    def get_lines(page):
        """[(text, font size, bold)] for each line of a page."""
        lines = []
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                spans = [s for s in line["spans"] if s["text"].strip()]
                if not spans:
                    continue
                text = " ".join("".join(s["text"] for s in line["spans"]).split())
                lines.append((
                    text,
                    round(max(s["size"] for s in spans), 1),
                    all(s["flags"] & 16 for s in spans)))
        return lines

    # =====================================
    # EXTRACT TEXT
    # =====================================

    @classmethod
    def extract_text(cls, file_path):
        """
        Extract selectable text from PDF pages.

        Returns:
            List of page dictionaries.

        Does not execute OCR.
        """

        path = cls.validate_pdf(
            file_path
        )

        pages = []

        with fitz.open(str(path)) as document:

            if document.needs_pass:
                raise ValueError(
                    "Password-protected PDFs "
                    "are not supported."
                )

            for page_index, page in enumerate(
                document
            ):

                extracted_text = page.get_text(
                    "text",
                    sort=True
                ).strip()

                image_coverage = (
                    cls.get_image_coverage(page)
                )

                requires_ocr = (
                    cls.page_requires_ocr(
                        extracted_text,
                        image_coverage
                    )
                )

                page_data = {
                    "document_name": path.name,
                    "page": page_index + 1,
                    "text": extracted_text,
                    "requires_ocr": requires_ocr,
                    "character_count": len(
                        extracted_text
                    ),
                    "image_coverage": round(
                        image_coverage,
                        4
                    ),
                    "ocr_performed": False
                }

                pages.append(page_data)

            headings = cls.find_headings(
                [cls.get_lines(page) for page in document])
            for page_data, found in zip(pages, headings):
                page_data["headings"] = found

        return pages

    # =====================================
    # GET PDF METADATA
    # =====================================

    @staticmethod
    def get_document_metadata(file_path):

        path = PDFLoader.validate_pdf(
            file_path
        )

        with fitz.open(str(path)) as document:

            if document.needs_pass:
                raise ValueError(
                    "Password-protected PDFs "
                    "are not supported."
                )

            metadata = document.metadata or {}

            return {
                "document_name": path.name,
                "file_type": "PDF",
                "page_count": len(document),
                "title": metadata.get("title", ""),
                "author": metadata.get("author", ""),
                "subject": metadata.get("subject", ""),
                "creation_date": metadata.get(
                    "creationDate", ""
                )
            }

    # =====================================
    # DETECT SCANNED PDF
    # =====================================

    @classmethod
    def is_scanned_pdf(cls, file_path):
        """
        Return True if at least one page
        is identified as an OCR candidate.
        """

        pages = cls.extract_text(
            file_path
        )

        return any(
            page["requires_ocr"]
            for page in pages
        )

    # =====================================
    # GET OCR PAGE NUMBERS
    # =====================================

    @classmethod
    def get_ocr_pages(cls, file_path):
        """
        Return page numbers requiring OCR.
        """

        pages = cls.extract_text(
            file_path
        )

        return [
            page["page"]
            for page in pages
            if page["requires_ocr"]
        ]

    # =====================================
    # DOCUMENT EXTRACTION SUMMARY
    # =====================================

    @classmethod
    def get_extraction_summary(cls, file_path):

        pages = cls.extract_text(
            file_path
        )

        total_pages = len(pages)

        ocr_pages = sum(
            1
            for page in pages
            if page["requires_ocr"]
        )

        text_pages = sum(
            1
            for page in pages
            if (
                page["text"].strip()
                and not page["requires_ocr"]
            )
        )

        total_characters = sum(
            page["character_count"]
            for page in pages
        )

        return {
            "document_name": Path(file_path).name,
            "total_pages": total_pages,
            "text_pages": text_pages,
            "ocr_candidate_pages": ocr_pages,
            "total_characters": total_characters,
            "ocr_required": ocr_pages > 0
        }


# =====================================
# STANDALONE TEST
# =====================================

def main():

    print("\n" + "=" * 70)
    print("PDF EXTRACTION AND OCR DETECTION")
    print("=" * 70)

    file_path = input(
        "\nEnter PDF File Path: "
    ).strip().strip('"')

    try:

        pages = PDFLoader.extract_text(
            file_path
        )

        for page in pages:

            print("\n" + "-" * 70)

            print(
                f"Page Number     : {page['page']}"
            )

            print(
                f"Characters      : "
                f"{page['character_count']}"
            )

            print(
                f"Image Coverage  : "
                f"{page['image_coverage']:.2%}"
            )

            print(
                f"Requires OCR    : "
                f"{page['requires_ocr']}"
            )

        summary = (
            PDFLoader.get_extraction_summary(
                file_path
            )
        )

        print("\n" + "=" * 70)
        print("EXTRACTION SUMMARY")
        print("=" * 70)

        for key, value in summary.items():
            print(f"{key}: {value}")

    except Exception as error:

        print(
            f"\nPDF processing failed: "
            f"{type(error).__name__}: {error}"
        )


if __name__ == "__main__":
    main()