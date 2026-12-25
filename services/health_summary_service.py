"""Export the signed-in patient's health summary to a PDF file."""
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from repository.ehr_repository import EhrRepository
from repository.extraction_repository import ExtractionRepository
from services.access_control import AccessControl
from services.audit_service import AuditService
from services.patient_record_service import describe
from utils import config


class HealthSummaryService:
    EXPORT_ROOT = config.DATA_ROOT / "exports"

    @staticmethod
    def sections(patient_id):
        """[(heading, [lines])] built only from recorded data."""
        profile = EhrRepository.get_patient_profile(patient_id)
        extractions = ExtractionRepository.get_for_patient(patient_id)

        def extracted(category):
            lines = []
            for extraction in extractions:
                for item in extraction[category]:
                    mark = ("patient-confirmed"
                            if item.get("verification") == "CONFIRMED" else "unverified")
                    when = item.get("date") or ""
                    lines.append(f"{describe(item)} {when} ({mark}, "
                                 f"from {extraction['document_name']})")
            return lines

        allergies = [profile["allergies"]] if profile["allergies"] else []
        return [
            ("Patient", [
                f"Name: {profile['first_name']} {profile['last_name']}",
                f"MRN: {profile['mrn']}",
                f"Gender: {profile['gender'] or 'Not recorded'}",
                f"Blood group: {profile['blood_group'] or 'Not recorded'}",
                f"Medical history: {profile['medical_history'] or 'Not recorded'}",
                f"Emergency contact: {profile['emergency_contact_name'] or 'Not recorded'} "
                f"{profile['emergency_contact_phone'] or ''}",
            ]),
            ("Allergies", allergies + extracted("allergies")),
            ("Medications", [
                f"{m['medicine_name']} {m['dosage'] or ''} {m['frequency'] or ''} "
                f"from {m['start_date']} ({m['status']})"
                for m in EhrRepository.get_medication_history(patient_id)
            ] + extracted("medications")),
            ("Diagnoses", [
                f"{c['diagnosis']} ({c['consultation_datetime']:%Y-%m-%d %H:%M}, consultation)"
                for c in EhrRepository.get_consultations(patient_id) if c["diagnosis"]
            ] + extracted("diagnoses")),
            ("Laboratory results", extracted("labs")),
            ("Vital signs", extracted("vitals")),
            ("Appointments", [
                f"{a['appointment_date']:%Y-%m-%d %H:%M} {a['doctor'] or ''} ({a['status']})"
                for a in EhrRepository.get_appointments(patient_id)
            ]),
            ("Follow-ups", [
                f"{f['followup_date']} {f['remarks'] or ''} ({f['status']})"
                for f in EhrRepository.get_followups(patient_id)
            ] + extracted("followups")),
        ]

    @classmethod
    def export(cls, user_data):
        """Write the PDF and return its path. Patients export only their own record."""
        context = AccessControl.identify(user_data)
        if context.role != "PATIENT":
            raise PermissionError("Patient authorization required.")
        sections = cls.sections(context.patient_id)
        AuditService.record(context.user_id, context.patient_id, "EXPORT_SUMMARY")

        cls.EXPORT_ROOT.mkdir(parents=True, exist_ok=True)
        now = datetime.now()
        path = cls.EXPORT_ROOT / (
            f"health_summary_patient_{context.patient_id}_{now:%Y%m%d_%H%M%S}.pdf")
        styles = getSampleStyleSheet()
        story = [
            Paragraph("Health Summary", styles["Title"]),
            Paragraph(f"Generated {now:%Y-%m-%d %H:%M}. Values marked unverified were "
                      "read automatically from uploaded documents; check the originals. "
                      "Patient-confirmed does not mean clinician-verified.",
                      styles["Italic"]),
        ]
        for heading, lines in sections:
            story += [Spacer(1, 10), Paragraph(heading, styles["Heading2"])]
            story += [Paragraph(escape(str(line)), styles["Normal"])
                      for line in lines or ["Not recorded."]]
        SimpleDocTemplate(str(path), pagesize=A4, title="Health Summary").build(story)
        return path
