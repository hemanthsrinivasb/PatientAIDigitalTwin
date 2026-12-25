# tests/test_cleaner.py

"""
Text Cleaner Unit Tests
AI Patient Digital Twin Platform - Sprint 2

Tests:
- Unicode normalization
- Line-ending normalization
- Control character removal
- Whitespace normalization
- Blank-line handling
- Page-number removal
- Medical symbol preservation
- Clinical data preservation
- Document metadata preservation
- PDF page cleaning
- Invalid input handling
- Cleaning statistics

No actual patient data required.
"""

import pytest

from data_processing.cleaner import TextCleaner


# =====================================
# TEST 1: UNICODE NORMALIZATION
# =====================================

def test_unicode_normalization():

    text = "Cafe\u0301"

    result = TextCleaner.normalize_unicode(text)

    assert result == "Café"


# =====================================
# TEST 2: WINDOWS LINE ENDINGS
# =====================================

def test_windows_line_endings():

    text = "Patient Name\r\nDiagnosis\r\nMedication"

    result = TextCleaner.normalize_line_endings(
        text
    )

    assert result == (
        "Patient Name\nDiagnosis\nMedication"
    )


# =====================================
# TEST 3: OLD MAC LINE ENDINGS
# =====================================

def test_old_mac_line_endings():

    text = "Patient\rDiagnosis\rMedication"

    result = TextCleaner.normalize_line_endings(
        text
    )

    assert result == (
        "Patient\nDiagnosis\nMedication"
    )


# =====================================
# TEST 4: REMOVE CONTROL CHARACTERS
# =====================================

def test_remove_control_characters():

    text = "Patient\x00Name\x08Rahul"

    result = TextCleaner.remove_control_characters(
        text
    )

    assert result == "PatientNameRahul"


# =====================================
# TEST 5: PRESERVE NEWLINES AND TABS
# =====================================

def test_preserve_newlines_and_tabs():

    text = "Patient\tName\nRahul"

    result = TextCleaner.remove_control_characters(
        text
    )

    assert result == text


# =====================================
# TEST 6: REMOVE DUPLICATE SPACES
# =====================================

def test_duplicate_spaces():

    text = "Patient    Name:    Rahul"

    result = TextCleaner.normalize_whitespace(
        text
    )

    assert result == "Patient Name: Rahul"


# =====================================
# TEST 7: NORMALIZE TABS
# =====================================

def test_normalize_tabs():

    text = "Patient\t\tName"

    result = TextCleaner.normalize_whitespace(
        text
    )

    assert result == "Patient Name"


# =====================================
# TEST 8: REMOVE EXCESSIVE BLANK LINES
# =====================================

def test_remove_excessive_blank_lines():

    text = "Patient\n\n\n\nDiagnosis"

    result = TextCleaner.remove_extra_blank_lines(
        text
    )

    assert result == "Patient\n\nDiagnosis"


# =====================================
# TEST 9: PRESERVE PARAGRAPH BOUNDARIES
# =====================================

def test_preserve_paragraph_boundaries():

    text = (
        "Patient Information\n\n"
        "Medical History\n\n"
        "Current Medications"
    )

    result = TextCleaner.clean(text)

    assert result == text


# =====================================
# TEST 10: REMOVE PAGE NUMBER
# =====================================

def test_remove_page_number():

    text = (
        "Page 1\n"
        "Patient Information\n"
        "Page 2 of 10"
    )

    result = TextCleaner.clean(
        text,
        remove_page_numbers=True
    )

    assert "Page 1" not in result

    assert "Page 2 of 10" not in result

    assert "Patient Information" in result


# =====================================
# TEST 11: PRESERVE PAGE NUMBERS BY DEFAULT
# =====================================

def test_preserve_page_numbers_by_default():

    text = "Page 1\nPatient Information"

    result = TextCleaner.clean(text)

    assert "Page 1" in result


# =====================================
# TEST 12: PRESERVE MEDICAL SYMBOLS
# =====================================

