# tests/test_ocr_loader.py

"""
OCR Loader Unit Tests
AI Patient Digital Twin Platform - Sprint 2

Tests:
- EasyOCR initialization
- OCR reader reuse
- Image extraction
- PDF OCR extraction
- OCR confidence
- Bounding boxes
- File validation
- Automatic routing
- Error handling

Uses mocked OCR predictions.

No actual patient data required.
"""

from unittest.mock import MagicMock, patch

import numpy as np
import pymupdf
import pytest

from PIL import Image

from data_processing.ocr_loader import OCRLoader


# =====================================
# FIXTURE: MOCK OCR RESULTS
# =====================================

@pytest.fixture
def mock_ocr_results():
    """
    Simulate EasyOCR detection results.
    """

    return [
        (
            [
                [10, 10],
                [200, 10],
                [200, 40],
                [10, 40]
            ],
            "Patient Name: Rahul Verma",
            0.98
        ),
        (
            [
                [10, 50],
                [250, 50],
                [250, 80],
                [10, 80]
            ],
            "Diagnosis: Diabetes",
            0.92
        )
    ]


# =====================================
# FIXTURE: MOCK OCR READER
# =====================================

@pytest.fixture
def mock_reader(mock_ocr_results):
    """
    Create a mock EasyOCR reader.
    """

    reader = MagicMock()

    reader.readtext.return_value = (
        mock_ocr_results
    )

    return reader


# =====================================
# FIXTURE: PNG IMAGE
# =====================================

@pytest.fixture
def sample_png(tmp_path):
    """
    Generate a synthetic PNG image.
    """

    file_path = tmp_path / "patient_report.png"

    image = Image.new(
        "RGB",
        (400, 200),
        color="white"
    )

    image.save(file_path)

    return file_path


# =====================================
# FIXTURE: JPG IMAGE
# =====================================

@pytest.fixture
def sample_jpg(tmp_path):
    """
    Generate a synthetic JPEG image.
    """

    file_path = tmp_path / "patient_report.jpg"

    image = Image.new(
        "RGB",
        (400, 200),
        color="white"
    )

    image.save(file_path)

    return file_path


# =====================================
# FIXTURE: SEARCHABLE PDF
# =====================================

@pytest.fixture
def searchable_pdf(tmp_path):
    """
    Generate a searchable PDF.
    """

    file_path = tmp_path / "searchable.pdf"

    document = pymupdf.open()

    page = document.new_page()

    page.insert_text(
        (72, 72),
        "Patient Name: Rahul Verma\n"
        "Diagnosis: Diabetes Mellitus\n"
        "Medication: Metformin 500 mg"
    )

    document.save(str(file_path))

    document.close()

    return file_path


# =====================================
# FIXTURE: SCANNED PDF
# =====================================

@pytest.fixture
def scanned_pdf(tmp_path):
    """
    Generate a PDF containing an image
    without a selectable text layer.
    """

    image_path = tmp_path / "scan.png"

    image = Image.new(
        "RGB",
        (500, 300),
        color="white"
    )

    image.save(image_path)

    pdf_path = tmp_path / "scanned.pdf"

    document = pymupdf.open()

    page = document.new_page(
        width=500,
        height=300
    )

    page.insert_image(
        pymupdf.Rect(0, 0, 500, 300),
        filename=str(image_path)
    )

    document.save(str(pdf_path))

    document.close()

    return pdf_path


# =====================================
# TEST 1: OCR READER INITIALIZATION
# =====================================

def test_reader_initialization():

    OCRLoader._reader = None

    fake_reader = MagicMock()

    with patch(
        "data_processing.ocr_loader.easyocr.Reader",
        return_value=fake_reader
    ) as reader_constructor:

        reader = OCRLoader.get_reader()

        assert reader is fake_reader

        # Local models only: nothing may be downloaded.
        reader_constructor.assert_called_once_with(
            ["en"],
            gpu=False,
            model_storage_directory=str(OCRLoader.MODEL_PATH),
            download_enabled=False,
            quantize=False
        )

    OCRLoader._reader = None


# =====================================
# TEST 2: OCR READER REUSE
# =====================================

def test_reader_reuse():

    fake_reader = MagicMock()

    OCRLoader._reader = fake_reader

    try:

        with patch(
            "data_processing.ocr_loader.easyocr.Reader"
        ) as constructor:

            first = OCRLoader.get_reader()

            second = OCRLoader.get_reader()

            assert first is second

            assert first is fake_reader

            constructor.assert_not_called()

    finally:

        OCRLoader._reader = None


# =====================================
# TEST 3: OCR TEXT EXTRACTION
# =====================================

def test_extract_from_array(mock_reader):

    image_array = np.zeros((100, 300, 3), dtype=np.uint8)

    with patch.object(OCRLoader, "get_reader", return_value=mock_reader):
        result = OCRLoader.extract_from_array(image_array)

    assert "Rahul Verma" in result
    assert "Diabetes" in result
    assert len(result.splitlines()) == 2


