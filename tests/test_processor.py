# tests/test_processor.py

"""
Document Processor Tests
AI Patient Digital Twin Platform - Sprint 2

Tests:
- Document validation
- Format detection
- PDF extraction
- DOCX extraction
- OCR routing
- Cleaning
- Metadata extraction
- Chunk generation
- JSON output
- SHA-256 hashing
- Batch processing
- Error handling

Uses synthetic documents and mocks.
No actual patient records required.
"""

import hashlib
import json

from pathlib import Path
from unittest.mock import patch

import pymupdf
import pytest

from docx import Document

from data_processing.processor import DocumentProcessor


# =====================================
# FIXTURE: SAMPLE PDF
# =====================================

@pytest.fixture
def sample_pdf(tmp_path):

    file_path = tmp_path / "patient_report.pdf"

    document = pymupdf.open()

    page = document.new_page()

    page.insert_text(
        (72, 72),
        "1. Patient Information\n"
        "Patient Name: Rahul Verma\n"
        "1.1 Medical History\n"
        "The patient has hypertension.\n"
        "Medication: Metformin 500 mg."
    )

    document.save(str(file_path))
    document.close()

    return file_path


# =====================================
# FIXTURE: SAMPLE DOCX
# =====================================

@pytest.fixture
def sample_docx(tmp_path):

    file_path = tmp_path / "medical_report.docx"

    document = Document()

    document.add_heading(
        "1. Patient Information",
        level=1
    )

    document.add_paragraph(
        "Patient Name: Rahul Verma"
    )

    document.add_heading(
        "1.1 Medical History",
        level=2
    )

    document.add_paragraph(
        "The patient has hypertension."
    )

    document.save(file_path)

    return file_path


# =====================================
# FIXTURE: IMAGE FILE
# =====================================

@pytest.fixture
def sample_image(tmp_path):

    from PIL import Image

    file_path = tmp_path / "scanned_report.png"

    image = Image.new(
        "RGB",
        (400, 200),
        color="white"
    )

    image.save(file_path)

    return file_path


# =====================================
# FIXTURE: MOCK OCR OUTPUT
# =====================================

@pytest.fixture
def mock_ocr_pages():

    text = (
        "1. Patient Information\n"
        "Patient Name: Rahul Verma\n"
        "Diagnosis: Hypertension"
    )

    return [
        {
            "document_name": "scanned_report.png",
            "page": 1,
            "text": text,
            "requires_ocr": False,
            "ocr_performed": True,
            "ocr_confidence": 0.96,
            "character_count": len(text),
            "text_blocks": []
        }
    ]


# =====================================
# TEST 1: VALID PDF
# =====================================

def test_validate_pdf(sample_pdf):

    path = DocumentProcessor.validate_document(
        sample_pdf
    )

    assert path.exists()

    assert path.suffix == ".pdf"


# =====================================
# TEST 2: VALID DOCX
# =====================================

def test_validate_docx(sample_docx):

    path = DocumentProcessor.validate_document(
        sample_docx
    )

    assert path.exists()

    assert path.suffix == ".docx"


# =====================================
# TEST 3: MISSING FILE
# =====================================

def test_missing_document(tmp_path):

    missing = tmp_path / "missing.pdf"

    with pytest.raises(FileNotFoundError):

        DocumentProcessor.validate_document(
            missing
        )


# =====================================
# TEST 4: UNSUPPORTED FORMAT
# =====================================

def test_unsupported_format(tmp_path):

    file_path = tmp_path / "sample.txt"

    file_path.write_text(
        "Unsupported document",
        encoding="utf-8"
    )

    with pytest.raises(ValueError):

        DocumentProcessor.validate_document(
            file_path
        )


# =====================================
# TEST 5: EMPTY FILE
# =====================================

def test_empty_file(tmp_path):

    file_path = tmp_path / "empty.pdf"

    file_path.touch()

    with pytest.raises(ValueError):

        DocumentProcessor.validate_document(
            file_path
        )


# =====================================
# TEST 6: PDF FORMAT DETECTION
# =====================================

def test_detect_pdf(sample_pdf):

    result = DocumentProcessor.detect_format(
        sample_pdf
    )

    assert result == "PDF"


# =====================================
# TEST 7: DOCX FORMAT DETECTION
# =====================================

def test_detect_docx(sample_docx):

    result = DocumentProcessor.detect_format(
        sample_docx
    )

    assert result == "DOCX"


# =====================================
# TEST 8: IMAGE FORMAT DETECTION
# =====================================

