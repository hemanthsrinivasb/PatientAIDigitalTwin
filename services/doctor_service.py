import logging
from repository.doctor_repository import DoctorRepository
from services.audit_service import AuditService
from services.prescription_safety_service import PrescriptionSafetyService

from utils.validators import Validators

logger = logging.getLogger(__name__)


class DoctorService:

    # =====================================
    # VIEW PRESCRIPTIONS
    # =====================================

    @staticmethod
    def view_prescriptions(user_data):

        doctor = DoctorRepository.get_doctor_by_user(
            user_data["user_id"]
        )

        if not doctor:

            print("\nDoctor record not found.")
            return

        rows = DoctorRepository.get_doctor_prescriptions(
            doctor.provider_id
        )

        if not rows:

            print("\nNo prescriptions found.")
            return

        AuditService.record_each(
            user_data["user_id"], [row.patient_id for row in rows],
            "VIEW_PRESCRIPTIONS")

        print("\n" + "=" * 80)
        print("PRESCRIPTIONS")
        print("=" * 80)

        for row in rows:

            print(
                f"\nPrescription ID : {row.prescription_id}"
            )

            print(
                f"Patient ID : {row.patient_id}"
            )

            print(
                f"Issued Date : {row.issued_date}"
            )

            print(
                f"Medicine : {row.medicine_name}"
            )

            print(
                f"Dosage : {row.dosage}"
            )

            print(
                f"Frequency : {row.frequency}"
            )

            print(
                f"Duration : {row.duration_days} Days"
            )

            print("-" * 80)

    # =====================================
    # UPDATE PRESCRIPTION
    # =====================================

    @staticmethod
    def update_prescription(user_data):

        try:

            doctor = DoctorRepository.get_doctor_by_user(
                user_data["user_id"]
            )

            if not doctor:

                print("\n❌ Doctor record not found.")
                return

            # =====================================
            # GET PRESCRIPTION ID
            # =====================================

            while True:

                prescription_id = input(
                    "\nPrescription ID: "
                ).strip()

                if (
                    Validators.validate_integer(prescription_id)
                    and int(prescription_id) > 0
                ):

                    prescription_id = int(prescription_id)
                    break

                print(
                    "\n❌ Enter valid Prescription ID."
                )

            # =====================================
            # VERIFY PRESCRIPTION OWNERSHIP
            # =====================================

            prescription = (
                DoctorRepository.get_prescription_by_provider(
                    prescription_id,
                    doctor.provider_id
                )
            )

            if prescription is None:

                print(
                    "\n❌ Prescription not found "
                    "or does not belong to you."
                )

                return

            # =====================================
            # GET PRESCRIPTION MEDICATIONS
            # =====================================

            medications = (
                DoctorRepository.get_prescription_medications(
                    prescription_id,
                    doctor.provider_id
                )
            )

            if not medications:

                print(
                    "\n❌ No medications found "
                    "for this prescription."
                )

                return

            print("\nPRESCRIPTION MEDICATIONS")
            print("=" * 60)

            for medication in medications:

                print(
                    f"Medication ID: {medication.medication_id} | "
                    f"Medicine: {medication.medicine_name} | "
                    f"Dosage: {medication.dosage}"
                )

            # =====================================
            # SELECT MEDICATION
            # =====================================

            while True:

                medication_id = input(
                    "\nEnter Medication ID to update: "
                ).strip()

                if (
                    Validators.validate_integer(medication_id)
                    and int(medication_id) > 0
                ):

                    medication_id = int(medication_id)
                    break

                print(
                    "\n❌ Enter valid Medication ID."
                )

            # =====================================
            # VERIFY SELECTED MEDICATION
            # =====================================

            allowed_medication_ids = {
                medication.medication_id
                for medication in medications
            }

            if medication_id not in allowed_medication_ids:

                print(
                    "\n❌ Medication not found "
                    "in this prescription."
                )

                return

            # =====================================
            # GET UPDATED MEDICINE NAME
            # =====================================

            while True:

                medicine_name = input(
                    "New Medicine Name: "
                ).strip()

                if medicine_name:
                    break

                print(
                    "\n❌ Medicine Name required."
                )

            replaced = next(
                m.medicine_name for m in medications
                if m.medication_id == medication_id)

            if not PrescriptionSafetyService.confirm(
                    user_data["user_id"],
                    DoctorRepository.get_prescription_patient(
                        prescription_id, doctor.provider_id),
                    medicine_name, replacing=replaced):

                print("\nPrescription not changed.")
                return

            # =====================================
            # GET UPDATED DOSAGE
            # =====================================

            while True:

                dosage = input(
                    "New Dosage: "
                ).strip()

                if dosage:
                    break

                print(
                    "\n❌ Dosage required."
                )

            # =====================================
            # GET UPDATED FREQUENCY
            # =====================================

            while True:

                frequency = input(
                    "New Frequency: "
                ).strip()

                if frequency:
                    break

                print(
                    "\n❌ Frequency required."
                )

            # =====================================
            # GET UPDATED DURATION
            # =====================================

            while True:

                duration_days = input(
                    "New Duration: "
                ).strip()

                if (
                    Validators.validate_integer(duration_days)
                    and int(duration_days) > 0
                ):

                    duration_days = int(duration_days)
                    break

                print(
                    "\n❌ Enter valid duration."
                )

            # =====================================
            # GET UPDATED INSTRUCTIONS
            # =====================================

            while True:

                instructions = input(
                    "New Instructions: "
                ).strip()

                if instructions:
                    break

                print(
                    "\n❌ Instructions required."
                )

            # =====================================
            # UPDATE MEDICATION
            # =====================================

            updated = (
                DoctorRepository.update_prescription_medication(
                    prescription_id=prescription_id,
                    medication_id=medication_id,
                    provider_id=doctor.provider_id,
                    medicine_name=medicine_name,
                    dosage=dosage,
                    frequency=frequency,
                    duration_days=duration_days,
                    instructions=instructions
                )
            )

            if not updated:

                print(
                    "\n❌ Medication update failed. "
                    "Prescription or medication not found."
                )

                return

            print(
                "\n✅ Prescription Updated Successfully."
            )

        except Exception:
            logger.exception('Doctor action failed.')
            print('\n❌ Something went wrong. Please try again.')

    # =====================================
    # PRESCRIPTION HISTORY
    # =====================================

    @staticmethod
    def view_patient_prescription_history(user_data):

        try:

            doctor = DoctorRepository.get_doctor_by_user(
                user_data["user_id"]
            )

            if not doctor:

                print("\n❌ Doctor record not found.")
                return

            patients = DoctorRepository.get_doctor_patients(
                doctor.provider_id
            )

            if not patients:

                print("\nNo associated patients found.")
                return

            print("\n" + "=" * 70)
            print("MY PATIENTS")
            print("=" * 70)

            for patient in patients:

                print(
                    f"{patient[0]} | "
                    f"{patient[1]} {patient[2]} | "
                    f"{patient[3]}"
                )

            # =====================================
            # SELECT PATIENT
            # =====================================

            while True:

                patient_id = input(
                    "\nEnter Patient ID: "
                ).strip()

                if (
                    Validators.validate_integer(patient_id)
                    and int(patient_id) > 0
                ):

                    patient_id = int(patient_id)
                    break

                print(
                    "\n❌ Enter valid Patient ID."
                )

            # =====================================
            # VERIFY PATIENT ASSOCIATION
            # =====================================

            allowed_patient_ids = {
                patient[0]
                for patient in patients
            }

            if patient_id not in allowed_patient_ids:

                print(
                    "\n❌ This patient is not "
                    "associated with you."
                )

                return

            # =====================================
            # GET PRESCRIPTION HISTORY
            # =====================================

            AuditService.record(
                user_data["user_id"], patient_id, "VIEW_PRESCRIPTIONS")

            rows = (
                DoctorRepository.get_patient_prescription_history(
                    patient_id
                )
            )

            if not rows:

                print(
                    "\nNo prescription history found."
                )

                return

            print("\n" + "=" * 80)
            print("PATIENT PRESCRIPTION HISTORY")
            print("=" * 80)

            for row in rows:

                print(
                    f"\nPrescription ID : {row.prescription_id}"
                )

                print(
                    f"Issued Date : {row.issued_date}"
                )

                print(
                    f"Medicine : {row.medicine_name}"
                )

                print(
                    f"Dosage : {row.dosage}"
                )

                print(
                    f"Frequency : {row.frequency}"
                )

                print(
                    f"Duration : {row.duration_days} Days"
                )

                print("-" * 80)

        except Exception:
            logger.exception('Doctor action failed.')
            print('\n❌ Something went wrong. Please try again.')

    # =====================================
    # EDIT DOCTOR PROFILE
    # =====================================

    @staticmethod
    def edit_profile(user_id):

        while True:

            doctor = DoctorRepository.get_doctor_by_user(
                user_id
            )

            if not doctor:

                print(
                    "\n❌ Doctor record not found."
                )

                return

            print("\n" + "=" * 50)
            print("EDIT DOCTOR PROFILE")
            print("=" * 50)

            print(
                f"1. Phone Number : {doctor.phone}"
            )

            print(
                f"2. Experience Years : "
                f"{doctor.years_of_experience}"
            )

            print("3. Back")

            choice = input(
                "\nChoose Option: "
            ).strip()

            # =====================================
            # UPDATE PHONE
            # =====================================

            if choice == "1":

                while True:

                    phone = input(
                        "\nEnter New Phone Number: "
                    ).strip()

                    if not phone:

                        print(
                            "\n❌ Phone Number is required."
                        )

                        continue

                    if not phone.isdigit():

                        print(
                            "\n❌ Phone Number must "
                            "contain only digits."
                        )

                        continue

                    if len(phone) != 10:

                        print(
                            "\n❌ Phone Number must "
                            "be exactly 10 digits."
                        )

                        continue

                    if phone[0] not in ("9", "8", "7", "6"):

                        print(
                            "\n❌ Phone Number must start "
                            "with 9, 8, 7 or 6."
                        )

                        continue

                    break

                DoctorRepository.update_phone(
                    user_id,
                    phone
                )

                print(
                    "\n✅ Phone Number Updated."
                )

            # =====================================
            # UPDATE EXPERIENCE
            # =====================================

            elif choice == "2":

                while True:

                    experience = input(
                        "\nEnter Experience Years: "
                    ).strip()

                    if not experience:

                        print(
                            "\n❌ Experience is required."
                        )

                        continue

                    if not experience.isdigit():

                        print(
                            "\n❌ Experience must be a number."
                        )

                        continue

                    experience = int(experience)

                    if experience > 60:

                        print(
                            "\n❌ Experience must be "
                            "between 0 and 60 years."
                        )

                        continue

                    break

                DoctorRepository.update_experience(
                    user_id,
                    experience
                )

                print(
                    "\n✅ Experience Updated."
                )

            elif choice == "3":

                break

            else:

                print(
                    "\n❌ Invalid Choice."
                )