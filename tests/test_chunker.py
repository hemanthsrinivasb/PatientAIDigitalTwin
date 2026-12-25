# tests/test_chunker.py

"""
Document Chunker Unit Tests
AI Patient Digital Twin Platform - Sprint 2

Tests:
- Semantic grouping
- Sliding window chunking
- Chunk overlap
- Chunk size limits
- Hierarchy preservation
- Page metadata
- Chunk IDs
- JSON output
- Invalid configurations
- Chunking statistics

Uses synthetic healthcare content.
"""

import json

import pytest

from data_processing.chunker import DocumentChunker


# =====================================
# FIXTURE: SAMPLE STRUCTURED ELEMENTS
# =====================================

@pytest.fixture
def sample_elements():

    return [
        {
            "document_name": "medical_report.pdf",
            "page": 1,
            "chapter": "Patient Information",
            "section": None,
            "subsection": None,
            "text": "1. Patient Information",
            "element_type": "heading"
        },
        {
            "document_name": "medical_report.pdf",
            "page": 1,
            "chapter": "Patient Information",
            "section": "Medical History",
            "subsection": None,
            "text": "1.1 Medical History",
            "element_type": "heading"
        },
        {
            "document_name": "medical_report.pdf",
            "page": 1,
            "chapter": "Patient Information",
            "section": "Medical History",
            "subsection": "Current Medications",
            "text": "1.1.1 Current Medications",
            "element_type": "heading"
        },
        {
            "document_name": "medical_report.pdf",
            "page": 1,
            "chapter": "Patient Information",
            "section": "Medical History",
            "subsection": "Current Medications",
            "text": "Metformin 500 mg twice daily.",
            "element_type": "paragraph"
        },
        {
            "document_name": "medical_report.pdf",
            "page": 2,
            "chapter": "Patient Information",
            "section": "Medical History",
            "subsection": "Current Medications",
            "text": "Continue medication as prescribed.",
            "element_type": "paragraph"
        },
        {
            "document_name": "medical_report.pdf",
            "page": 2,
            "chapter": "Patient Information",
            "section": "Medical History",
            "subsection": "Allergies",
            "text": "1.1.2 Allergies",
            "element_type": "heading"
        },
        {
            "document_name": "medical_report.pdf",
            "page": 2,
            "chapter": "Patient Information",
            "section": "Medical History",
            "subsection": "Allergies",
            "text": "No known drug allergies.",
            "element_type": "paragraph"
        },
        {
            "document_name": "medical_report.pdf",
            "page": 3,
            "chapter": "Treatment Plan",
            "section": None,
            "subsection": None,
            "text": "2. Treatment Plan",
            "element_type": "heading"
        },
        {
            "document_name": "medical_report.pdf",
            "page": 3,
            "chapter": "Treatment Plan",
            "section": None,
            "subsection": None,
            "text": "Follow-up recommended after 30 days.",
            "element_type": "paragraph"
        }
    ]


# =====================================
# TEST 1: VALID CONFIGURATION
# =====================================

def test_valid_configuration():

    DocumentChunker.validate_config(
        chunk_size=1000,
        overlap=200
    )


# =====================================
# TEST 2: INVALID CHUNK SIZE
# =====================================

@pytest.mark.parametrize(
    "chunk_size",
    [0, -1, -100, True, 1.5]
)
def test_invalid_chunk_size(chunk_size):

    with pytest.raises(ValueError):

        DocumentChunker.validate_config(
            chunk_size,
            0
        )


# =====================================
# TEST 3: INVALID OVERLAP
# =====================================

@pytest.mark.parametrize(
    "overlap",
    [-1, -100, True, 1.5]
)
def test_invalid_overlap(overlap):

    with pytest.raises(ValueError):

        DocumentChunker.validate_config(
            1000,
            overlap
        )


# =====================================
# TEST 4: OVERLAP EQUALS CHUNK SIZE
# =====================================

