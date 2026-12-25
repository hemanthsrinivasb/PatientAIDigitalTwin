"""Values read from documents, their review by a clinician, and the resulting facts."""
import json
from datetime import date

from sqlalchemy import select

from app.models.web import ClinicalFact, ExtractionReview
from database import get_session
from models.ehr_entities import ClinicalExtraction
from rag.knowledge_repository import KnowledgeRepository, _record
from repository.extraction_repository import ExtractionRepository, _stored_lists

SINGULAR = {"diagnoses": "diagnosis", "medications": "medication", "labs": "lab",
            "vitals": "vital", "allergies": "allergy", "followups": "followup",
            "referrals": "referral"}
CATEGORIES = (*SINGULAR.values(), "finding", "history")
EXPECTED = {"medications": ("dosage", "frequency"), "labs": ("unit", "reference_range", "date"),
            "vitals": ("unit",), "diagnoses": ("date",), "followups": ("date",)}


def parse_date(value):
    try:
        return date.fromisoformat(str(value)[:10]) if value else None
    except ValueError:
        return None


def confidence(category, item, method, document_type):
    """A completeness indicator, not a probability: how well the document supports the item."""
    expected = EXPECTED.get(category, ())
    missing = [name.replace("_", " ") for name in expected if not item.get(name)]
    score = 0.9 - 0.12 * len(missing)
    reasons = ["Quoted from the document"]
    if missing:
        reasons.append(f"Not printed or not read: {', '.join(missing)}")
    if str(document_type).lower() in ("image", "png", "jpg", "jpeg", "tif", "tiff", "bmp"):
        score -= 0.2
        reasons.append("Read from an image, so check for misread characters")
    reasons.append("Found by a language model" if str(method).startswith("llm")
                   else "Found by pattern matching")
    level = "HIGH" if score >= 0.85 else "MEDIUM" if score >= 0.65 else "LOW"
    return {"level": level, "score": round(max(score, 0.1), 2), "reasons": reasons}


def extracted_items(patient_id, pending_only=True):
    items = []
    for extraction in ExtractionRepository.get_for_patient(patient_id, include_rejected=True):
        for category, label in SINGULAR.items():
            for item in extraction[category]:
                state = item.get("verification")
                if pending_only and state in ("VERIFIED", "REJECTED"):
                    continue
                suffix = str(extraction["document_name"]).rsplit(".", 1)[-1]
                items.append({
                    "extraction_id": extraction["extraction_id"], "category": category,
                    "label": label, "index": item["index"],
                    "name": item.get("name") or item.get("text"),
                    "values": {k: v for k, v in item.items() if v not in (None, "") and k not in (
                        "quote", "chunk_id", "index", "verification", "name", "text")},
                    "quote": item.get("quote"), "status": state or "UNREVIEWED",
                    "document_id": extraction["document_id"],
                    "document_name": extraction["document_name"],
                    "uploaded_at": extraction["uploaded_at"],
                    "confidence": confidence(category, item, extraction["method"], suffix)})
    return items


def review(db, user, patient_id, extraction_id, category, index, decision, name=None,
           values=None, note=None):
    """Record a clinician's decision; approval creates the authoritative fact."""
    record = db.scalar(select(ClinicalExtraction).where(
        ClinicalExtraction.extraction_id == extraction_id,
        ClinicalExtraction.patient_id == patient_id).with_for_update())
    if record is None or category not in SINGULAR:
        raise LookupError("Extracted value not found. The document may have been processed again.")
    lists, medications, measured, rest = _stored_lists(record)
    if not 0 <= index < len(lists[category]):
        raise LookupError("Extracted value not found. The document may have been processed again.")
    item = lists[category][index]
    if item.get("verification") in ("VERIFIED", "REJECTED"):
        raise ValueError("This value has already been reviewed.")
    fact = None
    if decision != "REJECTED":
        details = {k: v for k, v in item.items()
                   if v not in (None, "") and k not in ("quote", "chunk_id", "verification",
                                                        "name", "text", "date")}
        observed = parse_date((values or {}).get("date") or item.get("date"))
        if values:
            details.update({k: v for k, v in values.items() if k != "date"})
        fact = ClinicalFact(
            patient_id=patient_id, category=SINGULAR[category],
            name=(name or item.get("name") or item.get("text"))[:500], details=details,
            observed_on=observed, source="DOCUMENT", document_id=record.document_id,
            quote=item.get("quote"), recorded_by=user.user_id)
        db.add(fact)
        db.flush()
    item["verification"] = "REJECTED" if decision == "REJECTED" else "VERIFIED"
    record.medications_json = json.dumps(medications)
    record.lab_values_json = json.dumps(measured)
    record.procedures_json = json.dumps(rest)
    original = {k: v for k, v in item.items() if k != "verification"}
    db.add(ExtractionReview(
        patient_id=patient_id, document_id=record.document_id, category=category,
        original=original, decision=decision, fact_id=fact.fact_id if fact else None,
        note=note, reviewed_by=user.user_id))
    return fact


def fact_records(patient_id):
    """Verified facts as copilot sources."""
    with get_session() as session:
        rows = session.scalars(select(ClinicalFact).where(
            ClinicalFact.patient_id == patient_id, ClinicalFact.status == "ACTIVE")).all()
    kinds = {"finding": "consultation", "history": "patient"}
    return [_record(kinds.get(f.category, f"extracted_{f.category}"), f"fact-{f.fact_id}",
                    f"Clinician-verified {f.category}", f.observed_on or f.created_at, patient_id,
                    name=f.name, **{k: v for k, v in f.details.items() if k not in ("name", "date")})
            for f in rows]


if fact_records not in KnowledgeRepository.extra_sources:
    KnowledgeRepository.extra_sources.append(fact_records)
