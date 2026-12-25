"""Check a medicine against the patient's record before it is prescribed."""
from repository.ehr_repository import EhrRepository
from repository.extraction_repository import ExtractionRepository
from services.audit_service import AuditService
from utils import drug_safety


class PrescriptionSafetyService:

    @staticmethod
    def check(patient_id, medicine, draft=(), replacing=None):
        """
        Warnings for one medicine. 'replacing' is the name being edited, so it is
        not reported as a duplicate of itself. Caller must have authorized.
        """
        profile = EhrRepository.get_patient_profile(patient_id) or {}
        allergies = [(term, "patient profile")
                     for term in drug_safety.allergy_terms(profile.get("allergies"))]
        current = [(m["medicine_name"], "current medicine")
                   for m in EhrRepository.get_medication_history(patient_id)
                   if m["status"] == "ACTIVE"]
        for extraction in ExtractionRepository.get_for_patient(patient_id):
            source = f"from {extraction['document_name']}, unverified"
            allergies += [(term, source) for item in extraction["allergies"]
                          for term in drug_safety.allergy_terms(item.get("name"))]
            current += [(item["name"], source) for item in extraction["medications"]]
        if replacing:
            for index, (name, source) in enumerate(current):
                if (source == "current medicine"
                        and drug_safety.words(name) == drug_safety.words(replacing)):
                    del current[index]
                    break
        return drug_safety.warnings(medicine, allergies, current, draft)

    @classmethod
    def confirm(cls, user_id, patient_id, medicine, draft=(), replacing=None):
        """True when there is nothing to warn about, or the doctor chooses to go on."""
        found = cls.check(patient_id, medicine, draft, replacing)
        if not found:
            return True
        print("\n⚠ SAFETY WARNING")
        for line in found:
            print(f"  - {line}")
        if input("Add anyway? (Y/N): ").strip().upper() != "Y":
            return False
        AuditService.record(user_id, patient_id, "SAFETY_OVERRIDE",
                            entity="prescriptions", new=medicine)
        return True
