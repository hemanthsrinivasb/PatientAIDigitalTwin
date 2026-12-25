# data_processing/ocr_loader.py

"""
OCR Loader - AI Patient Digital Twin Platform

Sprint 2: Document data_processing

Features:
- EasyOCR integration
- Local OCR model loading
- No automatic model downloads
- Image OCR
- Scanned PDF OCR
- Page-level metadata
- Compatibility with DocumentProcessor

Supported formats:
PNG, JPG, JPEG, TIFF, BMP, PDF
"""

import logging
import shutil

from pathlib import Path
from io import BytesIO

import pymupdf as fitz
import easyocr
import numpy as np
import cv2


from PIL import Image

from data_processing.pdf_loader import PDFLoader


logger = logging.getLogger(__name__)


class OCRLoader:
    """
    OCR extraction service for images
    and scanned PDF documents.
    """

    PROJECT_ROOT = Path(__file__).resolve().parent.parent

    MODEL_PATH = PROJECT_ROOT / "model_ocr"

    REQUIRED_MODELS = [
        "craft_mlt_25k.pth",
        "english_g2.pth"
    ]

    _reader = None

    # =====================================
    # PREPARE LOCAL MODELS
    # =====================================

    @classmethod
    def prepare_models(cls):
        """
        Locate OCR models stored locally.

        No internet downloads are performed.
        """

        cls.MODEL_PATH.mkdir(
            parents=True,
            exist_ok=True
        )

        for model_name in cls.REQUIRED_MODELS:

            destination = cls.MODEL_PATH / model_name

            if destination.is_file():
                logger.info(
                    "OCR model found: %s",
                    model_name
                )
                continue

            matches = [
                path
                for path in cls.MODEL_PATH.rglob(model_name)
                if path.is_file()
            ]

            if not matches:
                raise FileNotFoundError(
                    f"OCR model not found: {model_name}\n"
                    f"Expected directory: {cls.MODEL_PATH}\n"
                    "OCR cannot run without the "
                    "required local model files."
                )

            source = matches[0]

            shutil.copy2(
                source,
                destination
            )

            logger.info(
                "OCR model copied: %s",
                model_name
            )

        # =====================================
    # IMAGE PREPROCESSING
    # =====================================

    @staticmethod
    def preprocess_image(image_array):
        """
        Improve OCR accuracy for scanned
        medical documents.

        Steps:
        1. Convert to grayscale
        2. Upscale
        3. Remove noise
        4. Improve contrast
        5. Apply adaptive thresholding
        """

        if image_array is None:
            raise ValueError(
                "Invalid image supplied."
            )

        if len(image_array.shape) == 3:

            gray = cv2.cvtColor(
                image_array,
                cv2.COLOR_RGB2GRAY
            )

        else:
            gray = image_array

        # Upscale small text

        scaled = cv2.resize(
            gray,
            None,
            fx=2.0,
            fy=2.0,
            interpolation=cv2.INTER_CUBIC
        )

        # Noise reduction

        denoised = cv2.fastNlMeansDenoising(
            scaled,
            None,
            h=10
        )

        # Improve local contrast

        clahe = cv2.createCLAHE(
            clipLimit=2.0,
            tileGridSize=(8, 8)
        )

        enhanced = clahe.apply(
            denoised
        )

        # Adaptive thresholding

        processed = cv2.adaptiveThreshold(
            enhanced,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            31,
            10
        )

        return processed
    # =====================================
    # INITIALIZE OCR ENGINE
    # =====================================

    @classmethod
    def get_reader(cls):
        """
        Initialize EasyOCR only once.

        Uses CPU and locally stored models.
        """

        if cls._reader is not None:
            return cls._reader

        cls.prepare_models()

        print("\nInitializing EasyOCR engine...")

        cls._reader = easyocr.Reader(
            ["en"],
            gpu=False,
            model_storage_directory=str(cls.MODEL_PATH),
            download_enabled=False,
            quantize=False
        )

        print("EasyOCR initialized successfully.")

        return cls._reader

    # =====================================
    # EXTRACT TEXT FROM NUMPY ARRAY
    # =====================================

    @classmethod
    def extract_from_array(cls, image_array):
        """
        Extract text from a preprocessed image.

        Uses EasyOCR with improved settings.
        """

        if image_array is None:
            raise ValueError(
                "Image array cannot be None."
            )

        reader = cls.get_reader()

        processed_image = cls.preprocess_image(
            image_array
        )

        results = reader.readtext(
            processed_image,
            detail=1,
            paragraph=False,
            decoder="beamsearch",
            beamWidth=5,
            contrast_ths=0.1,
            adjust_contrast=0.7,
            text_threshold=0.5,
            low_text=0.3,
            link_threshold=0.3,
            canvas_size=2560,
            mag_ratio=1.5
        )

        extracted_lines = []

        for result in results:

            bounding_box, text, confidence = result

            if confidence >= 0.25 and text.strip():

                extracted_lines.append(
                    text.strip()
                )

        return "\n".join(
            extracted_lines
        )
    # =====================================
    # EXTRACT TEXT FROM IMAGE
    # =====================================

    @classmethod
    def extract_image(cls, file_path):
        """
        Extract text from an image document.

        Returns page-compatible data:

        [
            {
                "page": 1,
                "text": "...",
                "ocr_performed": True
            }
        ]
        """

        path = Path(file_path).expanduser().resolve()

        if not path.is_file():
            raise FileNotFoundError(
                f"Image not found: {path}"
            )

        allowed_extensions = {
            ".png",
            ".jpg",
            ".jpeg",
            ".tif",
            ".tiff",
            ".bmp"
        }

        if path.suffix.lower() not in allowed_extensions:
            raise ValueError(
                "Unsupported image format."
            )

        with Image.open(path) as image:
            image = image.convert("RGB")
            image_array = np.array(image)

        extracted_text = cls.extract_from_array(
            image_array
        )

        return [
            {
                "document_name": path.name,
                "page": 1,
                "text": extracted_text,
                "requires_ocr": False,
                "ocr_performed": True,
                "character_count": len(extracted_text)
            }
        ]

    # =====================================
    # EXTRACT TEXT FROM SCANNED PDF
    # =====================================

    @classmethod
    def extract_pdf(
        cls,
        file_path,
        only_scanned_pages=True
    ):
        """
        Extract text from PDF pages.

        Searchable pages:
            Use PyMuPDF text extraction.

        Scanned pages:
            Convert to image and apply OCR.

        Returns page-level dictionaries.
        """

        path = Path(file_path).expanduser().resolve()

        if not path.is_file():
            raise FileNotFoundError(
                f"PDF not found: {path}"
            )

        if path.suffix.lower() != ".pdf":
            raise ValueError(
                "Expected a PDF document."
            )

        pages = []

        with fitz.open(str(path)) as document:

            if document.needs_pass:
                raise ValueError(
                    "Password-protected PDFs "
                    "are not supported."
                )

            for page_index, page in enumerate(document):

                page_number = page_index + 1

                extracted_text = page.get_text(
                    "text",
                    sort=True
                ).strip()

                # A page containing extractable text
                # does not need OCR.

                if only_scanned_pages and extracted_text:

                    pages.append({
                        "document_name": path.name,
                        "page": page_number,
                        "text": extracted_text,
                        "requires_ocr": False,
                        "ocr_performed": False,
                        "character_count": len(
                            extracted_text
                        )
                    })

                    continue

                # Empty text may indicate a scanned page.

                pixmap = page.get_pixmap(
                    dpi=200,
                    alpha=False
                )

                image_bytes = pixmap.tobytes("png")

                with Image.open(
                    BytesIO(image_bytes)
                ) as image:

                    image = image.convert("RGB")
                    image_array = np.array(image)

                ocr_text = cls.extract_from_array(
                    image_array
                )

                pages.append({
                    "document_name": path.name,
                    "page": page_number,
                    "text": ocr_text,
                    "requires_ocr": False,
                    "ocr_performed": True,
                    "character_count": len(ocr_text)
                })

            # Headings of the searchable pages, recognised from the font.
            headings = PDFLoader.find_headings(
                [PDFLoader.get_lines(page) for page in document])
            for page_data, found in zip(pages, headings):
                page_data["headings"] = found

        return pages


# =====================================
# STANDALONE TEST
# =====================================

def main():

    print("\nOCR LOADER TEST")
    print("=" * 60)

    file_path = input(
        "Enter Image/PDF Path: "
    ).strip().strip('"')

    path = Path(file_path)

    try:

        if path.suffix.lower() == ".pdf":

            pages = OCRLoader.extract_pdf(
                path
            )

        else:

            pages = OCRLoader.extract_image(
                path
            )

        for page in pages:

            print("\n" + "-" * 60)

            print(
                f"Page: {page['page']}"
            )

            print(
                f"OCR Performed: "
                f"{page['ocr_performed']}"
            )

            print("\nExtracted Text:")

            print(
                page["text"][:1000]
            )

    except Exception as error:

        print(
            f"\nOCR Error: "
            f"{type(error).__name__}: {error}"
        )


if __name__ == "__main__":
    main()