# =====================================
# TEST 4: OCR CONFIDENCE
# =====================================

def test_low_confidence_text_is_dropped():

    reader = MagicMock()
    box = [[0, 0], [1, 0], [1, 1], [0, 1]]
    reader.readtext.return_value = [
        (box, "kept", 0.25), (box, "noise", 0.24), (box, "   ", 0.99)
    ]

    with patch.object(OCRLoader, "get_reader", return_value=reader):
        result = OCRLoader.extract_from_array(
            np.zeros((100, 100, 3), dtype=np.uint8))

    assert result == "kept"


# =====================================
# TEST 6: PNG IMAGE EXTRACTION
# =====================================

def test_png_extraction(sample_png, mock_reader):

    with patch.object(
        OCRLoader,
        "get_reader",
        return_value=mock_reader
    ):

        pages = OCRLoader.extract_image(
            sample_png
        )

    assert len(pages) == 1

    assert pages[0]["page"] == 1

    assert pages[0]["ocr_performed"] is True

    assert "Rahul Verma" in pages[0]["text"]


# =====================================
# TEST 7: JPG IMAGE EXTRACTION
# =====================================

def test_jpg_extraction(sample_jpg, mock_reader):

    with patch.object(
        OCRLoader,
        "get_reader",
        return_value=mock_reader
    ):

        pages = OCRLoader.extract_image(
            sample_jpg
        )

    assert len(pages) == 1

    assert pages[0]["document_name"] == (
        "patient_report.jpg"
    )

    assert pages[0]["ocr_performed"] is True


# =====================================
# TEST 8: UNSUPPORTED IMAGE
# =====================================

def test_unsupported_image(tmp_path):

    file_path = tmp_path / "sample.txt"

    file_path.write_text("Not an image", encoding="utf-8")

    with pytest.raises(ValueError):
        OCRLoader.extract_image(file_path)


# =====================================
# TEST 9: MISSING IMAGE
# =====================================

def test_missing_image(tmp_path):

    with pytest.raises(FileNotFoundError):
        OCRLoader.extract_image(tmp_path / "missing.png")


# =====================================
# TEST 10: SCANNED PDF EXTRACTION
# =====================================

def test_scanned_pdf(scanned_pdf, mock_reader):

    with patch.object(OCRLoader, "get_reader", return_value=mock_reader):
        pages = OCRLoader.extract_pdf(scanned_pdf)

    assert len(pages) == 1
    assert pages[0]["ocr_performed"] is True
    assert "Diabetes" in pages[0]["text"]


# =====================================
# TEST 11: SEARCHABLE PDF
# =====================================

def test_searchable_pdf_without_ocr(
    searchable_pdf
):

    with patch.object(
        OCRLoader,
        "get_reader"
    ) as mock_get_reader:

        pages = OCRLoader.extract_pdf(
            searchable_pdf,
            only_scanned_pages=True
        )

        mock_get_reader.assert_not_called()

    assert len(pages) == 1

    assert pages[0]["ocr_performed"] is False

    assert "Metformin" in pages[0]["text"]


# =====================================
# TEST 12: FORCE OCR
# =====================================

def test_force_ocr_on_searchable_pdf(
    searchable_pdf,
    mock_reader
):

    with patch.object(OCRLoader, "get_reader", return_value=mock_reader):
        pages = OCRLoader.extract_pdf(
            searchable_pdf,
            only_scanned_pages=False
        )

    assert pages[0]["ocr_performed"] is True
    assert "Rahul Verma" in pages[0]["text"]


# =====================================
# TEST 16: EMPTY OCR RESULTS
# =====================================

def test_empty_ocr_results():

    reader = MagicMock()

    reader.readtext.return_value = []

    with patch.object(OCRLoader, "get_reader", return_value=reader):
        result = OCRLoader.extract_from_array(
            np.zeros((100, 100, 3), dtype=np.uint8))

    assert result == ""


# =====================================
# TEST 17: OCR FAILURE
# =====================================

def test_ocr_failure(sample_png):

    reader = MagicMock()

    reader.readtext.side_effect = RuntimeError(
        "OCR engine failure"
    )

    with patch.object(
        OCRLoader,
        "get_reader",
        return_value=reader
    ):

        with pytest.raises(RuntimeError):

            OCRLoader.extract_image(
                sample_png
            )


# =====================================
# TEST 19: INVALID OCR DOCUMENT
# =====================================

def test_invalid_ocr_document(tmp_path):

    file_path = tmp_path / "unsupported.txt"

    file_path.write_text("Unsupported format", encoding="utf-8")

    with pytest.raises(ValueError):
        OCRLoader.extract_pdf(file_path)

