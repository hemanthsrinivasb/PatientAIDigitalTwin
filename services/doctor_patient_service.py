"""Doctor's view of an assigned patient: EHR and clinical assistant."""
import logging

from repository.doctor_repository import DoctorRepository
from services.access_control import AccessControl
from services.assistant_service import AssistantService
from services.ehr_service import EhrService

logger = logging.getLogger(__name__)


class DoctorPatientService:

    @staticmethod
    def patient_workspace(user_data):
        try:
            context = AccessControl.identify(user_data)
            if context.role != "DOCTOR":
                raise PermissionError("Doctor authorization required.")
            patients = DoctorRepository.get_doctor_patients(context.provider_id)
            if not patients:
                print("\nNo patients are assigned to you.")
                return

            print("\n" + "=" * 70)
            print("MY PATIENTS")
            print("=" * 70)
            for patient_id, first_name, last_name, mrn in patients:
                print(f"{patient_id} | {first_name} {last_name} | {mrn}")

            value = input("\nEnter Patient ID (blank to go back): ").strip()
            if not value:
                return
            if not value.isdigit():
                print("\nInvalid Patient ID.")
                return
            patient_id = int(value)
            AccessControl.for_patient(user_data, patient_id)
        except PermissionError as error:
            print(f"\nAccess denied: {error}")
            return
        except Exception:
            logger.exception("Unable to open patient workspace.")
            print("\nUnable to open the patient list.")
            return

        while True:
            print("\n" + "=" * 60)
            print(f"PATIENT {patient_id}")
            print("=" * 60)
            print("1. View Electronic Health Record")
            print("2. Clinical Assistant")
            print("3. Back")
            choice = input("\nEnter your choice: ").strip()
            if choice == "1":
                EhrService.view_ehr(user_data, patient_id)
            elif choice == "2":
                AssistantService.chat(user_data, patient_id)
            elif choice == "3":
                return
            else:
                print("\nInvalid choice.")