def test_overlap_equals_chunk_size():

    with pytest.raises(ValueError):

        DocumentChunker.validate_config(
            500,
            500
        )


# =====================================
# TEST 5: OVERLAP EXCEEDS CHUNK SIZE
# =====================================

def test_overlap_exceeds_chunk_size():

    with pytest.raises(ValueError):

        DocumentChunker.validate_config(
            500,
            600
        )


# =====================================
# TEST 6: SENTENCE SPLITTING
# =====================================

def test_sentence_splitting():

    text = (
        "The patient has hypertension. "
        "Medication was prescribed. "
        "Follow-up is recommended."
    )

    sentences = DocumentChunker.split_sentences(
        text
    )

    assert len(sentences) == 3

    assert sentences[0] == (
        "The patient has hypertension."
    )


# =====================================
# TEST 7: MEDICAL ABBREVIATIONS
# =====================================

def test_medical_abbreviations():

    text = (
        "Dr. Kumar examined the patient. "
        "The patient is stable."
    )

    sentences = DocumentChunker.split_sentences(
        text
    )

    assert len(sentences) == 2

    assert sentences[0].startswith(
        "Dr. Kumar"
    )


# =====================================
# TEST 8: EMPTY SENTENCE INPUT
# =====================================

def test_empty_sentence_input():

    assert DocumentChunker.split_sentences(
        ""
    ) == []


# =====================================
# TEST 9: INVALID SENTENCE INPUT
# =====================================

def test_invalid_sentence_input():

    with pytest.raises(TypeError):

        DocumentChunker.split_sentences(
            12345
        )


# =====================================
# TEST 10: SHORT TEXT
# =====================================

def test_short_text_chunking():

    text = "Patient has mild hypertension."

    chunks = (
        DocumentChunker.sliding_window_chunking(
            text,
            chunk_size=100,
            overlap=20
        )
    )

    assert chunks == [text]


# =====================================
# TEST 11: LONG TEXT CHUNKING
# =====================================

def test_long_text_chunking():

    text = "Medical information. " * 100

    chunks = (
        DocumentChunker.sliding_window_chunking(
            text,
            chunk_size=200,
            overlap=40
        )
    )

    assert len(chunks) > 1

    assert all(
        len(chunk) <= 200
        for chunk in chunks
    )


# =====================================
# TEST 12: CHUNK OVERLAP
# =====================================

def test_chunk_overlap():

    text = " ".join(
        f"word{i}"
        for i in range(100)
    )

    chunks = (
        DocumentChunker.sliding_window_chunking(
            text,
            chunk_size=100,
            overlap=30
        )
    )

    assert len(chunks) > 1

    first_words = set(
        chunks[0].split()
    )

    second_words = set(
        chunks[1].split()
    )

    assert first_words.intersection(
        second_words
    )


# =====================================
# TEST 13: ZERO OVERLAP
# =====================================

def test_zero_overlap():

    text = " ".join(
        f"word{i}"
        for i in range(100)
    )

    chunks = (
        DocumentChunker.sliding_window_chunking(
            text,
            chunk_size=100,
            overlap=0
        )
    )

    assert len(chunks) > 1

    assert all(
        len(chunk) <= 100
        for chunk in chunks
    )


# =====================================
# TEST 14: SPLIT LONG TEXT
# =====================================

def test_split_long_text():

    text = "Healthcare document processing " * 20

    pieces = DocumentChunker.split_long_text(
        text,
        max_size=100
    )

    assert len(pieces) > 1

    assert all(
        len(piece) <= 100
        for piece in pieces
    )


# =====================================
# TEST 15: LONG WORD
# =====================================

def test_extremely_long_word():

    text = "A" * 250

    pieces = DocumentChunker.split_long_text(
        text,
        max_size=100
    )

    assert len(pieces) == 3

    assert all(
        len(piece) <= 100
        for piece in pieces
    )


