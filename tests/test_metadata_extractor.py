# tests/test_metadata_extractor.py

"""
Metadata Extractor Unit Tests
AI Patient Digital Twin Platform - Sprint 2

Tests:
- Chapter detection
- Section detection
- Subsection detection
- Numbered headings
- DOCX heading styles
- Heading title extraction
- Hierarchy preservation
- Page metadata
- OCR metadata
- Metadata summary
- Invalid input handling

Uses synthetic document content.
No actual patient data required.
"""

import pytest

from data_processing.metadata_extractor import MetadataExtractor


# =====================================
# FIXTURE: SAMPLE DOCUMENT TEXT
# =====================================

@pytest.fixture
def sample_text():

    return """
1. Patient Information
Patient Name: Rahul Verma
Patient ID: P001

1.1 Medical History
The patient has a history of hypertension.

1.1.1 Current Medications
The patient takes Metformin 500 mg.

1.1.2 Allergies
No known drug allergies.

1.2 Laboratory Reports
Blood Glucose: 110 mg/dL

2. Treatment Plan
Follow-up recommended after 30 days.
"""


# =====================================
# FIXTURE: STRUCTURED DOCX ELEMENTS
# =====================================

@pytest.fixture
def docx_elements():

    return [
        {
            "document_name": "medical_report.docx",
            "page": None,
            "text": "Patient Information",
            "element_type": "heading",
            "heading_level": 1,
            "chapter": "Patient Information",
            "section": None,
            "subsection": None
        },
        {
            "document_name": "medical_report.docx",
            "page": None,
            "text": "Medical History",
            "element_type": "heading",
            "heading_level": 2,
            "chapter": "Patient Information",
            "section": "Medical History",
            "subsection": None
        },
        {
            "document_name": "medical_report.docx",
            "page": None,
            "text": "Current Medications",
            "element_type": "heading",
            "heading_level": 3,
            "chapter": "Patient Information",
            "section": "Medical History",
            "subsection": "Current Medications"
        },
        {
            "document_name": "medical_report.docx",
            "page": None,
            "text": "Metformin 500 mg twice daily.",
            "element_type": "paragraph",
            "heading_level": None,
            "chapter": "Patient Information",
            "section": "Medical History",
            "subsection": "Current Medications"
        }
    ]


# =====================================
# TEST 1: CHAPTER DETECTION
# =====================================

def test_chapter_detection():

    level = MetadataExtractor.detect_heading_level(
        "1. Patient Information"
    )

    assert level == 1


# =====================================
# TEST 2: SECTION DETECTION
# =====================================

def test_section_detection():

    level = MetadataExtractor.detect_heading_level(
        "1.1 Medical History"
    )

    assert level == 2


# =====================================
# TEST 3: SUBSECTION DETECTION
# =====================================

def test_subsection_detection():

    level = MetadataExtractor.detect_heading_level(
        "1.1.1 Current Medications"
    )

    assert level == 3


# =====================================
# TEST 4: DEEP HEADING LEVEL
# =====================================

def test_deep_heading_level():

    level = MetadataExtractor.detect_heading_level(
        "1.1.1.1 Medication Dosage"
    )

    assert level == 3


# =====================================
# TEST 5: EXPLICIT CHAPTER HEADING
# =====================================

def test_explicit_chapter_heading():

    level = MetadataExtractor.detect_heading_level(
        "Chapter 2 Medical History"
    )

    assert level == 1


# =====================================
# TEST 6: REGULAR TEXT
# =====================================

def test_regular_text_not_heading():

    level = MetadataExtractor.detect_heading_level(
        "The patient takes Metformin 500 mg."
    )

    assert level is None


# =====================================
# TEST 7: EMPTY HEADING
# =====================================

def test_empty_heading():

    assert (
        MetadataExtractor.detect_heading_level("")
        is None
    )


# =====================================
# TEST 8: LONG NUMBERED SENTENCE
# =====================================

def test_long_numbered_sentence():

    text = (
        "1. This is a very long paragraph that contains "
        "more than one hundred and twenty characters "
        "and should not automatically be classified "
        "as a document heading."
    )

    assert len(text) > 120

    assert (
        MetadataExtractor.detect_heading_level(text)
        is None
    )


# =====================================
# TEST 9: DOCX HEADING PRIORITY
# =====================================

def test_docx_heading_priority():

    level = MetadataExtractor.detect_heading_level(
        "Medical History",
        heading_level=2
    )

    assert level == 2


# =====================================
# TEST 10: INVALID DOCX HEADING LEVEL
# =====================================

def test_invalid_docx_heading_level():

    level = MetadataExtractor.detect_heading_level(
        "Medical History",
        heading_level=5
    )

    assert level is None


# =====================================
# TEST 11: EXTRACT HEADING TITLE
# =====================================

def test_extract_heading_title():

    title = MetadataExtractor.extract_heading_title(
        "1.2 Medical History"
    )

    assert title == "Medical History"


