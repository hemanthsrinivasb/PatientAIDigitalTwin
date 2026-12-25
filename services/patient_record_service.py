"""Patient screens for notifications, access history and extracted values."""
from rag.vector_store import VectorStore
from repository.ehr_repository import EhrRepository
from repository.extraction_repository import CATEGORIES, ExtractionRepository
from repository.notification_repository import NotificationRepository
from services.access_control import AccessControl
from services.audit_service import AuditService


def _patient(user_data):
    """The signed-in patient; these screens are never shown to anyone else."""
    context = AccessControl.identify(user_data)
    if context.role != "PATIENT":
        raise PermissionError("Patient authorization required.")
    return context


def describe(item):
    text = " ".join(str(item[key]) for key in
                    ("name", "value", "unit", "dosage", "frequency", "duration")
                    if item.get(key))
    return text or item.get("text", "")


class PatientRecordService:

    @staticmethod
    def unread_count(user_data):
        return NotificationRepository.count_unread(_patient(user_data).patient_id)

    @staticmethod
    def show_notifications(user_data):
        context = _patient(user_data)
        rows = NotificationRepository.list_for_patient(context.patient_id)
        print("\n" + "=" * 70)
        print("NOTIFICATIONS")
        print("=" * 70)
        if not rows:
            print("No notifications.")
        for _, status, title, message, created_at in rows:
            marker = "NEW " if status == "UNREAD" else ""
            print(f"\n{marker}{title} ({created_at:%Y-%m-%d %H:%M})")
            print(f"  {message}")
        NotificationRepository.mark_read(
            context.patient_id, [row[0] for row in rows if row[1] == "UNREAD"])
        input("\nPress ENTER to continue...")

    @staticmethod
    def show_medications(user_data):
        context = _patient(user_data)
        medicines = EhrRepository.get_medication_history(context.patient_id)
        followups = sorted(
            EhrRepository.get_followups(context.patient_id),
            key=lambda f: str(f["followup_date"]))

        def medicine(m):
            end = f", until {m['end_date']}" if m["end_date"] else ""
            return (f"{m['medicine_name']} | {m['dosage']} | {m['frequency']} | "
                    f"from {m['start_date']}{end}")

        def followup(f):
            return f"{f['followup_date']} | {f['remarks'] or 'No remarks'}"

        print("\n" + "=" * 70)
        print("MEDICATIONS AND FOLLOW-UPS")
        print("=" * 70)
        for heading, lines in (
                ("Current medicines",
                 [medicine(m) for m in medicines if m["status"] == "ACTIVE"]),
                ("Finished or stopped medicines",
                 [medicine(m) for m in medicines if m["status"] != "ACTIVE"]),
                ("Upcoming follow-ups",
                 [followup(f) for f in followups if f["status"] == "SCHEDULED"]),
                ("Past follow-ups",
                 [followup(f) for f in followups if f["status"] != "SCHEDULED"])):
            print(f"\n{heading}")
            print("-" * 70)
            for line in lines or ["None."]:
                print(line)
        input("\nPress ENTER to continue...")

    @staticmethod
    def show_access_history(user_data):
        context = _patient(user_data)
        rows = AuditService.for_patient(context.patient_id)
        print("\n" + "=" * 70)
        print("WHO ACCESSED MY RECORDS (latest 50)")
        print("=" * 70)
        if not rows:
            print("No access has been logged.")
        for when, who, role, action in rows:
            stamp = f"{when:%Y-%m-%d %H:%M} UTC" if when else "unknown time"
            print(f"{stamp} | {who} ({role or 'unknown'}) | {action}")
        input("\nPress ENTER to continue...")

    @staticmethod
    def pending_values(patient_id):
        """Extracted items the patient has not yet confirmed or rejected."""
        return [
            (extraction, category, item)
            for extraction in ExtractionRepository.get_for_patient(patient_id)
            for category in CATEGORIES
            for item in extraction[category]
            if not item.get("verification")
        ]

    @classmethod
    def review_values(cls, user_data):
        context = _patient(user_data)
        while True:
            pending = cls.pending_values(context.patient_id)
            print("\n" + "=" * 70)
            print("REVIEW VALUES READ FROM YOUR DOCUMENTS")
            print("=" * 70)
            if not pending:
                print("Nothing is waiting for review.")
                return
            for number, (extraction, category, item) in enumerate(pending, start=1):
                print(f"\n{number}. [{category}] {describe(item)}")
                print(f"   From {extraction['document_name']}: \"{item.get('quote', '')}\"")
            choice = input("\nItem number (blank to go back): ").strip()
            if not choice:
                return
            if not choice.isdigit() or not 1 <= int(choice) <= len(pending):
                print("\nInvalid number.")
                continue
            extraction, category, item = pending[int(choice) - 1]
            answer = input("(C)onfirm as correct or (R)eject as wrong? ").strip().upper()
            status = {"C": "CONFIRMED", "R": "REJECTED"}.get(answer)
            if status is None:
                print("\nNothing changed.")
                continue
            AuditService.record(
                context.user_id, context.patient_id, f"VALUE_{status}",
                "clinical_extractions", extraction["extraction_id"])
            ExtractionRepository.set_verification(
                context.patient_id, extraction["extraction_id"],
                category, item["index"], status)
            VectorStore.forget_patient_records(context.patient_id)
            print(f"\nMarked as {status.lower()}.")
