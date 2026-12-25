# tests/test_docx_loader.py

"""
DOCX Loader Unit Tests
AI Patient Digital Twin Platform - Sprint 2

Tests:
- Paragraph extraction
- Multiple paragraphs
- Heading detection
- Chapter hierarchy
- Section hierarchy
- Subsection hierarchy
- Table extraction
- Document reading order
- Document metadata
- Extraction statistics
- Invalid files

Uses synthetic DOCX documents.
No actual patient data required.
"""

import pytest

from docx import Document

from data_processing.docx_loader import DOCXLoader


# =====================================
# FIXTURE: SIMPLE DOCX
# =====================================

@pytest.fixture
def sample_docx(tmp_path):
    """
    Create a DOCX containing paragraphs.
    """

    file_path = tmp_path / "patient_report.docx"

    document = Document()

    document.add_paragraph(
        "Patient Name: Rahul Verma"
    )

    document.add_paragraph(
        "Diagnosis: Diabetes Mellitus"
    )

    document.add_paragraph(
        "Medication: Metformin 500 mg"
    )

    document.save(file_path)

    return file_path


# =====================================
# FIXTURE: DOCUMENT WITH HEADINGS
# =====================================

@pytest.fixture
def heading_docx(tmp_path):
    """
    Create a document with three heading levels.
    """

    file_path = tmp_path / "medical_handbook.docx"

    document = Document()

    document.add_heading(
        "1. Patient Information",
        level=1
    )

    document.add_paragraph(
        "Patient demographics and identity details."
    )

    document.add_heading(
        "1.1 Medical History",
        level=2
    )

    document.add_paragraph(
        "The patient has a history of hypertension."
    )

    document.add_heading(
        "1.1.1 Current Medications",
        level=3
    )

    document.add_paragraph(
        "The patient takes prescribed medication."
    )

    document.save(file_path)

    return file_path


# =====================================
# FIXTURE: DOCUMENT WITH TABLE
# =====================================

@pytest.fixture
def table_docx(tmp_path):
    """
    Create a DOCX containing a medical table.
    """

    file_path = tmp_path / "lab_report.docx"

    document = Document()

    document.add_heading(
        "Laboratory Report",
        level=1
    )

    table = document.add_table(
        rows=3,
        cols=3
    )

    data = [
        ["Test", "Result", "Unit"],
        ["Glucose", "110", "mg/dL"],
        ["Hemoglobin", "13.5", "g/dL"]
    ]

    for row_index, row_data in enumerate(data):

        for column_index, value in enumerate(
            row_data
        ):

            table.cell(
                row_index,
                column_index
            ).text = value

    document.save(file_path)

    return file_path


# =====================================
# FIXTURE: MIXED DOCUMENT
# =====================================

@pytest.fixture
def mixed_docx(tmp_path):
    """
    Create a DOCX with paragraphs and tables
    in a specific reading order.
    """

    file_path = tmp_path / "mixed_report.docx"

    document = Document()

    document.add_heading(
        "1. Clinical Report",
        level=1
    )

    document.add_paragraph(
        "Patient clinical information."
    )

    table = document.add_table(
        rows=2,
        cols=2
    )

    table.cell(0, 0).text = "Metric"
    table.cell(0, 1).text = "Value"

    table.cell(1, 0).text = "Blood Pressure"
    table.cell(1, 1).text = "120/80"

    document.add_paragraph(
        "Follow-up recommended."
    )

    document.save(file_path)

    return file_path


# =====================================
# TEST 1: SINGLE DOCUMENT EXTRACTION
# =====================================

def test_docx_extraction(sample_docx):

    elements = DOCXLoader.extract_text(
        sample_docx
    )

    assert len(elements) == 3

    assert (
        "Rahul Verma"
        in elements[0]["text"]
    )

    assert (
        "Diabetes Mellitus"
        in elements[1]["text"]
    )

    assert (
        "Metformin 500 mg"
        in elements[2]["text"]
    )


# =====================================
# TEST 2: DOCUMENT NAME
# =====================================

def test_document_name(sample_docx):

    elements = DOCXLoader.extract_text(
        sample_docx
    )

    assert all(
        element["document_name"]
        == "patient_report.docx"
        for element in elements
    )


# =====================================
# TEST 3: PARAGRAPH EXTRACTION
# =====================================

def test_extract_paragraphs(sample_docx):

    paragraphs = DOCXLoader.extract_paragraphs(
        sample_docx
    )

    assert len(paragraphs) == 3

    assert paragraphs[0]["paragraph_id"] == 1

    assert paragraphs[0]["element_type"] == "paragraph"


# =====================================
# TEST 4: HEADING LEVELS
# =====================================