# =====================================
# TEST 12: UNNUMBERED HEADING TITLE
# =====================================

def test_unnumbered_heading_title():

    title = MetadataExtractor.extract_heading_title(
        "Patient Information"
    )

    assert title == "Patient Information"


# =====================================
# TEST 13: CREATE METADATA
# =====================================

def test_create_metadata():

    metadata = MetadataExtractor.create_metadata(
        document_name="patient_report.pdf",
        chapter="Patient Information",
        section="Medical History",
        subsection="Current Medications",
        page=3,
        element_type="paragraph",
        heading_level=None
    )

    assert metadata["document_name"] == (
        "patient_report.pdf"
    )

    assert metadata["chapter"] == (
        "Patient Information"
    )

    assert metadata["section"] == (
        "Medical History"
    )

    assert metadata["subsection"] == (
        "Current Medications"
    )

    assert metadata["page"] == 3


# =====================================
# TEST 14: EXTRACT FROM RAW TEXT
# =====================================

def test_extract_from_text(sample_text):

    elements = MetadataExtractor.extract_from_text(
        text=sample_text,
        document_name="patient_report.pdf",
        page=1
    )

    assert len(elements) > 0

    assert all(
        element["document_name"]
        == "patient_report.pdf"
        for element in elements
    )


# =====================================
# TEST 15: CHAPTER PRESERVATION
# =====================================

def test_chapter_preservation(sample_text):

    elements = MetadataExtractor.extract_from_text(
        sample_text,
        "patient_report.pdf",
        page=1
    )

    medication = next(
        element
        for element in elements
        if "Metformin" in element["text"]
    )

    assert medication["chapter"] == (
        "Patient Information"
    )


# =====================================
# TEST 16: SECTION PRESERVATION
# =====================================

def test_section_preservation(sample_text):

    elements = MetadataExtractor.extract_from_text(
        sample_text,
        "patient_report.pdf",
        page=1
    )

    medication = next(
        element
        for element in elements
        if "Metformin" in element["text"]
    )

    assert medication["section"] == (
        "Medical History"
    )


# =====================================
# TEST 17: SUBSECTION PRESERVATION
# =====================================

def test_subsection_preservation(sample_text):

    elements = MetadataExtractor.extract_from_text(
        sample_text,
        "patient_report.pdf",
        page=1
    )

    medication = next(
        element
        for element in elements
        if "Metformin" in element["text"]
    )

    assert medication["subsection"] == (
        "Current Medications"
    )


# =====================================
# TEST 18: CHAPTER TRANSITION
# =====================================

def test_chapter_transition(sample_text):

    elements = MetadataExtractor.extract_from_text(
        sample_text,
        "patient_report.pdf",
        page=1
    )

    treatment = next(
        element
        for element in elements
        if "Follow-up recommended" in element["text"]
    )

    assert treatment["chapter"] == (
        "Treatment Plan"
    )

    assert treatment["section"] is None

    assert treatment["subsection"] is None


# =====================================
# TEST 19: SECTION TRANSITION
# =====================================

def test_section_transition(sample_text):

    elements = MetadataExtractor.extract_from_text(
        sample_text,
        "patient_report.pdf",
        page=1
    )

    lab_result = next(
        element
        for element in elements
        if "Blood Glucose" in element["text"]
    )

    assert lab_result["section"] == (
        "Laboratory Reports"
    )

    assert lab_result["subsection"] is None


# =====================================
# TEST 20: DOCX STRUCTURED ELEMENTS
# =====================================

def test_docx_structured_elements(docx_elements):

    elements = (
        MetadataExtractor.extract_from_elements(
            docx_elements
        )
    )

    assert len(elements) == 4

    assert elements[0]["element_type"] == "heading"

    assert elements[1]["heading_level"] == 2

    assert elements[2]["heading_level"] == 3


# =====================================
# TEST 21: DOCX HIERARCHY
# =====================================

def test_docx_hierarchy(docx_elements):

    elements = (
        MetadataExtractor.extract_from_elements(
            docx_elements
        )
    )

    paragraph = elements[-1]

    assert paragraph["chapter"] == (
        "Patient Information"
    )

    assert paragraph["section"] == (
        "Medical History"
    )

    assert paragraph["subsection"] == (
        "Current Medications"
    )


# =====================================
# TEST 22: PDF PAGE PRESERVATION
# =====================================

def test_pdf_page_preservation():

    pages = [
        {
            "document_name": "report.pdf",
            "page": 1,
            "text": (
                "1. Patient Information\n"
                "Patient Name: Rahul"
            )
        },
        {
            "document_name": "report.pdf",
            "page": 2,
            "text": (
                "1.1 Medical History\n"
                "Hypertension"
            )
        }
    ]

    elements = MetadataExtractor.extract_from_pages(
        pages
    )

    assert len(elements) == 4

    assert elements[0]["page"] == 1

    assert elements[1]["page"] == 1

    assert elements[2]["page"] == 2

    assert elements[3]["page"] == 2


