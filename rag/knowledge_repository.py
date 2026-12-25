"""
Authorized knowledge records.

Turns every populated healthcare entity the caller may read into one record
shape with a stable ID:

    {id, type, date, title, text, patient_id}

The caller passes an AccessContext from AccessControl; nothing outside its
scope is ever loaded.
"""
from datetime import date, datetime, timedelta

from sqlalchemy import func, select

from database import get_session
from utils.clinical_status import followup_status, medication_status
from models.appointment_entities import Consent
from models.clinical_entities import (
    Followup, MedicationHistory, Prescription, PrescriptionMedication)
from models.consultation import Consultation
from models.doctor import Doctor
from models.ehr_entities import CarePlan, LabReport, Referral, RiskAssessment
from models.healthcare_document import HealthcareDocument
from models.organization import Organization
from models.patient import Patient
from models.repository_entities import (
    Appointment, DocumentChunk, KnowledgeDocument, Laboratory,
    OrganizationDepartment, OrganizationProvider, Specialty)
from models.specialist_recommendation import SpecialistRecommendation
from repository.extraction_repository import ExtractionRepository


def _day(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None
    return None


def _record(kind, key, title, when=None, patient_id=None, **fields):
    day = _day(when)
    if day:
        fields = {"date": day.isoformat(), **fields}
    # "Title. label: value; ..." skipping fields that are not recorded.
    parts = [f"{label.replace('_', ' ')}: {value}"
             for label, value in fields.items() if value not in (None, "")]
    text = f"{title}. " + "; ".join(parts) if parts else title
    return {"id": f"{kind}:{key}", "type": kind, "date": day, "title": title,
            "patient_id": patient_id, "text": text}


class KnowledgeRepository:
    # Callables (patient_id) -> records, registered by the web backend.
    extra_sources = []

    @classmethod
    def records_for(cls, context):
        if context.role == "ORGANIZATION":
            return cls.organization_records(context.organization_id)
        if context.patient_id is None:
            raise PermissionError("No patient selected.")
        return cls.patient_records(context.patient_id)

    @staticmethod
    def patient_records(patient_id):
        records = []
        with get_session() as session:
            providers = {
                d.provider_id: f"Dr. {d.first_name} {d.last_name}"
                + (f" ({specialty})" if specialty else "")
                for d, specialty in session.execute(
                    select(Doctor, Specialty.specialty_name)
                    .outerjoin(Specialty, Specialty.specialty_id == Doctor.specialty_id))
            }

            def rows(model):
                return session.scalars(
                    select(model).where(model.patient_id == patient_id)).all()

            def add(kind, key, title, when=None, **fields):
                records.append(_record(kind, key, title, when, patient_id, **fields))

            p = session.get(Patient, patient_id)
            if p is None:
                return records
            add("patient", p.patient_id, "Patient profile",
                name=f"{p.first_name} {p.last_name}", MRN=p.mrn, gender=p.gender,
                blood_group=p.blood_group, allergies=p.allergies,
                medical_history_and_existing_conditions=p.medical_history,
                emergency_contact=p.emergency_contact_name)

            for c in rows(Consultation):
                add("consultation", c.consultation_id, "Consultation",
                    c.consultation_datetime, doctor=providers.get(c.provider_id),
                    symptoms=c.symptoms,
                    diagnosis=c.diagnosis, clinical_notes=c.notes)

            for a in rows(Appointment):
                upcoming = (a.appointment_date >= datetime.now()
                            and a.status in ("PENDING", "APPROVED"))
                timing = ("cancelled" if a.status == "CANCELLED"
                          else "upcoming" if upcoming else "past")
                add("appointment", a.appointment_id, "Appointment", a.appointment_date,
                    time=a.appointment_date.strftime("%H:%M"),
                    doctor=providers.get(a.provider_id), status=a.status,
                    timing=timing,
                    reason=a.appointment_reason, remarks=a.patient_remarks)

            medications = session.execute(
                select(Prescription, PrescriptionMedication)
                .join(PrescriptionMedication,
                      PrescriptionMedication.prescription_id == Prescription.prescription_id)
                .where(Prescription.patient_id == patient_id)).all()
            for prescription, m in medications:
                add("prescription", m.medication_id, "Prescription medication",
                    prescription.issued_date, medicine=m.medicine_name, dosage=m.dosage,
                    frequency=m.frequency,
                    duration_days=m.duration_days, instructions=m.instructions,
                    prescribing_doctor=providers.get(prescription.provider_id))

            for m in rows(MedicationHistory):
                end = m.end_date or (
                    m.start_date + timedelta(days=m.duration_days)
                    if m.start_date and m.duration_days else None)
                course = None
                if end:
                    course = "ended" if end < date.today() else "ongoing"
                add("medication_history", m.medication_history_id, "Medication history",
                    m.start_date, medicine=m.medicine_name, dosage=m.dosage,
                    frequency=m.frequency, course=course,
                    status=medication_status(
                        m.status, m.start_date, m.duration_days, m.end_date))

            for f in rows(Followup):
                add("followup", f.followup_id, "Follow-up", f.followup_date,
                    status=followup_status(f.status, f.followup_date), recommendation=f.remarks,
                    doctor=providers.get(f.provider_id))

            active_documents = {
                d.document_id: d for d in rows(HealthcareDocument) if d.status == "ACTIVE"}

            for r in rows(LabReport):
                if r.document_id and r.document_id not in active_documents:
                    continue
                add("lab_report", r.report_id, "Laboratory report", r.report_date,
                    test=r.report_name, result=r.result_summary)

            for r in rows(Referral):
                add("referral", r.referral_id, "Referral", r.created_at,
                    reason=r.referral_reason, priority=r.priority, status=r.status,
                    referred_to=providers.get(r.to_provider_id),
                    referred_by=providers.get(r.from_provider_id))

            for c in rows(CarePlan):
                add("care_plan", c.care_plan_id, "Care plan", c.created_at,
                    name=c.title, goal=c.goal, status=c.status)

            for r in rows(RiskAssessment):
                add("risk_assessment", r.risk_id, "Risk assessment", r.generated_at,
                    risk=r.risk_type, score=r.score, severity=r.severity,
                    rationale=r.rationale)

            for r in rows(SpecialistRecommendation):
                specialty = session.get(Specialty, r.specialty_id) if r.specialty_id else None
                add("specialist_recommendation", r.recommendation_id,
                    "Specialist recommendation", r.generated_at,
                    specialty=specialty and specialty.specialty_name, rationale=r.rationale)

            for c in rows(Consent):
                add("consent", c.consent_id, "Consent", c.granted_on,
                    consent_type=c.consent_type, purpose=c.purpose, status=c.status)

            for d in active_documents.values():
                add("document", d.document_id, "Uploaded medical document", d.uploaded_at,
                    file=d.file_name, document_type=d.document_type)

            # Text chunks of active documents only.
            references = {
                f"healthcare-document://{doc_id}": doc
                for doc_id, doc in active_documents.items()}
            if references:
                chunk_rows = session.execute(
                    select(DocumentChunk, KnowledgeDocument.file_path)
                    .join(KnowledgeDocument,
                          KnowledgeDocument.knowledge_doc_id == DocumentChunk.knowledge_doc_id)
                    .where(KnowledgeDocument.file_path.in_(list(references)))).all()
                for chunk, reference in chunk_rows:
                    document = references[reference]
                    records.append({
                        "id": f"chunk:{chunk.chunk_id}", "type": "chunk",
                        "date": _day(document.uploaded_at),
                        "title": f"Document text ({document.file_name})",
                        "patient_id": patient_id, "text": chunk.chunk_text or "",
                        "chunk_id": chunk.chunk_id,
                        "document_id": document.document_id,
                        "document_name": document.file_name,
                        "page_start": chunk.page_start,
                        "page_end": chunk.page_end,
                        "section": chunk.section})

        records.extend(KnowledgeRepository.extracted_records(patient_id))
        for source in KnowledgeRepository.extra_sources:
            records.extend(source(patient_id))
        return records

    @staticmethod
    def extracted_records(patient_id):
        """Machine-extracted fields, one record each, marked unverified."""
        records = []
        labels = {
            "diagnoses": "diagnosis", "medications": "medication", "labs": "lab",
            "vitals": "vital", "allergies": "allergy", "followups": "followup",
            "referrals": "referral"}
        for extraction in ExtractionRepository.get_for_patient(patient_id):
            for category, label in labels.items():
                for item in extraction[category]:
                    if item.get("verification") == "VERIFIED":
                        continue  # listed as a clinician-verified fact instead
                    fields = {k: v for k, v in item.items()
                              if k not in ("quote", "chunk_id", "date",
                                           "index", "verification")}
                    state = ("Patient-confirmed"
                             if item.get("verification") == "CONFIRMED"
                             else "Unverified")
                    records.append(_record(
                        f"extracted_{label}",
                        f"{extraction['document_id']}:{item['index']}",
                        f"{state} {label} extracted from "
                        f"{extraction['document_name']}",
                        item.get("date"), patient_id, **fields))
        return records

    @staticmethod
    def organization_records(organization_id):
        records = []
        with get_session() as session:
            def add(kind, key, title, when=None, **fields):
                records.append(_record(kind, key, title, when, None, **fields))

            o = session.get(Organization, organization_id)
            if o is None:
                return records
            add("organization", o.organization_id, "Organization profile",
                name=o.organization_name, contact_person=o.contact_person,
                phone=o.phone, email=o.email, address=o.address)

            active_providers = []
            for link, doctor, specialty in session.execute(
                    select(OrganizationProvider, Doctor, Specialty.specialty_name)
                    .join(Doctor, Doctor.provider_id == OrganizationProvider.provider_id)
                    .outerjoin(Specialty, Specialty.specialty_id == Doctor.specialty_id)
                    .where(OrganizationProvider.organization_id == organization_id)):
                if link.status == "ACTIVE":
                    active_providers.append(doctor.provider_id)
                add("org_doctor", doctor.provider_id, "Associated doctor",
                    name=f"Dr. {doctor.first_name} {doctor.last_name}", specialty=specialty,
                    employment=link.employment_type, status=link.status,
                    experience_years=doctor.years_of_experience)

            for lab in session.scalars(select(Laboratory).where(
                    Laboratory.organization_id == organization_id)):
                add("laboratory", lab.laboratory_id, "Laboratory",
                    name=lab.laboratory_name, license=lab.license_number,
                    contact_person=lab.contact_person, status=lab.status)

            for d in session.scalars(select(OrganizationDepartment).where(
                    OrganizationDepartment.organization_id == organization_id)):
                add("department", d.department_id, "Department",
                    name=d.department_name, description=d.description)

            # Aggregate operational counts only: no patient-level data.
            counts = dict(session.execute(
                select(Appointment.status, func.count())
                .where(Appointment.provider_id.in_(active_providers))
                .group_by(Appointment.status)).all()) if active_providers else {}
            add("org_summary", organization_id, "Organization summary",
                active_doctors=len(active_providers),
                laboratories=sum(r["type"] == "laboratory" for r in records),
                departments=sum(r["type"] == "department" for r in records),
                appointments_total=sum(counts.values()),
                appointments_by_status=", ".join(
                    f"{status} {number}" for status, number in sorted(counts.items()))
                or "none")
        return records