def test_heading_detection(heading_docx):

    elements = DOCXLoader.extract_text(
        heading_docx
    )

    headings = [
        element
        for element in elements
        if element["element_type"] == "heading"
    ]

    assert len(headings) == 3

    assert [
        heading["heading_level"]
        for heading in headings
    ] == [1, 2, 3]


# =====================================
# TEST 5: CHAPTER PRESERVATION
# =====================================

def test_chapter_preservation(heading_docx):

    elements = DOCXLoader.extract_text(
        heading_docx
    )

    assert elements[1]["chapter"] == (
        "1. Patient Information"
    )


# =====================================
# TEST 6: SECTION PRESERVATION
# =====================================

def test_section_preservation(heading_docx):

    elements = DOCXLoader.extract_text(
        heading_docx
    )

    assert elements[3]["section"] == (
        "1.1 Medical History"
    )


# =====================================
# TEST 7: SUBSECTION PRESERVATION
# =====================================

def test_subsection_preservation(heading_docx):

    elements = DOCXLoader.extract_text(
        heading_docx
    )

    assert elements[5]["subsection"] == (
        "1.1.1 Current Medications"
    )


# =====================================
# TEST 8: TABLE EXTRACTION
# =====================================

def test_table_extraction(table_docx):

    tables = DOCXLoader.extract_tables(
        table_docx
    )

    assert len(tables) == 1

    assert tables[0]["row_count"] == 3

    assert tables[0]["column_count"] == 3

    assert tables[0]["rows"][1] == [
        "Glucose",
        "110",
        "mg/dL"
    ]


# =====================================
# TEST 9: TABLE TEXT EXTRACTION
# =====================================

def test_table_text(table_docx):

    elements = DOCXLoader.extract_text(
        table_docx
    )

    table_elements = [
        element
        for element in elements
        if element["element_type"] == "table"
    ]

    assert len(table_elements) == 1

    assert "Glucose" in table_elements[0]["text"]

    assert "mg/dL" in table_elements[0]["text"]


# =====================================
# TEST 10: DOCUMENT READING ORDER
# =====================================

def test_reading_order(mixed_docx):

    elements = DOCXLoader.extract_text(
        mixed_docx
    )

    assert len(elements) == 4

    assert elements[0]["element_type"] == "heading"

    assert elements[1]["element_type"] == "paragraph"

    assert elements[2]["element_type"] == "table"

    assert elements[3]["element_type"] == "paragraph"

    assert (
        elements[3]["text"]
        == "Follow-up recommended."
    )


# =====================================
# TEST 11: DOCUMENT METADATA
# =====================================

def test_document_metadata(sample_docx):

    metadata = DOCXLoader.get_document_metadata(
        sample_docx
    )

    assert metadata["document_name"] == (
        "patient_report.docx"
    )

    assert metadata["file_type"] == "DOCX"

    assert metadata["paragraph_count"] == 3

    assert metadata["table_count"] == 0


# =====================================
# TEST 12: EXTRACTION SUMMARY
# =====================================

def test_extraction_summary(heading_docx):

    summary = DOCXLoader.get_extraction_summary(
        heading_docx
    )

    assert summary["total_elements"] == 6

    assert summary["heading_count"] == 3

    assert summary["paragraph_count"] == 3

    assert summary["table_count"] == 0

    assert summary["total_characters"] > 0


# =====================================
# TEST 13: EMPTY DOCUMENT
# =====================================

def test_empty_document(tmp_path):

    file_path = tmp_path / "empty.docx"

    document = Document()

    document.save(file_path)

    elements = DOCXLoader.extract_text(
        file_path
    )

    assert elements == []


# =====================================
# TEST 14: MISSING FILE
# =====================================

def test_missing_document(tmp_path):

    missing_file = tmp_path / "missing.docx"

    with pytest.raises(FileNotFoundError):

        DOCXLoader.extract_text(
            missing_file
        )


# =====================================
# TEST 15: INVALID EXTENSION
# =====================================

def test_invalid_extension(tmp_path):

    file_path = tmp_path / "invalid.txt"

    file_path.write_text(
        "This is not a Word document.",
        encoding="utf-8"
    )

    with pytest.raises(ValueError):

        DOCXLoader.extract_text(
            file_path
        )


# =====================================
# TEST 16: PAGE METADATA
# =====================================

def test_page_metadata(heading_docx):

    elements = DOCXLoader.extract_text(
        heading_docx
    )

    assert all(
        element["page"] is None
        for element in elements
    )


# =====================================
# TEST 17: ELEMENT IDS
# =====================================

def test_element_ids(mixed_docx):

    elements = DOCXLoader.extract_text(
        mixed_docx
    )

    element_ids = [
        element["element_id"]
        for element in elements
    ]

    assert element_ids == [1, 2, 3, 4]