"""Persistence for fields extracted from patient documents."""
import json
from datetime import datetime, timezone

from sqlalchemy import delete, select

from database import get_session
from models.ehr_entities import ClinicalExtraction
from models.healthcare_document import HealthcareDocument


CATEGORIES = ("diagnoses", "allergies", "medications", "labs", "vitals",
              "followups", "referrals")


def _identity(category, item):
    return (category, item.get("name"), item.get("value"), item.get("text"),
            item.get("quote"))


def _stored_lists(record):
    """One row's item lists as {category: list}, plus the three JSON holders."""
    values = json.loads(record.lab_values_json or "{}")
    rest = json.loads(record.procedures_json or "{}")
    medications = json.loads(record.medications_json or "[]")
    lists = {c: (medications if c == "medications" else
                 values.setdefault(c, []) if c in ("labs", "vitals") else
                 rest.setdefault(c, []))
             for c in CATEGORIES}
    return lists, medications, values, rest


class ExtractionRepository:

    @staticmethod
    def save(document_id, patient_id, extraction):
        """
        Replace the extraction for one document in a single transaction.
        The patient's confirm/reject decisions survive for identical items.
        """
        extraction = {**extraction}
        with get_session() as session:
            decided = {}
            for record in session.scalars(select(ClinicalExtraction).where(
                    ClinicalExtraction.document_id == document_id)):
                for category, items in _stored_lists(record)[0].items():
                    for item in items:
                        if item.get("verification"):
                            decided[_identity(category, item)] = item["verification"]
        for category in CATEGORIES:
            extraction[category] = [
                {**item, "verification": decided[_identity(category, item)]}
                if _identity(category, item) in decided else item
                for item in extraction.get(category, [])]

        rest = {key: extraction.get(key, []) for key in
                ("diagnoses", "allergies", "followups", "referrals")}
        rest["method"] = extraction.get("method")
        rest["report_date"] = extraction.get("report_date")

        with get_session() as session:
            with session.begin():
                session.execute(delete(ClinicalExtraction).where(
                    ClinicalExtraction.document_id == document_id))
                session.add(ClinicalExtraction(
                    document_id=document_id,
                    patient_id=patient_id,
                    diagnosis="; ".join(
                        item["name"] for item in extraction.get("diagnoses", [])) or None,
                    medications_json=json.dumps(extraction.get("medications", [])),
                    lab_values_json=json.dumps({
                        "labs": extraction.get("labs", []),
                        "vitals": extraction.get("vitals", [])}),
                    procedures_json=json.dumps(rest),
                    extracted_at=datetime.now(timezone.utc).replace(tzinfo=None)))

    @staticmethod
    def get_for_patient(patient_id, include_rejected=False):
        """
        Extractions of the patient's ACTIVE documents only. Each item has an
        "index" (its stored position); rejected items are left out.
        """
        with get_session() as session:
            rows = session.execute(
                select(ClinicalExtraction, HealthcareDocument.file_name,
                       HealthcareDocument.document_type, HealthcareDocument.uploaded_at)
                .join(HealthcareDocument,
                      HealthcareDocument.document_id == ClinicalExtraction.document_id)
                .where(ClinicalExtraction.patient_id == patient_id,
                       HealthcareDocument.patient_id == patient_id,
                       HealthcareDocument.status == "ACTIVE")
                .order_by(HealthcareDocument.uploaded_at.desc())
            ).all()

            results = []
            for record, file_name, document_type, uploaded_at in rows:
                rest = json.loads(record.procedures_json or "{}")
                entry = {
                    "extraction_id": record.extraction_id,
                    "document_id": record.document_id,
                    "document_name": file_name,
                    "document_type": document_type,
                    "uploaded_at": uploaded_at,
                    "extracted_at": record.extracted_at,
                    "method": rest.get("method"),
                }
                for category, items in _stored_lists(record)[0].items():
                    entry[category] = [
                        {**item, "index": index}
                        for index, item in enumerate(items)
                        if include_rejected or item.get("verification") != "REJECTED"]
                results.append(entry)
            return results

    @staticmethod
    def set_verification(patient_id, extraction_id, category, index, status):
        """Store a decision on one extracted item (VERIFIED: by a clinician)."""
        if status not in ("CONFIRMED", "REJECTED", "VERIFIED") or category not in CATEGORIES:
            raise ValueError("Invalid decision.")
        with get_session() as session, session.begin():
            record = session.get(ClinicalExtraction, extraction_id)
            if record is None or record.patient_id != patient_id:
                raise PermissionError("Extracted value not found.")
            lists, medications, values, rest = _stored_lists(record)
            if not 0 <= index < len(lists[category]):
                raise ValueError("Extracted value not found.")
            lists[category][index]["verification"] = status
            record.medications_json = json.dumps(medications)
            record.lab_values_json = json.dumps(values)
            record.procedures_json = json.dumps(rest)

    @staticmethod
    def exists(document_id):
        with get_session() as session:
            return session.scalar(
                select(ClinicalExtraction.extraction_id)
                .where(ClinicalExtraction.document_id == document_id)
                .limit(1)) is not None

    @staticmethod
    def delete(document_id):
        with get_session() as session:
            with session.begin():
                session.execute(delete(ClinicalExtraction).where(
                    ClinicalExtraction.document_id == document_id))