def test_preserve_medical_symbols():

    text = (
        "Temperature: 37.5°C\n"
        "Dosage: 250 µg\n"
        "Reference: ≤ 140 mg/dL\n"
        "Result: ≥ 100 mg/dL\n"
        "Variation: ± 2%"
    )

    result = TextCleaner.clean(text)

    assert "37.5°C" in result

    assert "250 µg" in result

    assert "≤ 140 mg/dL" in result

    assert "≥ 100 mg/dL" in result

    assert "± 2%" in result


# =====================================
# TEST 13: PRESERVE MEDICATION DOSAGES
# =====================================

def test_preserve_medication_dosages():

    text = (
        "Medication: Metformin 500 mg\n"
        "Frequency: Twice Daily\n"
        "Duration: 30 days"
    )

    result = TextCleaner.clean(text)

    assert "Metformin 500 mg" in result

    assert "Twice Daily" in result

    assert "30 days" in result


# =====================================
# TEST 14: PRESERVE CLINICAL VALUES
# =====================================

def test_preserve_clinical_values():

    text = (
        "Blood Pressure: 120/80 mmHg\n"
        "Glucose: 110 mg/dL\n"
        "Hemoglobin: 13.5 g/dL"
    )

    result = TextCleaner.clean(text)

    assert "120/80 mmHg" in result

    assert "110 mg/dL" in result

    assert "13.5 g/dL" in result


# =====================================
# TEST 15: PRESERVE HEADINGS
# =====================================

def test_preserve_headings():

    text = (
        "1. Patient Information\n"
        "1.1 Medical History\n"
        "1.1.1 Current Medications"
    )

    result = TextCleaner.clean(text)

    assert "1. Patient Information" in result

    assert "1.1 Medical History" in result

    assert "1.1.1 Current Medications" in result


# =====================================
# TEST 16: CLEAN COMPLETE TEXT
# =====================================

def test_complete_text_cleaning():

    text = (
        "\r\n"
        "Patient    Name:   Rahul\r\n"
        "\r\n"
        "\r\n"
        "\r\n"
        "Medication:   Metformin 500 mg\x00"
    )

    result = TextCleaner.clean(text)

    expected = (
        "Patient Name: Rahul\n\n"
        "Medication: Metformin 500 mg"
    )

    assert result == expected


# =====================================
# TEST 17: EMPTY TEXT
# =====================================

def test_empty_text():

    assert TextCleaner.clean("") == ""


# =====================================
# TEST 18: WHITESPACE-ONLY TEXT
# =====================================

def test_whitespace_only_text():

    assert TextCleaner.clean(
        "   \n\n\t   "
    ) == ""


# =====================================
# TEST 19: INVALID TEXT TYPE
# =====================================

def test_invalid_text_type():

    with pytest.raises(TypeError):

        TextCleaner.clean(12345)


# =====================================
# TEST 20: CLEAN DOCUMENT ELEMENT
# =====================================

def test_clean_document_element():

    element = {
        "document_name": "patient_report.pdf",
        "page": 2,
        "text": "Patient    Name:   Rahul",
        "chapter": "Patient Information",
        "section": "Demographics",
        "element_type": "paragraph"
    }

    result = TextCleaner.clean_element(
        element
    )

    assert result["text"] == (
        "Patient Name: Rahul"
    )

    assert result["page"] == 2

    assert result["chapter"] == (
        "Patient Information"
    )

    assert result["section"] == "Demographics"

    assert result["character_count"] == len(
        result["text"]
    )


# =====================================
# TEST 21: ORIGINAL ELEMENT UNCHANGED
# =====================================

def test_original_element_unchanged():

    element = {
        "text": "Patient    Name"
    }

    result = TextCleaner.clean_element(
        element
    )

    assert element["text"] == (
        "Patient    Name"
    )

    assert result["text"] == (
        "Patient Name"
    )


