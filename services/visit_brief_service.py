"""One-page summary for a doctor before a visit, built only from recorded data."""
from datetime import datetime, timezone

from repository.ehr_repository import EhrRepository
from repository.extraction_repository import ExtractionRepository
from services.access_control import AccessControl
from services.audit_service import AuditService
from services.lab_trend_service import LabTrendService
from utils import drug_safety


class VisitBriefService:

    @staticmethod
    def sections(patient_id, reason):
        """[(heading, [lines])]. Caller must have authorized."""
        profile = EhrRepository.get_patient_profile(patient_id)
        extractions = ExtractionRepository.get_for_patient(patient_id)

        def from_documents(category):
            return [(item, f"from {e['document_name']}, unverified")
                    for e in extractions for item in e[category]]

        allergies = [f"{term} (patient profile)"
                     for term in drug_safety.allergy_terms(profile["allergies"])]
        allergies += [f"{item['name']} ({source})"
                      for item, source in from_documents("allergies")]

        medicines = [
            f"{m['medicine_name']} {m['dosage'] or ''} {m['frequency'] or ''}"
            + (f", until {m['end_date']}" if m["end_date"] else "")
            for m in EhrRepository.get_medication_history(patient_id)
            if m["status"] == "ACTIVE"]
        medicines += [
            f"{item['name']} {item.get('dosage') or ''} {item.get('frequency') or ''} ({source})"
            for item, source in from_documents("medications")]

        labs = []
        for trend in LabTrendService.trends(patient_id):
            latest = trend["points"][-1]
            line = f"{trend['name']}: {latest['value']:g} {trend['unit']} on {latest['date']}"
            if latest["outside"]:
                line += f"  [{latest['outside'].upper()} vs printed range]"
            if trend["change"] is not None:
                previous = trend["points"][-2]
                line += f"  (was {previous['value']:g} on {previous['date']})"
            labs.append(line)

        consultations = EhrRepository.get_consultations(patient_id)
        last = consultations[0] if consultations else None
        diagnosis, news = [], []
        if last:
            when = last["consultation_datetime"]
            diagnosis = [f"{last['diagnosis'] or 'Not recorded'} ({when:%Y-%m-%d})"]
            # uploads are stored in UTC, consultations in local time
            when_utc = when.astimezone(timezone.utc).replace(tzinfo=None)
            news += [f"Document uploaded: {d.file_name}"
                     for d in EhrRepository.get_documents(patient_id)
                     if d.uploaded_at and d.uploaded_at > when_utc]
            news += [f"Prescription {p.prescription_id}: {p.medicine_name} {p.dosage or ''}"
                     for p in EhrRepository.get_prescriptions(patient_id)
                     if p.issued_date and p.issued_date > when.date()]
        news += [f"Follow-up {f['followup_date']}: {f['remarks'] or 'No remarks'}"
                 + (" (date has passed)" if f["status"] == "PAST" else "")
                 for f in EhrRepository.get_followups(patient_id)
                 if f["status"] in ("SCHEDULED", "PAST")
                 and (not last or f["followup_date"] >= last["consultation_datetime"].date())]

        return [
            ("Reason for visit", [reason] if reason else []),
            ("Allergies", allergies),
            ("Medical history",
             [profile["medical_history"]] if profile["medical_history"] else []),
            ("Current medicines", medicines),
            ("Latest lab results", labs),
            ("Last diagnosis", diagnosis),
            ("New since last visit and follow-ups", news),
        ]

    @classmethod
    def show(cls, user_data, patient_id, reason=None):
        """Doctor only. Logged before anything is shown."""
        context = AccessControl.for_patient(user_data, patient_id)
        if context.role != "DOCTOR":
            raise PermissionError("Doctor authorization required.")
        AuditService.record(context.user_id, patient_id, "VIEW_BRIEF")
        sections = cls.sections(patient_id, reason)
        profile = EhrRepository.get_patient_profile(patient_id)

        print("\n" + "=" * 80)
        print("PRE-VISIT BRIEF")
        print("=" * 80)
        print(f"{profile['first_name']} {profile['last_name']} | MRN {profile['mrn']} | "
              f"{profile['gender'] or 'gender not recorded'} | "
              f"blood group {profile['blood_group'] or 'not recorded'}")
        print(f"Prepared {datetime.now():%Y-%m-%d %H:%M}")
        for heading, lines in sections:
            print(f"\n{heading.upper()}")
            print("-" * 80)
            for line in lines or ["None recorded."]:
                print(line)
        print("=" * 80)