def test_detect_image(sample_image):

    result = DocumentProcessor.detect_format(
        sample_image
    )

    assert result == "IMAGE"


# =====================================
# TEST 9: DOCUMENT HASH
# =====================================

def test_document_hash(sample_pdf):

    expected_hash = hashlib.sha256(
        sample_pdf.read_bytes()
    ).hexdigest()

    result = DocumentProcessor.generate_document_hash(
        sample_pdf
    )

    assert result == expected_hash

    assert len(result) == 64


# =====================================
# TEST 10: HASH CONSISTENCY
# =====================================

def test_hash_consistency(sample_pdf):

    first = DocumentProcessor.generate_document_hash(
        sample_pdf
    )

    second = DocumentProcessor.generate_document_hash(
        sample_pdf
    )

    assert first == second


# =====================================
# TEST 11: PDF EXTRACTION
# =====================================

def test_process_pdf(sample_pdf):

    pages = DocumentProcessor.process_pdf(
        sample_pdf
    )

    assert len(pages) == 1

    assert "Rahul Verma" in pages[0]["text"]

    assert pages[0]["page"] == 1


# =====================================
# TEST 12: DOCX EXTRACTION
# =====================================

def test_process_docx(sample_docx):

    elements = DocumentProcessor.process_docx(
        sample_docx
    )

    assert len(elements) == 4

    assert elements[0]["element_type"] == "heading"

    assert elements[1]["element_type"] == "paragraph"


# =====================================
# TEST 13: IMAGE OCR ROUTING
# =====================================

def test_process_image(
    sample_image,
    mock_ocr_pages
):

    with patch(
        "data_processing.ocr_loader.OCRLoader.extract_image",
        return_value=mock_ocr_pages
    ) as mock_extract:

        result = DocumentProcessor.process_image(
            sample_image
        )

    assert result == mock_ocr_pages

    mock_extract.assert_called_once_with(
        sample_image
    )


# =====================================
# TEST 14: PDF OCR ROUTING
# =====================================

def test_pdf_ocr_routing(tmp_path):

    file_path = tmp_path / "scanned.pdf"

    document = pymupdf.open()
    document.new_page()
    document.save(str(file_path))
    document.close()

    ocr_result = [
        {
            "document_name": "scanned.pdf",
            "page": 1,
            "text": "Scanned patient information",
            "requires_ocr": True,
            "ocr_performed": True,
            "ocr_confidence": 0.95,
            "character_count": 27,
            "text_blocks": []
        }
    ]

    with patch(
        "data_processing.ocr_loader.OCRLoader.extract_pdf",
        return_value=ocr_result
    ) as mock_ocr:

        result = DocumentProcessor.process_pdf(
            file_path
        )

    # process_pdf keeps only the fields the pipeline uses.
    assert result[0]["text"] == "Scanned patient information"
    assert result[0]["ocr_performed"] is True
    assert set(result[0]) == {
        "document_name", "page", "text", "requires_ocr",
        "ocr_performed", "character_count"
    }

    mock_ocr.assert_called_once_with(
        file_path,
        only_scanned_pages=True
    )


# =====================================
# TEST 15: EXTRACT DOCUMENT ROUTING
# =====================================

def test_extract_document_pdf(sample_pdf):

    document_type, elements = (
        DocumentProcessor.extract_document(
            sample_pdf
        )
    )

    assert document_type == "PDF"

    assert len(elements) == 1


# =====================================
# TEST 16: CLEAN PDF
# =====================================

def test_clean_pdf():

    pages = [
        {
            "document_name": "report.pdf",
            "page": 1,
            "text": "Patient    Name:    Rahul"
        }
    ]

    result = DocumentProcessor.clean_document(
        "PDF",
        pages
    )

    assert result[0]["text"] == (
        "Patient Name: Rahul"
    )


# =====================================
# TEST 17: CLEAN DOCX
# =====================================

def test_clean_docx():

    elements = [
        {
            "document_name": "report.docx",
            "text": "Patient    Information",
            "element_type": "paragraph"
        }
    ]

    result = DocumentProcessor.clean_document(
        "DOCX",
        elements
    )

    assert result[0]["text"] == (
        "Patient Information"
    )


# =====================================
# TEST 18: METADATA EXTRACTION
# =====================================

def test_extract_metadata_pdf():

    pages = [
        {
            "document_name": "report.pdf",
            "page": 1,
            "text": (
                "1. Patient Information\n"
                "Patient Name: Rahul"
            )
        }
    ]

    result = DocumentProcessor.extract_metadata(
        "PDF",
        pages
    )

    assert len(result) == 2

    assert result[1]["chapter"] == (
        "Patient Information"
    )