# =====================================
# TEST 22: CLEAN MULTIPLE ELEMENTS
# =====================================

def test_clean_multiple_elements():

    elements = [
        {
            "text": "Patient    Name",
            "page": 1
        },
        {
            "text": "   ",
            "page": 1
        },
        {
            "text": "Blood   Pressure",
            "page": 2
        }
    ]

    result = TextCleaner.clean_elements(
        elements
    )

    assert len(result) == 2

    assert result[0]["text"] == (
        "Patient Name"
    )

    assert result[1]["text"] == (
        "Blood Pressure"
    )


# =====================================
# TEST 23: PRESERVE EMPTY PDF PAGES
# =====================================

def test_preserve_empty_pdf_pages():

    pages = [
        {
            "page": 1,
            "text": "Patient Information"
        },
        {
            "page": 2,
            "text": ""
        },
        {
            "page": 3,
            "text": "Medical History"
        }
    ]

    result = TextCleaner.clean_pages(
        pages
    )

    assert len(result) == 3

    assert result[1]["page"] == 2

    assert result[1]["text"] == ""


# =====================================
# TEST 24: PRESERVE OCR METADATA
# =====================================

def test_preserve_ocr_metadata():

    element = {
        "document_name": "scanned_report.pdf",
        "page": 1,
        "text": "Patient    Report",
        "ocr_performed": True,
        "ocr_confidence": 0.95,
        "text_blocks": [
            {
                "text": "Patient Report",
                "confidence": 0.95
            }
        ]
    }

    result = TextCleaner.clean_element(
        element
    )

    assert result["ocr_performed"] is True

    assert result["ocr_confidence"] == 0.95

    assert len(result["text_blocks"]) == 1


# =====================================
# TEST 25: INVALID ELEMENT
# =====================================

def test_invalid_element():

    with pytest.raises(TypeError):

        TextCleaner.clean_element(
            "invalid"
        )


# =====================================
# TEST 26: INVALID ELEMENTS COLLECTION
# =====================================

def test_invalid_elements_collection():

    with pytest.raises(TypeError):

        TextCleaner.clean_elements(
            "not a list"
        )


# =====================================
# TEST 27: CLEANING SUMMARY
# =====================================

def test_cleaning_summary():

    original = "Patient    Name"

    cleaned = "Patient Name"

    result = TextCleaner.get_cleaning_summary(
        original,
        cleaned
    )

    assert result["original_characters"] == len(
        original
    )

    assert result["cleaned_characters"] == len(
        cleaned
    )

    assert result["removed_characters"] == 3

    assert result["reduction_percentage"] > 0


# =====================================
# TEST 28: EMPTY CLEANING SUMMARY
# =====================================

def test_empty_cleaning_summary():

    result = TextCleaner.get_cleaning_summary(
        "",
        ""
    )

    assert result["original_characters"] == 0

    assert result["cleaned_characters"] == 0

    assert result["removed_characters"] == 0

    assert result["reduction_percentage"] == 0.0


# =====================================
# TEST 29: INVALID PAGE COLLECTION
# =====================================

def test_invalid_page_collection():

    with pytest.raises(TypeError):

        TextCleaner.clean_pages(
            "invalid"
        )


# =====================================
# TEST 30: PRESERVE DOCUMENT HIERARCHY
# =====================================

def test_preserve_document_hierarchy():

    element = {
        "document_name": "medical_handbook.docx",
        "element_type": "paragraph",
        "heading_level": None,
        "chapter": "Patient Information",
        "section": "Medical History",
        "subsection": "Current Medications",
        "page": None,
        "text": "Metformin    500 mg"
    }

    result = TextCleaner.clean_element(
        element
    )

    assert result["chapter"] == (
        "Patient Information"
    )

    assert result["section"] == (
        "Medical History"
    )

    assert result["subsection"] == (
        "Current Medications"
    )

    assert result["page"] is None

    assert result["text"] == (
        "Metformin 500 mg"
    )