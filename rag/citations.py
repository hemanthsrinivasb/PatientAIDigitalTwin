"""
Checks on a generated answer before it is shown.

These are rule checks: every citation must point at a source that was
retrieved and still exists, and the numbers and medicine names in a claim must
appear in what it cites. Passing them does not prove a sentence is true.
"""
import re

from sqlalchemy import select

from database import get_session
from models.healthcare_document import HealthcareDocument
from models.repository_entities import DocumentChunk
from utils import drug_safety

INSUFFICIENT = (
    "The available documents do not contain sufficient information to "
    "answer this question.")

UNVERIFIED_MARK = " [not verified in the cited source]"

# [S1], [S1, S2] and [S1; S2]
CITATION = re.compile(r"\[\s*S\d+(?:\s*[,;]\s*S?\d+)*\s*\]")
# Numbers that are not part of a name such as HbA1c, B12 or SpO2.
NUMBER = re.compile(r"(?<![A-Za-z\d.])\d+(?:\.\d+)?")
DOSED_NAME = re.compile(
    r"\b([A-Z][a-z]{3,})\s+\d+(?:\.\d+)?\s*(?:mg|mcg|ml|g|units?|iu)\b")
# A full stop after a title ("Dr. Rao") does not end a sentence.
SENTENCE = re.compile(
    r"(?<=[.!?\]])(?<!\bDr\.)(?<!\bMr\.)(?<!\bMrs\.)(?<!\bMs\.)(?<!\bProf\.)"
    r"\s+(?=[A-Z*\-])")
KNOWN_MEDICINES = {
    name for members in drug_safety.FAMILIES.values() for name in members
} | {"metformin", "atorvastatin", "amlodipine", "paracetamol", "insulin",
     "losartan", "omeprazole", "pantoprazole", "levothyroxine", "warfarin"}


def refs_in(text):
    """Source references cited in a piece of text, in order."""
    found = []
    for match in CITATION.findall(text):
        for number in re.findall(r"\d+", match):
            if f"S{number}" not in found:
                found.append(f"S{number}")
    return found


def _numbers(text):
    values = set()
    for number in NUMBER.findall(text.replace(",", "")):
        values.add(number.rstrip("0").rstrip(".") if "." in number
                   else str(int(number)))
    return values


def _medicines(text):
    lowered = set(re.findall(r"[a-z]+", text.lower())) & KNOWN_MEDICINES
    return lowered | {name.lower() for name in DOSED_NAME.findall(text)}


def verify_source(source, patient_id):
    """True if a document chunk source still exists in an active document."""
    if source["type"] != "chunk":
        return True  # read from the database in this request
    with get_session() as session:
        chunk = session.get(DocumentChunk, source["chunk_id"])
        status = session.scalar(select(HealthcareDocument.status).where(
            HealthcareDocument.document_id == source["document_id"],
            HealthcareDocument.patient_id == patient_id))
        return (
            chunk is not None and status == "ACTIVE"
            and chunk.page_start == source["page_start"]
            and chunk.page_end == source["page_end"])


def check_claim(sentence, cited_sources):
    """Numbers and medicine names in the sentence that its sources lack."""
    evidence = " ".join(
        f"{s['title']} {s['text']} {s.get('section') or ''} {s.get('pages') or ''} "
        f"{s.get('date') or ''}" for s in cited_sources)
    claim = CITATION.sub(" ", sentence)
    claim = re.sub(r"^\s*(?:\d+[.)]|[-*•])\s+", "", claim)  # list markers
    missing = sorted(_numbers(claim) - _numbers(evidence))
    missing += sorted(
        name for name in _medicines(claim)
        if not re.search(rf"\b{re.escape(name)}\b", evidence, re.I))
    return missing


def validate(answer, sources, patient_id=None):
    """
    Returns {"answer", "cited": [refs], "warnings": [...], "status"} where
    status is "SUPPORTED", "PARTLY_VERIFIED", "INSUFFICIENT" or "WITHHELD".
    """
    text = (answer or "").strip()
    result = {"answer": text, "cited": [], "warnings": [], "status": "SUPPORTED"}
    if text.strip('"').rstrip(".") == INSUFFICIENT.rstrip("."):
        return {**result, "answer": INSUFFICIENT, "status": "INSUFFICIENT"}

    by_ref = {source["ref"]: source for source in sources}
    usable = {
        ref for ref in refs_in(text)
        if ref in by_ref and verify_source(by_ref[ref], patient_id)}

    invalid = [ref for ref in refs_in(text) if ref not in usable]
    if invalid:
        result["warnings"].append(
            "Removed citations that do not match a retrieved source: "
            + ", ".join(invalid))

    def keep_usable(match):
        refs = [ref for ref in refs_in(match[0]) if ref in usable]
        return "".join(f"[{ref}]" for ref in refs)

    text = CITATION.sub(keep_usable, text)

    if not usable:
        result.update(answer=INSUFFICIENT, status="WITHHELD")
        result["warnings"].append(
            "The model's answer cited no retrieved source, so it is not shown.")
        return result

    lines, unsupported, uncited = [], 0, 0
    for line in text.splitlines():
        sentences = []
        for sentence in SENTENCE.split(line):
            refs = refs_in(sentence)
            stripped = sentence.strip()
            if refs:
                missing = check_claim(sentence, [by_ref[ref] for ref in refs])
                if missing:
                    unsupported += 1
                    sentence = sentence.rstrip() + UNVERIFIED_MARK
            elif (len(stripped.split()) > 3 and not stripped.endswith(":")
                    and stripped.rstrip(".") != INSUFFICIENT.rstrip(".")):
                uncited += 1
                sentence = sentence.rstrip() + " [no source cited]"
            sentences.append(sentence)
        lines.append(" ".join(sentences))

    result["answer"] = "\n".join(lines)
    result["cited"] = [ref for ref in refs_in(result["answer"])]
    if unsupported:
        result["warnings"].append(
            f"{unsupported} statement(s) contain values or medicine names that "
            "are not in the cited source.")
    if uncited:
        result["warnings"].append(f"{uncited} statement(s) have no citation.")
    if unsupported or uncited or invalid:
        result["status"] = "PARTLY_VERIFIED"
    return result
