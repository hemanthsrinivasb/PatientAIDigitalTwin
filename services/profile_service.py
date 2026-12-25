from getpass import getpass

from services.auth_service import AuthService
from services.patient_service import PatientService
from services.doctor_service import DoctorService
from services.organization_service import OrganizationService

from repository.patient_repository import PatientRepository
from repository.doctor_repository import DoctorRepository
from repository.organization_repository import OrganizationRepository

from database import get_session
from models.repository_entities import Department


class ProfileService:

    # =====================================
    # MAIN PROFILE MENU
    # =====================================

    @staticmethod
    def profile_menu(user_data):

        while True:

            print("\n" + "=" * 60)
            print("PROFILE MANAGEMENT")
            print("=" * 60)

            print("1. View Profile")
            print("2. Edit Profile")
            print("3. Change Password")
            print("4. Back")

            print("=" * 60)

            choice = input(
                "\nEnter your choice: "
            ).strip()

            if choice == "1":

                ProfileService.view_profile(
                    user_data
                )

            elif choice == "2":

                ProfileService.edit_profile(
                    user_data
                )

            elif choice == "3":

                ProfileService.change_password(
                    user_data
                )

            elif choice == "4":

                return

            else:

                print("\n❌ Invalid choice.")

    # =====================================
    # VIEW PROFILE
    # =====================================

    @staticmethod
    def view_profile(user_data):

        role = user_data.get("role")
        user_id = user_data.get("user_id")

        print("\n" + "=" * 60)
        print("PROFILE DETAILS")
        print("=" * 60)

        # =====================================
        # PATIENT PROFILE
        # =====================================

        if role == "PATIENT":

            profile = PatientRepository.get_patient_by_user(
                user_id
            )

            if profile is None:

                print("\nNo profile found.")
                return

            print(f"Patient ID : {profile.patient_id}")
            print(f"MRN : {profile.mrn}")

            print(
                f"First Name : {profile.first_name}"
            )

            print(
                f"Last Name : {profile.last_name}"
            )

            print(
                f"Phone : {profile.phone or 'N/A'}"
            )

            print(
                f"Gender : {profile.gender or 'N/A'}"
            )

            print(
                f"Blood Group : {profile.blood_group or 'N/A'}"
            )

            print(
                f"Emergency Name : "
                f"{profile.emergency_contact_name or 'N/A'}"
            )

            print(
                f"Emergency Phone : "
                f"{profile.emergency_contact_phone or 'N/A'}"
            )

        # =====================================
        # DOCTOR PROFILE
        # =====================================

        elif role == "DOCTOR":

            profile = DoctorRepository.get_doctor_by_user(
                user_id
            )

            if profile is None:

                print("\nNo profile found.")
                return

            print(
                f"Provider ID : {profile.provider_id}"
            )

            print(
                f"First Name : {profile.first_name}"
            )

            print(
                f"Last Name : {profile.last_name}"
            )

            print(
                f"License Number : {profile.license_number}"
            )

            # Resolve department name from
            # the departments table.

            department_name = "N/A"

            if profile.department_id is not None:

                with get_session() as session:

                    department = session.get(
                        Department,
                        profile.department_id
                    )

                    if department is not None:
                        department_name = department.department_name

            print(
                f"Department : {department_name}"
            )

            print(
                f"Phone : {profile.phone or 'N/A'}"
            )

            print(
                f"Experience : "
                f"{profile.years_of_experience or 0} Years"
            )

        # =====================================
        # ORGANIZATION PROFILE
        # =====================================

        elif role == "ORGANIZATION":

            profile = OrganizationRepository.get_by_user_id(
                user_id
            )

            if profile is None:

                print("\nNo profile found.")
                return

            print(
                f"Organization ID : "
                f"{profile.organization_id}"
            )

            print(
                f"Organization : "
                f"{profile.organization_name}"
            )

            print(
                f"Contact Person : "
                f"{profile.contact_person or 'N/A'}"
            )

            print(
                f"Phone : {profile.phone or 'N/A'}"
            )

            print(
                f"Email : {profile.email or 'N/A'}"
            )

            print(
                f"Address : {profile.address or 'N/A'}"
            )

        else:

            print("\n❌ Invalid user role.")
            return

        input(
            "\nPress ENTER to continue..."
        )

    # =====================================
    # EDIT PROFILE
    # =====================================

    @staticmethod
    def edit_profile(user_data):

        role = user_data.get("role")
        user_id = user_data.get("user_id")

        print("\nEDIT PROFILE")

        if role == "PATIENT":

            print("PATIENT BLOCK")

            PatientService.edit_profile(
                user_id
            )

        elif role == "DOCTOR":

            print("DOCTOR BLOCK")

            DoctorService.edit_profile(
                user_id
            )

        elif role == "ORGANIZATION":

            print("ORGANIZATION BLOCK")

            OrganizationService.update_organization_details(
                user_data
            )

        else:

            print("\n❌ Invalid user role.")
            return

        input(
            "\nPress ENTER to continue..."
        )

    # =====================================
    # CHANGE PASSWORD
    # =====================================

    @staticmethod
    def change_password(user_data):

        print("\nCHANGE PASSWORD")
        print("=" * 60)

        current_password = getpass(
            "Current Password: "
        )

        new_password = getpass(
            "New Password: "
        )

        confirm_password = getpass(
            "Confirm Password: "
        )

        if not new_password:

            print(
                "\n❌ New password cannot be empty."
            )

            return

        if new_password != confirm_password:

            print(
                "\n❌ Passwords do not match."
            )

            return

        success, message = AuthService.change_password(
            user_data["user_id"],
            current_password,
            new_password
        )

        if success:

            print(
                f"\n✅ {message}"
            )

        else:

            print(
                f"\n❌ {message}"
            )

        input(
            "\nPress ENTER to continue..."
        )