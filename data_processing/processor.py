# data_processing/processor.py

"""
Master Document data_processing Processor.

AI Patient Digital Twin Platform
Sprint 2 - Document Intelligence

Responsibilities:
1. Validate input documents
2. Detect document formats
3. Extract PDF/DOCX/image text
4. Apply OCR when required
5. Clean extracted text
6. Extract structural metadata
7. Generate semantic chunks
8. Apply sliding window overlap
9. Save structured JSON output

Supported formats:
- PDF
- DOCX
- PNG
- JPG
- JPEG
- TIFF
- BMP
"""

import hashlib
import json
import logging

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from data_processing.pdf_loader import PDFLoader
from data_processing.docx_loader import DOCXLoader
from data_processing.cleaner import TextCleaner
from data_processing.ocr_loader import OCRLoader

from data_processing.metadata_extractor import (
    MetadataExtractor
)

from data_processing.chunker import (
    DocumentChunker
)


logger = logging.getLogger(__name__)


class DocumentProcessor:
    """
    Coordinates the complete document data_processing pipeline.

    Supports:
    - PDF extraction
    - DOCX extraction
    - OCR extraction
    - Cleaning
    - Metadata extraction
    - Semantic chunking
    - Sliding window chunking
    - JSON generation
    """

    SUPPORTED_FORMATS = {
        ".pdf",
        ".docx",
        ".png",
        ".jpg",
        ".jpeg",
        ".tif",
        ".tiff",
        ".bmp"
    }

    DEFAULT_CHUNK_SIZE = 1000

    DEFAULT_OVERLAP = 200

    DEFAULT_OUTPUT_DIR = (
        Path(__file__).resolve().parent.parent
        / "data"
        / "processed"
    )

    # =====================================
    # VALIDATE DOCUMENT
    # =====================================

    @staticmethod
    def validate_document(file_path):
        """
        Validate the input document.

        Returns:
            pathlib.Path
        """

        path = Path(file_path).resolve()

        if not path.exists():

            raise FileNotFoundError(
                f"Document not found: {path.name}"
            )

        if not path.is_file():

            raise ValueError(
                "Provided path is not a file."
            )

        if path.suffix.lower() not in (
            DocumentProcessor.SUPPORTED_FORMATS
        ):

            raise ValueError(
                "Unsupported document format."
            )

        if path.stat().st_size == 0:

            raise ValueError(
                "Document is empty."
            )

        return path

    # =====================================
    # DETECT DOCUMENT FORMAT
    # =====================================

    @staticmethod
    def detect_format(file_path):
        """
        Identify the document format.
        """

        path = DocumentProcessor.validate_document(
            file_path
        )

        extension = path.suffix.lower()

        if extension == ".pdf":
            return "PDF"

        if extension == ".docx":
            return "DOCX"

        return "IMAGE"

    # =====================================
    # GENERATE DOCUMENT FINGERPRINT
    # =====================================

    @staticmethod
    def generate_document_hash(file_path):
        """
        Generate SHA-256 fingerprint.

        Useful for:
        - Duplicate detection
        - Document version tracking
        - Processing traceability
        """

        sha256 = hashlib.sha256()

        with open(file_path, "rb") as file:

            while True:

                block = file.read(
                    1024 * 1024
                )

                if not block:
                    break

                sha256.update(block)

        return sha256.hexdigest()

    # =====================================
    # EXTRACT PDF
    # =====================================

    @classmethod
    def process_pdf(cls, file_path):
        """
        Process normal PDFs, scanned PDFs,
        and PDFs containing embedded images.
        """

        try:

            print("\nStarting PDF extraction...")

            pages = OCRLoader.extract_pdf(
                file_path,
                only_scanned_pages=True
            )

            extracted_pages = []

            for page in pages:

                text = page.get("text", "").strip()

                extracted_pages.append({
                    "document_name": page["document_name"],
                    "page": page["page"],
                    "text": text,
                    "requires_ocr": page.get(
                        "requires_ocr", False
                    ),
                    "ocr_performed": page.get(
                        "ocr_performed", False
                    ),
                    "character_count": len(text)
                })
                if page.get("headings"):
                    extracted_pages[-1]["headings"] = page["headings"]

                print(
                    f"Page {page['page']}: "
                    f"{len(text)} characters extracted"
                )

            print("\nPDF extraction completed.")

            return extracted_pages

        except Exception:
            logger.exception(
                "PDF extraction failed: %s",
                file_path
            )
            raise

    # =====================================
    # EXTRACT DOCX
    # =====================================

    @staticmethod
    def process_docx(file_path):
        """
        Extract structured Word elements.

        Preserves:
        - Headings
        - Paragraphs
        - Tables
        - Chapter hierarchy
        """

        return DOCXLoader.extract_text(
            file_path
        )

    # =====================================
    # EXTRACT IMAGE
    # =====================================

    @staticmethod
    def process_image(file_path):
        """
        Extract text from images using EasyOCR.
        """

        from data_processing.ocr_loader import (
            OCRLoader
        )

        return OCRLoader.extract_image(
            file_path
        )

    # =====================================
    # EXTRACT DOCUMENT CONTENT
    # =====================================

    @staticmethod
    def extract_document(file_path):
        """
        Route document to the appropriate loader.

        Returns:
            (document_type, extracted_elements)
        """

        document_type = (
            DocumentProcessor.detect_format(
                file_path
            )
        )

        if document_type == "PDF":

            elements = (
                DocumentProcessor.process_pdf(
                    file_path
                )
            )

        elif document_type == "DOCX":

            elements = (
                DocumentProcessor.process_docx(
                    file_path
                )
            )

        elif document_type == "IMAGE":

            elements = (
                DocumentProcessor.process_image(
                    file_path
                )
            )

        else:

            raise ValueError(
                "Unsupported document format."
            )

        return document_type, elements

    # =====================================
    # CLEAN EXTRACTED CONTENT
    # =====================================

    @staticmethod
    def clean_document(
        document_type,
        elements
    ):
        """
        Clean extracted document content.

        Preserve original metadata.
        """

        if document_type == "DOCX":

            return TextCleaner.clean_elements(
                elements
            )

        return TextCleaner.clean_pages(
            elements
        )

    # =====================================
    # EXTRACT METADATA
    # =====================================

    @staticmethod
    def extract_metadata(
        document_type,
        elements
    ):
        """
        Generate structured metadata.

        PDF/IMAGE:
            Split pages into structured elements.

        DOCX:
            Preserve existing heading hierarchy.
        """

        if document_type == "DOCX":

            return (
                MetadataExtractor
                .extract_from_elements(
                    elements
                )
            )

        return (
            MetadataExtractor
            .extract_from_pages(
                elements
            )
        )

    # =====================================
    # GENERATE CHUNKS
    # =====================================

    @staticmethod
    def generate_chunks(
        elements,
        chunk_size=1000,
        overlap=200
    ):
        """
        Generate semantic chunks with overlap.
        """

        return DocumentChunker.create_chunks(
            elements=elements,
            chunk_size=chunk_size,
            overlap=overlap
        )

    # =====================================
    # GET DOCUMENT METADATA
    # =====================================

    @staticmethod
    def get_document_metadata(
        file_path,
        document_type
    ):
        """
        Extract available document metadata.
        """

        if document_type == "PDF":

            return (
                PDFLoader.get_document_metadata(
                    file_path
                )
            )

        if document_type == "DOCX":

            return (
                DOCXLoader.get_document_metadata(
                    file_path
                )
            )

        return {
            "document_name": Path(
                file_path
            ).name,
            "file_type": "IMAGE",
            "page_count": 1
        }

    # =====================================
    # CREATE PROCESSING SUMMARY
    # =====================================

    @staticmethod
    def create_summary(
        document_type,
        extracted_elements,
        cleaned_elements,
        structured_elements,
        chunks
    ):
        """
        Generate processing statistics.
        """

        chunk_summary = (
            DocumentChunker.get_chunking_summary(
                chunks
            )
        )

        ocr_pages = sum(
            1
            for element in extracted_elements
            if element.get(
                "ocr_performed",
                False
            )
        )

        return {
            "document_type": document_type,
            "extracted_elements": len(
                extracted_elements
            ),
            "cleaned_elements": len(
                cleaned_elements
            ),
            "structured_elements": len(
                structured_elements
            ),
            "total_chunks": chunk_summary[
                "total_chunks"
            ],
            "average_chunk_size": chunk_summary[
                "average_chunk_size"
            ],
            "total_chunk_characters": chunk_summary[
                "total_characters"
            ],
            "ocr_pages": ocr_pages
        }

    # =====================================
    # SAVE PROCESSED OUTPUT
    # =====================================

    @staticmethod
    def save_output(
        result,
        output_path
    ):
        """
        Save processed document data as JSON.

        Uses UTF-8 encoding.
        """

        path = Path(output_path)

        path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        # Write to a temporary file first.
        # Replace the destination only after
        # JSON serialization succeeds.

        temporary_path = path.with_name(
            path.name + ".tmp"
        )

        try:

            with temporary_path.open(
                "w",
                encoding="utf-8"
            ) as file:

                json.dump(
                    result,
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

        return str(
            path.resolve()
        )

    # =====================================
    # MAIN PROCESSING PIPELINE
    # =====================================

    @classmethod
    def process(
        cls,
        file_path,
        chunk_size=1000,
        overlap=200,
        output_dir=None,
        save_json=True
    ):
        """
        Execute the complete data_processing pipeline.

        Steps:
        1. Validate document
        2. Detect format
        3. Extract text
        4. Apply OCR when necessary
        5. Clean text
        6. Extract metadata
        7. Generate semantic chunks
        8. Apply sliding overlap
        9. Save JSON output

        Returns:
            Dictionary containing processing
            metadata, chunks, and statistics.
        """

        DocumentChunker.validate_config(
            chunk_size,
            overlap
        )

        path = cls.validate_document(
            file_path
        )

        logger.info(
            "Starting document data_processing."
        )

        # ---------------------------------
        # STEP 1: Document fingerprint
        # ---------------------------------

        document_hash = (
            cls.generate_document_hash(
                path
            )
        )

        # ---------------------------------
        # STEP 2: Extract document
        # ---------------------------------

        document_type, extracted_elements = (
            cls.extract_document(
                path
            )
        )

        # ---------------------------------
        # STEP 3: Clean text
        # ---------------------------------

        cleaned_elements = (
            cls.clean_document(
                document_type,
                extracted_elements
            )
        )

        # ---------------------------------
        # STEP 4: Extract metadata
        # ---------------------------------

        structured_elements = (
            cls.extract_metadata(
                document_type,
                cleaned_elements
            )
        )

        # ---------------------------------
        # STEP 5: Generate chunks
        # ---------------------------------

        chunks = (
            cls.generate_chunks(
                structured_elements,
                chunk_size,
                overlap
            )
        )

        # ---------------------------------
        # STEP 6: Validate extraction
        # ---------------------------------

        if not chunks:

            raise ValueError(
                "No extractable text was found "
                "in the document."
            )

        # ---------------------------------
        # STEP 7: Document metadata
        # ---------------------------------

        document_metadata = (
            cls.get_document_metadata(
                path,
                document_type
            )
        )

        # ---------------------------------
        # STEP 8: Processing statistics
        # ---------------------------------

        summary = cls.create_summary(
            document_type,
            extracted_elements,
            cleaned_elements,
            structured_elements,
            chunks
        )

        # ---------------------------------
        # STEP 9: Final result
        # ---------------------------------

        result = {
            "document_id": document_hash,
            "document_name": path.name,
            "document_type": document_type,
            "processed_at": (
                datetime.now(
                    timezone.utc
                ).isoformat()
            ),
            "processing_status": "SUCCESS",
            "chunking_strategy": (
                "STRUCTURAL_SEMANTIC_"
                "SLIDING_WINDOW"
            ),
            "chunk_size": chunk_size,
            "overlap": overlap,
            "document_metadata": document_metadata,
            "summary": summary,
            "chunks": chunks
        }

        # ---------------------------------
        # STEP 10: Save JSON
        # ---------------------------------

        if save_json:

            destination = (
                Path(output_dir)
                if output_dir is not None
                else cls.DEFAULT_OUTPUT_DIR
            )

            # Include the document hash to
            # distinguish same-named files.

            # Use one stable JSON filename
            # inside the document-specific directory.

            if output_dir is not None:

                output_filename = "chunks.json"

            else:

                # Preserve unique filenames when
                # processing documents independently.

                output_filename = (
                    f"{path.stem}_"
                    f"{document_hash[:12]}_"
                    f"{chunk_size}_{overlap}"
                    "_chunks.json"
                )

            output_path = (
                destination / output_filename
            )

            saved_path = cls.save_output(
                result,
                output_path
            )

            result["output_path"] = saved_path

        else:

            result["output_path"] = None

        logger.info(
            "Document data_processing completed."
        )

        return result

    # =====================================
    # PROCESS MULTIPLE DOCUMENTS
    # =====================================

    @classmethod
    def process_directory(
        cls,
        input_directory,
        chunk_size=1000,
        overlap=200,
        output_dir=None
    ):
        """
        Process supported documents in a directory.

        Individual failures are recorded without
        stopping the remaining documents.

        Returns:
            Processing summary for each file.
        """

        directory = Path(
            input_directory
        )

        if not directory.is_dir():

            raise NotADirectoryError(
                "Input directory does not exist."
            )

        results = []

        for path in sorted(
            directory.iterdir()
        ):

            if not path.is_file():
                continue

            if path.suffix.lower() not in (
                cls.SUPPORTED_FORMATS
            ):
                continue

            try:

                result = cls.process(
                    file_path=path,
                    chunk_size=chunk_size,
                    overlap=overlap,
                    # One folder per file, or each result would
                    # overwrite the previous "chunks.json".
                    output_dir=(
                        Path(output_dir) / path.name.replace(".", "_")
                        if output_dir is not None else None
                    )
                )

                results.append({
                    "document_name": path.name,
                    "status": "SUCCESS",
                    "total_chunks": len(
                        result["chunks"]
                    ),
                    "output_path": result[
                        "output_path"
                    ]
                })

            except Exception:

                logger.exception(
                    "Document processing failed."
                )

                results.append({
                    "document_name": path.name,
                    "status": "FAILED",
                    "total_chunks": 0,
                    "output_path": None
                })

        return results