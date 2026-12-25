# tests/test_pdf_loader.py

"""
PDF Loader Unit Tests
AI Patient Digital Twin Platform - Sprint 2

Tests:
- Single-page extraction
- Multi-page extraction
- PDF metadata
- Page numbers
- OCR detection
- Invalid files
- Extraction statistics

Uses temporary synthetic PDF files.
No actual patient data required.
"""

import pytest
import pymupdf

from data_processing.pdf_loader import PDFLoader


# =====================================
# FIXTURE: SINGLE-PAGE PDF
# =====================================

@pytest.fixture
def sample_pdf(tmp_path):
    """
    Generate a searchable PDF for testing.
    """

    file_path = tmp_path / "patient_report.pdf"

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
# FIXTURE: MULTI-PAGE PDF
# =====================================

@pytest.fixture
def multipage_pdf(tmp_path):
    """
    Generate a three-page PDF.
    """

    file_path = tmp_path / "medical_history.pdf"

    document = pymupdf.open()

    contents = [
        "Patient Demographics: Rahul Verma",
        "Medical History: Hypertension",
        "Treatment Plan: Regular monitoring"
    ]

    for content in contents:

        page = document.new_page()

        page.insert_text(
            (72, 72),
            content
        )

    document.save(str(file_path))
    document.close()

    return file_path


# =====================================
# FIXTURE: EMPTY PDF PAGE
# =====================================

@pytest.fixture
def empty_page_pdf(tmp_path):
    """
    Generate a PDF containing an empty page.
    """

    file_path = tmp_path / "empty_page.pdf"

    document = pymupdf.open()

    document.new_page()

    document.save(str(file_path))
    document.close()

    return file_path


# =====================================
# TEST 1: SINGLE PAGE
# =====================================

def test_single_page_extraction(sample_pdf):

    pages = PDFLoader.extract_text(
        sample_pdf
    )

    assert len(pages) == 1

    assert pages[0]["page"] == 1

    assert "Rahul Verma" in pages[0]["text"]

    assert "Metformin 500 mg" in pages[0]["text"]


# =====================================
# TEST 2: MULTIPLE PAGES
# =====================================

def test_multipage_extraction(multipage_pdf):

    pages = PDFLoader.extract_text(
        multipage_pdf
    )

    assert len(pages) == 3

    assert pages[0]["page"] == 1
    assert pages[1]["page"] == 2
    assert pages[2]["page"] == 3

    assert "Patient Demographics" in pages[0]["text"]

    assert "Medical History" in pages[1]["text"]

    assert "Treatment Plan" in pages[2]["text"]


# =====================================
# TEST 3: DOCUMENT NAME
# =====================================

def test_document_name(sample_pdf):

    pages = PDFLoader.extract_text(
        sample_pdf
    )

    assert (
        pages[0]["document_name"]
        == "patient_report.pdf"
    )


# =====================================
# TEST 4: CHARACTER COUNT
# =====================================

def test_character_count(sample_pdf):

    pages = PDFLoader.extract_text(
        sample_pdf
    )

    assert pages[0]["character_count"] == len(
        pages[0]["text"]
    )


# =====================================
# TEST 5: SEARCHABLE PDF
# =====================================

def test_searchable_pdf_detection(sample_pdf):

    pages = PDFLoader.extract_text(
        sample_pdf
    )

    assert pages[0]["requires_ocr"] is False

    assert PDFLoader.is_scanned_pdf(
        sample_pdf
    ) is False


# =====================================
# TEST 6: EMPTY PAGE OCR CANDIDATE
# =====================================

def test_blank_page_does_not_require_ocr(empty_page_pdf):

    pages = PDFLoader.extract_text(empty_page_pdf)

    assert pages[0]["text"] == ""
    assert pages[0]["requires_ocr"] is False
    assert PDFLoader.is_scanned_pdf(empty_page_pdf) is False


# =====================================
# TEST 7: OCR PAGE NUMBERS
# =====================================

def test_get_ocr_pages(tmp_path):
    """A page that is only a picture needs OCR."""
    image = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 200, 200))
    image.clear_with(200)
    file_path = tmp_path / "picture.pdf"
    document = pymupdf.open()
    page = document.new_page(width=200, height=200)
    page.insert_image(page.rect, pixmap=image)
    document.save(str(file_path))
    document.close()

    assert PDFLoader.get_ocr_pages(file_path) == [1]
    assert PDFLoader.is_scanned_pdf(file_path) is True


# =====================================
# TEST 8: DOCUMENT METADATA
# =====================================

def test_document_metadata(sample_pdf):

    metadata = PDFLoader.get_document_metadata(
        sample_pdf
    )

    assert metadata["document_name"] == (
        "patient_report.pdf"
    )

    assert metadata["file_type"] == "PDF"

    assert metadata["page_count"] == 1


# =====================================
# TEST 9: EXTRACTION SUMMARY
# =====================================

def test_extraction_summary(multipage_pdf):

    summary = PDFLoader.get_extraction_summary(
        multipage_pdf
    )

    assert summary["document_name"] == (
        "medical_history.pdf"
    )

    assert summary["total_pages"] == 3

    assert summary["total_characters"] > 0

    assert (
        summary["text_pages"]
        + summary["ocr_candidate_pages"]
        == 3
    )


# =====================================
# TEST 10: MISSING FILE
# =====================================

def test_missing_pdf(tmp_path):

    missing_file = tmp_path / "missing.pdf"

    with pytest.raises(FileNotFoundError):

        PDFLoader.extract_text(
            missing_file
        )


# =====================================
# TEST 11: INVALID EXTENSION
# =====================================

def test_invalid_extension(tmp_path):

    invalid_file = tmp_path / "sample.txt"

    invalid_file.write_text(
        "This is not a PDF.",
        encoding="utf-8"
    )

    with pytest.raises(ValueError):

        PDFLoader.extract_text(
            invalid_file
        )


# =====================================
# TEST 12: PASSWORD-PROTECTED PDF
# =====================================

def test_password_protected_pdf(tmp_path):

    file_path = tmp_path / "protected.pdf"

    document = pymupdf.open()

    page = document.new_page()

    page.insert_text(
        (72, 72),
        "Confidential synthetic test document"
    )

    document.save(
        str(file_path),
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        owner_pw="OwnerPassword123",
        user_pw="UserPassword123"
    )

    document.close()

    with pytest.raises(ValueError):

        PDFLoader.extract_text(
            file_path
        )