# =====================================
# TEST 19: CHUNK GENERATION
# =====================================

def test_generate_chunks():

    elements = [
        {
            "document_name": "report.pdf",
            "page": 1,
            "chapter": "Patient Information",
            "section": None,
            "subsection": None,
            "text": (
                "Patient Name: Rahul Verma. "
                "Medical History: Hypertension."
            )
        }
    ]

    chunks = DocumentProcessor.generate_chunks(
        elements,
        chunk_size=100,
        overlap=20
    )

    assert len(chunks) == 1

    assert "Rahul Verma" in chunks[0]["chunk_text"]


# =====================================
# TEST 20: DOCUMENT METADATA
# =====================================

def test_get_pdf_metadata(sample_pdf):

    metadata = (
        DocumentProcessor.get_document_metadata(
            sample_pdf,
            "PDF"
        )
    )

    assert metadata["file_type"] == "PDF"

    assert metadata["page_count"] == 1


# =====================================
# TEST 21: COMPLETE PDF PIPELINE
# =====================================

def test_complete_pdf_pipeline(
    sample_pdf,
    tmp_path
):

    output_dir = tmp_path / "processed"

    result = DocumentProcessor.process(
        file_path=sample_pdf,
        chunk_size=500,
        overlap=100,
        output_dir=output_dir
    )

    assert result["processing_status"] == "SUCCESS"

    assert result["document_type"] == "PDF"

    assert len(result["chunks"]) > 0

    assert Path(result["output_path"]).exists()


# =====================================
# TEST 22: COMPLETE DOCX PIPELINE
# =====================================

def test_complete_docx_pipeline(
    sample_docx,
    tmp_path
):

    result = DocumentProcessor.process(
        file_path=sample_docx,
        chunk_size=500,
        overlap=100,
        output_dir=tmp_path / "processed"
    )

    assert result["processing_status"] == "SUCCESS"

    assert result["document_type"] == "DOCX"

    assert len(result["chunks"]) > 0


# =====================================
# TEST 23: COMPLETE IMAGE PIPELINE
# =====================================

def test_complete_image_pipeline(
    sample_image,
    mock_ocr_pages,
    tmp_path
):

    with patch(
        "data_processing.ocr_loader.OCRLoader.extract_image",
        return_value=mock_ocr_pages
    ):

        result = DocumentProcessor.process(
            file_path=sample_image,
            chunk_size=500,
            overlap=100,
            output_dir=tmp_path / "processed"
        )

    assert result["processing_status"] == "SUCCESS"

    assert result["document_type"] == "IMAGE"

    assert len(result["chunks"]) > 0


# =====================================
# TEST 24: JSON OUTPUT
# =====================================

def test_json_output(sample_pdf, tmp_path):

    result = DocumentProcessor.process(
        file_path=sample_pdf,
        chunk_size=500,
        overlap=100,
        output_dir=tmp_path
    )

    output_path = Path(
        result["output_path"]
    )

    with output_path.open(
        "r",
        encoding="utf-8"
    ) as file:

        saved_data = json.load(file)

    assert saved_data["processing_status"] == "SUCCESS"

    assert saved_data["document_name"] == (
        "patient_report.pdf"
    )

    assert len(saved_data["chunks"]) > 0


# =====================================
# TEST 25: DISABLE JSON OUTPUT
# =====================================

def test_disable_json_output(sample_pdf):

    result = DocumentProcessor.process(
        file_path=sample_pdf,
        save_json=False
    )

    assert result["output_path"] is None


# =====================================
# TEST 26: INVALID CHUNK SIZE
# =====================================

def test_invalid_chunk_size(sample_pdf):

    with pytest.raises(ValueError):

        DocumentProcessor.process(
            file_path=sample_pdf,
            chunk_size=0,
            overlap=0
        )


# =====================================
# TEST 27: INVALID OVERLAP
# =====================================

def test_invalid_overlap(sample_pdf):

    with pytest.raises(ValueError):

        DocumentProcessor.process(
            file_path=sample_pdf,
            chunk_size=100,
            overlap=100
        )


# =====================================
# TEST 28: EMPTY DOCUMENT CONTENT
# =====================================

