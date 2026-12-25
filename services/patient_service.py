from repository.patient_repository import (
    PatientRepository
)


class PatientService:

    # =====================================
    # GET PATIENT
    # =====================================

    @staticmethod
    def get_patient(user_id):
        """
        Retrieve patient using SQLAlchemy repository.
        """

        return PatientRepository.get_patient_by_user(
            user_id
        )

    # =====================================
    # VALIDATE PATIENT EXISTS
    # =====================================

    @staticmethod
    def validate_patient_exists(user_id):
        """
        Check whether patient profile exists.
        """

        patient = PatientRepository.get_patient_by_user(
            user_id
        )

        return patient is not None

    # =====================================
    # GET PATIENT SUMMARY
    # =====================================

    @staticmethod
    def get_patient_summary(user_id):
        """
        Return patient summary as a dictionary.
        """

        patient = PatientRepository.get_patient_by_user(
            user_id
        )

        if patient is None:
            return None

        return {
            "patient_id": patient.patient_id,
            "mrn": patient.mrn,
            "first_name": patient.first_name,
            "last_name": patient.last_name,
            "phone": patient.phone,
            "gender": patient.gender,
            "blood_group": patient.blood_group
        }

    # =====================================
    # DISPLAY PATIENT HEADER
    # =====================================

    @staticmethod
    def display_patient_header(user_id):
        """
        Display patient information in CLI.
        """

        summary = PatientService.get_patient_summary(
            user_id
        )

        if summary is None:
            return

        print("\n" + "=" * 70)

        print(
            f"Patient : "
            f"{summary['first_name']} "
            f"{summary['last_name']}"
        )

        print(
            f"MRN : {summary['mrn']}"
        )

        print(
            f"Gender : {summary['gender']}"
        )

        print(
            f"Blood : {summary['blood_group']}"
        )

        print("=" * 70)

    # =====================================
    # EDIT PATIENT PROFILE
    # =====================================

    @staticmethod
    def edit_profile(user_id):
        """
        Update patient profile information.
        """

        while True:

            patient = PatientRepository.get_patient_by_user(
                user_id
            )

            if patient is None:

                print(
                    "\n❌ Patient record not found."
                )

                return

            print("\n" + "=" * 50)
            print("EDIT PROFILE")
            print("=" * 50)

            print(
                f"1. Emergency Contact Name : "
                f"{patient.emergency_contact_name or 'N/A'}"
            )

            print(
                f"2. Emergency Contact Phone : "
                f"{patient.emergency_contact_phone or 'N/A'}"
            )

            print(
                f"3. Phone Number : "
                f"{patient.phone or 'N/A'}"
            )

            print("4. Back")

            choice = input(
                "\nChoose Option: "
            ).strip()

            # =====================================
            # UPDATE EMERGENCY CONTACT NAME
            # =====================================

            if choice == "1":

                new_name = input(
                    "\nEnter New Emergency Contact Name: "
                ).strip()

                if not new_name:

                    print(
                        "\n❌ Emergency Contact Name "
                        "cannot be empty."
                    )

                    continue

                PatientRepository.update_emergency_name(
                    user_id,
                    new_name
                )

                print(
                    "\n✅ Emergency Contact Name Updated."
                )

            # =====================================
            # UPDATE EMERGENCY CONTACT PHONE
            # =====================================

            elif choice == "2":

                new_phone = input(
                    "\nEnter New Emergency Contact Phone: "
                ).strip()

                if not (
                    new_phone.isdigit()
                    and len(new_phone) == 10
                ):

                    print(
                        "\n❌ Enter a valid 10-digit "
                        "phone number."
                    )

                    continue

                PatientRepository.update_emergency_phone(
                    user_id,
                    new_phone
                )

                print(
                    "\n✅ Emergency Contact Phone Updated."
                )

            # =====================================
            # UPDATE PHONE NUMBER
            # =====================================

            elif choice == "3":

                new_phone = input(
                    "\nEnter New Phone Number: "
                ).strip()

                if not (
                    new_phone.isdigit()
                    and len(new_phone) == 10
                ):

                    print(
                        "\n❌ Enter a valid 10-digit "
                        "phone number."
                    )

                    continue

                PatientRepository.update_phone(
                    user_id,
                    new_phone
                )

                print(
                    "\n✅ Phone Number Updated."
                )

            # =====================================
            # BACK
            # =====================================

            elif choice == "4":

                return

            else:

                print(
                    "\n❌ Invalid Choice."
                )