# =====================================
# TEST 16: SEMANTIC GROUPING
# =====================================

def test_semantic_grouping(sample_elements):

    groups = DocumentChunker.semantic_chunking(
        sample_elements
    )

    assert len(groups) == 5


# =====================================
# TEST 17: MEDICATION GROUPING
# =====================================

def test_medication_grouping(sample_elements):

    groups = DocumentChunker.semantic_chunking(
        sample_elements
    )

    medication_group = next(
        group
        for group in groups
        if group["subsection"] == "Current Medications"
    )

    assert "Metformin 500 mg" in medication_group["text"]

    assert "Continue medication" in medication_group["text"]


# =====================================
# TEST 18: ALLERGY GROUPING
# =====================================

def test_allergy_grouping(sample_elements):

    groups = DocumentChunker.semantic_chunking(
        sample_elements
    )

    allergy_group = next(
        group
        for group in groups
        if group["subsection"] == "Allergies"
    )

    assert "No known drug allergies" in (
        allergy_group["text"]
    )


# =====================================
# TEST 19: PAGE PRESERVATION
# =====================================

def test_page_preservation(sample_elements):

    groups = DocumentChunker.semantic_chunking(
        sample_elements
    )

    medication_group = next(
        group
        for group in groups
        if group["subsection"] == "Current Medications"
    )

    assert medication_group["source_pages"] == [
        1, 2
    ]


# =====================================
# TEST 20: DOCUMENT NAME
# =====================================

def test_document_name(sample_elements):

    chunks = DocumentChunker.create_chunks(
        sample_elements,
        chunk_size=500,
        overlap=100
    )

    assert all(
        chunk["document_name"] == "medical_report.pdf"
        for chunk in chunks
    )


# =====================================
# TEST 21: CHUNK IDS
# =====================================

def test_chunk_ids(sample_elements):

    chunks = DocumentChunker.create_chunks(
        sample_elements,
        chunk_size=500,
        overlap=100
    )

    chunk_ids = [
        chunk["chunk_id"]
        for chunk in chunks
    ]

    assert chunk_ids == list(
        range(1, len(chunks) + 1)
    )


# =====================================
# TEST 22: HIERARCHY PRESERVATION
# =====================================

def test_hierarchy_preservation(sample_elements):

    chunks = DocumentChunker.create_chunks(
        sample_elements,
        chunk_size=500,
        overlap=100
    )

    medication_chunk = next(
        chunk
        for chunk in chunks
        if chunk["subsection"] == "Current Medications"
    )

    assert medication_chunk["chapter"] == (
        "Patient Information"
    )

    assert medication_chunk["section"] == (
        "Medical History"
    )

    assert medication_chunk["subsection"] == (
        "Current Medications"
    )


# =====================================
# TEST 23: CHUNK TEXT
# =====================================

def test_chunk_text(sample_elements):

    chunks = DocumentChunker.create_chunks(
        sample_elements,
        chunk_size=500,
        overlap=100
    )

    assert all(
        chunk["chunk_text"].strip()
        for chunk in chunks
    )


# =====================================
# TEST 24: CHARACTER COUNT
# =====================================

def test_character_count(sample_elements):

    chunks = DocumentChunker.create_chunks(
        sample_elements,
        chunk_size=500,
        overlap=100
    )

    assert all(
        chunk["character_count"]
        == len(chunk["chunk_text"])
        for chunk in chunks
    )


# =====================================
# TEST 25: CHUNK INDEX
# =====================================

def test_chunk_index(sample_elements):

    chunks = DocumentChunker.create_chunks(
        sample_elements,
        chunk_size=500,
        overlap=100
    )

    assert all(
        chunk["chunk_index"] >= 1
        for chunk in chunks
    )


# =====================================
# TEST 26: EMPTY ELEMENTS
# =====================================

def test_empty_elements():

    chunks = DocumentChunker.create_chunks(
        [],
        chunk_size=500,
        overlap=100
    )

    assert chunks == []