def test_empty_document_content(tmp_path):

    file_path = tmp_path / "blank.pdf"

    document = pymupdf.open()
    document.new_page()
    document.save(str(file_path))
    document.close()

    with patch(
        "data_processing.ocr_loader.OCRLoader.extract_pdf",
        return_value=[
            {
                "document_name": "blank.pdf",
                "page": 1,
                "text": "",
                "requires_ocr": True,
                "ocr_performed": True,
                "ocr_confidence": 0.0,
                "character_count": 0,
                "text_blocks": []
            }
        ]
    ):

        with pytest.raises(ValueError):

            DocumentProcessor.process(
                file_path=file_path,
                save_json=False
            )


# =====================================
# TEST 29: PROCESSING SUMMARY
# =====================================

def test_processing_summary(sample_pdf):

    result = DocumentProcessor.process(
        file_path=sample_pdf,
        save_json=False
    )

    summary = result["summary"]

    assert summary["document_type"] == "PDF"

    assert summary["total_chunks"] > 0

    assert summary["total_chunk_characters"] > 0


# =====================================
# TEST 30: PROCESS DIRECTORY
# =====================================

def test_process_directory(tmp_path):

    input_dir = tmp_path / "input"
    output_dir = tmp_path / "processed"

    input_dir.mkdir()

    document = Document()

    document.add_paragraph(
        "Patient medical history and treatment plan."
    )

    document.save(
        input_dir / "sample.docx"
    )

    results = DocumentProcessor.process_directory(
        input_directory=input_dir,
        output_dir=output_dir
    )

    assert len(results) == 1

    assert results[0]["status"] == "SUCCESS"

    assert results[0]["total_chunks"] > 0


# =====================================
# TEST 31: SKIP UNSUPPORTED FILES
# =====================================

def test_skip_unsupported_files(tmp_path):

    input_dir = tmp_path / "input"

    input_dir.mkdir()

    (input_dir / "notes.txt").write_text(
        "Unsupported format",
        encoding="utf-8"
    )

    results = DocumentProcessor.process_directory(
        input_directory=input_dir
    )

    assert results == []


# =====================================
# TEST 32: BATCH FAILURE ISOLATION
# =====================================

def test_batch_failure_isolation(tmp_path):

    input_dir = tmp_path / "input"

    input_dir.mkdir()

    (input_dir / "invalid.pdf").write_bytes(
        b"Not a real PDF"
    )

    document = Document()

    document.add_paragraph(
        "Valid healthcare document."
    )

    document.save(
        input_dir / "valid.docx"
    )

    results = DocumentProcessor.process_directory(
        input_directory=input_dir,
        output_dir=tmp_path / "processed"
    )

    assert len(results) == 2

    statuses = {
        result["document_name"]: result["status"]
        for result in results
    }

    assert statuses["invalid.pdf"] == "FAILED"

    assert statuses["valid.docx"] == "SUCCESS"


# =====================================
# TEST 33: OUTPUT FILENAME
# =====================================

def test_output_filename(sample_pdf, tmp_path):

    result = DocumentProcessor.process(
        file_path=sample_pdf,
        chunk_size=500,
        overlap=100,
        output_dir=tmp_path
    )

    output_name = Path(
        result["output_path"]
    ).name

    # A given output directory belongs to one document: stable name.
    assert output_name == "chunks.json"


def test_directory_outputs_do_not_overwrite(tmp_path):
    source = tmp_path / "in"
    source.mkdir()
    for name in ("one", "two"):
        document = Document()
        document.add_paragraph(f"Synthetic clinical note {name}.")
        document.save(str(source / f"{name}.docx"))

    results = DocumentProcessor.process_directory(
        source, output_dir=tmp_path / "out")

    paths = [Path(item["output_path"]) for item in results]
    assert len(set(paths)) == 2
    assert all(path.is_file() for path in paths)


# =====================================
# TEST 34: OUTPUT HASH
# =====================================

def test_output_hash(sample_pdf):

    result = DocumentProcessor.process(
        file_path=sample_pdf,
        save_json=False
    )

    expected_hash = hashlib.sha256(
        sample_pdf.read_bytes()
    ).hexdigest()

    assert result["document_id"] == expected_hash


# =====================================
# TEST 35: SAVE OUTPUT
# =====================================

def test_save_output(tmp_path):

    output_path = tmp_path / "processed" / "test.json"

    data = {
        "status": "SUCCESS",
        "chunks": [
            {"chunk_text": "Test content"}
        ]
    }

    saved_path = DocumentProcessor.save_output(
        data,
        output_path
    )

    assert Path(saved_path).exists()

    with open(
        saved_path,
        "r",
        encoding="utf-8"
    ) as file:

        result = json.load(file)

    assert result == data