# =====================================
# TEST 23: OCR METADATA PRESERVATION
# =====================================

def test_ocr_metadata_preservation():

    elements = [
        {
            "document_name": "scanned_report.pdf",
            "page": 1,
            "text": "Patient Name: Rahul",
            "ocr_performed": True,
            "ocr_confidence": 0.94,
            "text_blocks": [
                {
                    "text": "Patient Name: Rahul",
                    "confidence": 0.94
                }
            ]
        }
    ]

    result = (
        MetadataExtractor.extract_from_elements(
            elements
        )
    )

    assert result[0]["ocr_performed"] is True

    assert result[0]["ocr_confidence"] == 0.94

    assert len(result[0]["text_blocks"]) == 1


# =====================================
# TEST 24: DOCUMENT WITHOUT HEADINGS
# =====================================

def test_document_without_headings():

    text = """
Patient Name: Rahul
Blood Pressure: 120/80
Medication: Metformin 500 mg
"""

    elements = MetadataExtractor.extract_from_text(
        text,
        "plain_report.pdf"
    )

    assert len(elements) == 3

    assert all(
        element["chapter"] is None
        for element in elements
    )


# =====================================
# TEST 25: EMPTY DOCUMENT
# =====================================

def test_empty_document():

    elements = MetadataExtractor.extract_from_text(
        "",
        "empty.pdf"
    )

    assert elements == []


# =====================================
# TEST 26: INVALID RAW TEXT
# =====================================

def test_invalid_raw_text():

    with pytest.raises(TypeError):

        MetadataExtractor.extract_from_text(
            12345,
            "invalid.pdf"
        )


# =====================================
# TEST 27: INVALID ELEMENT COLLECTION
# =====================================

def test_invalid_element_collection():

    with pytest.raises(TypeError):

        MetadataExtractor.extract_from_elements(
            "invalid"
        )


# =====================================
# TEST 28: INVALID ELEMENT
# =====================================

def test_invalid_element():

    with pytest.raises(TypeError):

        MetadataExtractor.extract_from_elements(
            ["invalid"]
        )


# =====================================
# TEST 29: EMPTY ELEMENTS
# =====================================

def test_empty_elements():

    elements = (
        MetadataExtractor.extract_from_elements(
            []
        )
    )

    assert elements == []


# =====================================
# TEST 30: ELEMENT IDS
# =====================================

def test_element_ids():

    text = """
1. Patient Information
Patient Name: Rahul
1.1 Medical History
Hypertension
"""

    elements = MetadataExtractor.extract_from_text(
        text,
        "report.pdf"
    )

    element_ids = [
        element["element_id"]
        for element in elements
    ]

    assert element_ids == [1, 2, 3, 4]


# =====================================
# TEST 31: METADATA SUMMARY
# =====================================

def test_metadata_summary(sample_text):

    elements = MetadataExtractor.extract_from_text(
        sample_text,
        "patient_report.pdf",
        page=1
    )

    summary = (
        MetadataExtractor.get_metadata_summary(
            elements
        )
    )

    assert summary["total_elements"] == len(
        elements
    )

    assert summary["total_chapters"] == 2

    assert summary["total_sections"] == 2

    assert summary["total_subsections"] == 2

    assert summary["total_headings"] == 6

    assert summary["pages_processed"] == 1
# =====================================
# TEST 32: HEADING COUNT
# =====================================

def test_heading_count(sample_text):

    elements = MetadataExtractor.extract_from_text(
        sample_text,
        "patient_report.pdf",
        page=1
    )

    summary = (
        MetadataExtractor.get_metadata_summary(
            elements
        )
    )

    assert summary["total_headings"] == 6


# =====================================
# TEST 33: EMPTY METADATA SUMMARY
# =====================================

def test_empty_metadata_summary():

    summary = (
        MetadataExtractor.get_metadata_summary(
            []
        )
    )

    assert summary["total_elements"] == 0

    assert summary["total_headings"] == 0

    assert summary["total_chapters"] == 0

    assert summary["total_sections"] == 0

    assert summary["total_subsections"] == 0

    assert summary["pages_processed"] == 0


# =====================================
# TEST 34: PRESERVE DOCUMENT ORDER
# =====================================

def test_preserve_document_order():

    text = """
1. Patient Information
Patient Name: Rahul
1.1 Medical History
Hypertension
"""

    elements = MetadataExtractor.extract_from_text(
        text,
        "report.pdf"
    )

    assert elements[0]["text"] == (
        "1. Patient Information"
    )

    assert elements[1]["text"] == (
        "Patient Name: Rahul"
    )

    assert elements[2]["text"] == (
        "1.1 Medical History"
    )

    assert elements[3]["text"] == (
        "Hypertension"
    )


# =====================================
# TEST 35: PAGE METADATA DEFAULT
# =====================================

def test_page_metadata_default():

    elements = MetadataExtractor.extract_from_text(
        "Patient Information",
        "report.docx"
    )

    assert elements[0]["page"] is None