# =====================================
# TEST 27: INVALID ELEMENT COLLECTION
# =====================================

def test_invalid_element_collection():

    with pytest.raises(TypeError):

        DocumentChunker.semantic_chunking(
            "invalid"
        )


# =====================================
# TEST 28: INVALID ELEMENT
# =====================================

def test_invalid_element():

    with pytest.raises(TypeError):

        DocumentChunker.semantic_chunking(
            ["invalid"]
        )


# =====================================
# TEST 29: INVALID ELEMENT TEXT
# =====================================

def test_invalid_element_text():

    with pytest.raises(TypeError):

        DocumentChunker.semantic_chunking(
            [{"text": 12345}]
        )


# =====================================
# TEST 30: SAVE CHUNKS AS JSON
# =====================================

def test_save_chunks_json(
    sample_elements,
    tmp_path
):

    chunks = DocumentChunker.create_chunks(
        sample_elements,
        chunk_size=500,
        overlap=100
    )

    output_path = tmp_path / "chunks.json"

    saved_path = DocumentChunker.save_chunks(
        chunks,
        str(output_path)
    )

    assert output_path.exists()

    assert saved_path == str(
        output_path.resolve()
    )

    with output_path.open(
        "r",
        encoding="utf-8"
    ) as file:

        saved_chunks = json.load(file)

    assert saved_chunks == chunks


# =====================================
# TEST 31: CHUNKING SUMMARY
# =====================================

def test_chunking_summary(sample_elements):

    chunks = DocumentChunker.create_chunks(
        sample_elements,
        chunk_size=500,
        overlap=100
    )

    summary = (
        DocumentChunker.get_chunking_summary(
            chunks
        )
    )

    assert summary["total_chunks"] == len(
        chunks
    )

    assert summary["total_characters"] > 0

    assert summary["largest_chunk"] >= (
        summary["smallest_chunk"]
    )


# =====================================
# TEST 32: EMPTY CHUNKING SUMMARY
# =====================================

def test_empty_chunking_summary():

    summary = (
        DocumentChunker.get_chunking_summary(
            []
        )
    )

    assert summary["total_chunks"] == 0

    assert summary["total_characters"] == 0

    assert summary["average_chunk_size"] == 0


# =====================================
# TEST 33: PRESERVE MEDICAL VALUES
# =====================================

def test_preserve_medical_values():

    elements = [
        {
            "document_name": "lab_report.pdf",
            "page": 1,
            "chapter": "Laboratory Results",
            "section": None,
            "subsection": None,
            "text": (
                "Blood Pressure: 120/80 mmHg. "
                "Glucose: 110 mg/dL. "
                "Medication: Metformin 500 mg."
            )
        }
    ]

    chunks = DocumentChunker.create_chunks(
        elements,
        chunk_size=500,
        overlap=100
    )

    text = chunks[0]["chunk_text"]

    assert "120/80 mmHg" in text

    assert "110 mg/dL" in text

    assert "Metformin 500 mg" in text


# =====================================
# TEST 34: MULTIPLE DOCUMENTS
# =====================================

def test_multiple_documents():

    elements = [
        {
            "document_name": "report_a.pdf",
            "chapter": "Medical History",
            "section": None,
            "subsection": None,
            "page": 1,
            "text": "Patient A information."
        },
        {
            "document_name": "report_b.pdf",
            "chapter": "Medical History",
            "section": None,
            "subsection": None,
            "page": 1,
            "text": "Patient B information."
        }
    ]

    groups = DocumentChunker.semantic_chunking(
        elements
    )

    assert len(groups) == 2

    assert groups[0]["document_name"] == "report_a.pdf"

    assert groups[1]["document_name"] == "report_b.pdf"


# =====================================
# TEST 35: COMPATIBILITY ALIAS
# =====================================

def test_chunker_alias():

    from data_processing.chunker import Chunker

    assert Chunker is DocumentChunker