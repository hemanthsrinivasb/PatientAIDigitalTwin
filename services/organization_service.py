from datetime import date

from utils.validators import Validators

from repository.organization_repository import (
    OrganizationRepository
)

from repository.doctor_repository import (
    DoctorRepository
)

from repository.laboratory_repository import (
    LaboratoryRepository
)


class OrganizationService:

    # =====================================
    # DOCTOR MANAGEMENT
    # =====================================

    @staticmethod
    def add_doctor(user_data):

        organization = OrganizationRepository.get_by_user_id(
            user_data["user_id"]
        )

        if not organization:
            print("\n❌ Organization not found.")
            return

        organization_id = organization.organization_id

        # =====================================
        # DOCTOR SELECTION
        # =====================================

        while True:

            print(
                "\nEnter Doctor License Number "
                "(or 0 to cancel)"
            )

            license_number = input(
                "License Number: "
            ).strip()

            if license_number == "0":
                print("\nℹ️ Operation cancelled.")
                return

            if not Validators.validate_license_number(
                license_number
            ):
                print("\n❌ Invalid license number.")
                continue

            doctor = DoctorRepository.get_doctor_by_license_number(
                license_number
            )

            if not doctor:
                print("\n❌ Doctor not found.")
                continue

            provider_id = doctor.provider_id
            doctor_name = doctor.first_name

            if OrganizationRepository.provider_belongs_to_organization(
                organization_id,
                provider_id
            ):
                print(
                    "\n❌ Doctor already associated "
                    "with this organization."
                )
                return

            print(
                f"\n✅ Doctor Found: {doctor_name}"
            )
            break

        # =====================================
        # EMPLOYMENT TYPE
        # =====================================

        print("\nEmployment Types")
        print("1. FULL_TIME")
        print("2. PART_TIME")
        print("3. VISITING")
        print("4. CONSULTING")
        print("0. Cancel")

        employment_options = {
            "1": "FULL_TIME",
            "2": "PART_TIME",
            "3": "VISITING",
            "4": "CONSULTING"
        }

        while True:

            choice = input(
                "\nSelect Employment Type: "
            ).strip()

            if choice == "0":
                print("\nℹ️ Operation cancelled.")
                return

            if choice in employment_options:
                employment_type = employment_options[choice]
                break

            print("\n❌ Invalid choice.")

        # =====================================
        # ADD ASSOCIATION
        # =====================================

        OrganizationRepository.add_provider_to_organization(
            organization_id,
            provider_id,
            employment_type,
            date.today()
        )

        print(
            f"\n✅ Doctor '{doctor_name}' "
            f"associated successfully as {employment_type}."
        )

    # =====================================
    # VIEW DOCTORS
    # =====================================

    @staticmethod
    def view_doctors(user_data):

        organization = OrganizationRepository.get_by_user_id(
            user_data["user_id"]
        )

        if not organization:
            print("\nOrganization not found.")
            return

        doctors = OrganizationRepository.get_organization_doctors(
            organization.organization_id
        )

        if not doctors:
            print("\nNo doctors associated.")
            return

        print("\n" + "=" * 90)
        print("ORGANIZATION DOCTORS")
        print("=" * 90)

        for doctor in doctors:

            print(
                f"\nProvider ID : {doctor[0]}"
            )

            print(
                f"Name : {doctor[1]} {doctor[2]}"
            )

            print(
                f"Specialty : {doctor[4]}"
            )

            print(
                f"Employment : {doctor[7]}"
            )

            print(
                f"Status : {doctor[8]}"
            )

            print("-" * 90)

    # =====================================
    # UPDATE DOCTOR
    # =====================================

    @staticmethod
    def update_doctor(user_data):

        organization = OrganizationRepository.get_by_user_id(
            user_data["user_id"]
        )

        if not organization:
            print("\n❌ Organization not found.")
            return

        organization_id = organization.organization_id

        # =====================================
        # DOCTOR SELECTION
        # =====================================

        while True:

            print(
                "\nEnter Doctor License Number "
                "(or 0 to cancel)"
            )

            license_number = input(
                "License Number: "
            ).strip()

            if license_number == "0":
                print("\nℹ️ Operation cancelled.")
                return

            if not Validators.validate_license_number(
                license_number
            ):
                print("\n❌ Invalid license number.")
                continue

            doctor = DoctorRepository.get_doctor_by_license_number(
                license_number
            )

            if not doctor:
                print("\n❌ Doctor not found.")
                continue

            provider_id = doctor.provider_id
            doctor_name = doctor.first_name

            if not OrganizationRepository.doctor_owned_by_organization(
                organization_id,
                provider_id
            ):
                print(
                    "\n❌ Doctor is not associated "
                    "with your organization."
                )
                return

            print(
                f"\n✅ Doctor Found: {doctor_name}"
            )
            break

        # =====================================
        # EMPLOYMENT TYPE
        # =====================================

        print("\nEmployment Types")
        print("1. FULL_TIME")
        print("2. PART_TIME")
        print("3. VISITING")
        print("4. CONSULTING")
        print("0. Cancel")

        employment_options = {
            "1": "FULL_TIME",
            "2": "PART_TIME",
            "3": "VISITING",
            "4": "CONSULTING"
        }

        while True:

            choice = input(
                "\nSelect Employment Type: "
            ).strip()

            if choice == "0":
                print("\nℹ️ Operation cancelled.")
                return

            if choice in employment_options:
                employment_type = employment_options[choice]
                break

            print("\n❌ Invalid choice.")

        # =====================================
        # STATUS
        # =====================================

        while True:

            status = input(
                "\nStatus (ACTIVE/INACTIVE): "
            ).strip().upper()

            if status in ("ACTIVE", "INACTIVE"):
                break

            print("\n❌ Invalid status.")

        # =====================================
        # UPDATE ASSOCIATION
        # =====================================

        success = OrganizationRepository.update_provider_association(
            organization_id,
            provider_id,
            employment_type,
            status
        )

        if success:
            print(
                f"\n✅ Doctor '{doctor_name}' "
                "updated successfully."
            )
        else:
            print("\n❌ Update failed.")

    # =====================================
    # REMOVE DOCTOR ASSOCIATION
    # =====================================

    @staticmethod
    def remove_doctor(user_data):

        organization = OrganizationRepository.get_by_user_id(
            user_data["user_id"]
        )

        if not organization:
            print("\n❌ Organization not found.")
            return

        organization_id = organization.organization_id

        while True:

            print(
                "\nEnter Doctor License Number "
                "(or 0 to cancel)"
            )

            license_number = input(
                "License Number: "
            ).strip()

            if license_number == "0":
                print("\nℹ️ Operation cancelled.")
                return

            if not Validators.validate_license_number(
                license_number
            ):
                print("\n❌ Invalid license number.")
                continue

            doctor = DoctorRepository.get_doctor_by_license_number(
                license_number
            )

            if not doctor:
                print("\n❌ Doctor not found.")
                continue

            provider_id = doctor.provider_id

            success = OrganizationRepository.remove_provider_association(
                organization_id,
                provider_id
            )

            if success:
                print(
                    f"\n✅ Doctor '{doctor.first_name}' "
                    "association removed successfully."
                )
            else:
                print(
                    "\n❌ Doctor is not associated "
                    "with this organization."
                )

            break

    # =====================================
    # ADD LABORATORY
    # =====================================

    @staticmethod
    def add_laboratory(user_data):

        organization = OrganizationRepository.get_by_user_id(
            user_data["user_id"]
        )

        if not organization:
            print("\n❌ Organization not found.")
            return

        organization_id = organization.organization_id

        # =====================================
        # LABORATORY NAME
        # =====================================

        while True:

            laboratory_name = input(
                "Laboratory Name: "
            ).strip()

            if (
                Validators.validate_required(laboratory_name)
                and Validators.validate_name(laboratory_name)
            ):
                break

            print("\n❌ Invalid Laboratory Name.")

        if LaboratoryRepository.laboratory_exists(
            organization_id,
            laboratory_name
        ):
            print("\n❌ Laboratory already exists.")
            return

        # =====================================
        # LICENSE NUMBER
        # =====================================

        while True:

            license_number = input(
                "License Number: "
            ).strip()

            if Validators.validate_license_number(
                license_number
            ):
                break

            print("\n❌ Invalid License Number.")

        # =====================================
        # CONTACT PERSON
        # =====================================

        while True:

            contact_person = input(
                "Contact Person: "
            ).strip()

            if (
                Validators.validate_required(contact_person)
                and Validators.validate_name(contact_person)
            ):
                break

            print("\n❌ Invalid Contact Person.")

        # =====================================
        # PHONE
        # =====================================

        while True:

            phone = input(
                "Phone: "
            ).strip()

            if Validators.validate_phone(phone):
                break

            print("\n❌ Invalid Phone Number.")

        # =====================================
        # EMAIL
        # =====================================

        while True:

            email = input(
                "Email: "
            ).strip()

            if Validators.validate_email(email):
                break

            print("\n❌ Invalid Email.")

        # =====================================
        # ADDRESS
        # =====================================

        while True:

            address = input(
                "Address: "
            ).strip()

            if Validators.validate_required(address):
                break

            print("\n❌ Address is required.")

        # =====================================
        # CREATE LABORATORY
        # =====================================

        LaboratoryRepository.create_laboratory(
            organization_id,
            laboratory_name,
            license_number,
            contact_person,
            phone,
            email,
            address
        )

        print("\n✅ Laboratory created successfully.")

    # =====================================
    # VIEW LABORATORIES
    # =====================================

    @staticmethod
    def view_laboratories(user_data):

        organization = OrganizationRepository.get_by_user_id(
            user_data["user_id"]
        )

        if not organization:
            print("\nOrganization not found.")
            return

        laboratories = LaboratoryRepository.get_laboratories_by_organization(
            organization.organization_id
        )

        if not laboratories:
            print("\nNo laboratories found.")
            return

        print("\n" + "=" * 90)
        print("LABORATORIES")
        print("=" * 90)

        for lab in laboratories:

            print(
                f"\nLab ID : {lab[0]}"
            )

            print(
                f"Name : {lab[1]}"
            )

            print(
                f"License : {lab[2]}"
            )

            print(
                f"Contact : {lab[3]}"
            )

            print(
                f"Phone : {lab[4]}"
            )

            print(
                f"Email : {lab[5]}"
            )

            print(
                f"Status : {lab[6]}"
            )

            print("-" * 90)

    # =====================================
    # UPDATE LABORATORY
    # =====================================

    @staticmethod
    def update_laboratory(user_data):

        organization = OrganizationRepository.get_by_user_id(
            user_data["user_id"]
        )

        if not organization:
            print("\n❌ Organization not found.")
            return

        organization_id = organization.organization_id

        while True:

            laboratory_id = input(
                "\nLaboratory ID: "
            ).strip()

            if (
                Validators.validate_integer(laboratory_id)
                and int(laboratory_id) > 0
            ):
                laboratory_id = int(laboratory_id)
                break

            print("\n❌ Invalid Laboratory ID.")

        if not LaboratoryRepository.laboratory_belongs_to_organization(
            organization_id,
            laboratory_id
        ):
            print(
                "\n❌ Laboratory does not belong "
                "to your organization."
            )
            return

        laboratory = LaboratoryRepository.get_laboratory_by_id(
            laboratory_id
        )

        if not laboratory:
            print("\n❌ Laboratory not found.")
            return

        # ORM attribute access

        print("\nCurrent Details")

        print(f"Name : {laboratory.laboratory_name}")
        print(f"License : {laboratory.license_number}")
        print(f"Contact : {laboratory.contact_person}")
        print(f"Phone : {laboratory.phone}")
        print(f"Email : {laboratory.email}")
        print(f"Address : {laboratory.address}")
        print(f"Status : {laboratory.status}")

        print("\nEnter New Details")

        # =====================================
        # CONTACT PERSON
        # =====================================

        while True:

            contact_person = input(
                "\nContact Person: "
            ).strip()

            if Validators.validate_contact_name(
                contact_person
            ):
                break

            print(
                "\n❌ Contact Person must contain only "
                "letters and spaces (2-100 characters)."
            )

        # =====================================
        # PHONE
        # =====================================

        while True:

            phone = input(
                "Phone: "
            ).strip()

            if Validators.validate_phone(phone):
                break

            print("\n❌ Invalid phone number.")

        # =====================================
        # EMAIL
        # =====================================

        while True:

            email = input(
                "Email: "
            ).strip()

            if Validators.validate_email(email):
                break

            print("\n❌ Invalid email.")

        # =====================================
        # ADDRESS
        # =====================================

        while True:

            address = input(
                "Address: "
            ).strip()

            if address:
                break

            print("\n❌ Address required.")

        # =====================================
        # STATUS
        # =====================================

        while True:

            status = input(
                "Status (ACTIVE/INACTIVE): "
            ).strip().upper()

            if status in ("ACTIVE", "INACTIVE"):
                break

            print("\n❌ Invalid status.")

        # =====================================
        # UPDATE LABORATORY
        # =====================================

        success = LaboratoryRepository.update_laboratory(
            laboratory_id,
            contact_person,
            phone,
            email,
            address,
            status
        )

        if success:
            print("\n✅ Laboratory updated successfully.")
        else:
            print("\n❌ Update failed.")

    # =====================================
    # VIEW ORGANIZATION DETAILS
    # =====================================

    @staticmethod
    def view_organization_details(user_data):

        organization = OrganizationRepository.get_by_user_id(
            user_data["user_id"]
        )

        if not organization:
            print("\nOrganization not found.")
            return

        print("\n" + "=" * 70)
        print("ORGANIZATION DETAILS")
        print("=" * 70)

        print(
            f"Organization ID : {organization.organization_id}"
        )

        print(
            f"Organization : {organization.organization_name}"
        )

        print(
            f"Contact Person : {organization.contact_person}"
        )

        print(f"Phone : {organization.phone}")
        print(f"Email : {organization.email}")
        print(f"Address : {organization.address}")

    # =====================================
    # UPDATE ORGANIZATION DETAILS
    # =====================================

    @staticmethod
    def update_organization_details(user_data):

        organization = OrganizationRepository.get_by_user_id(
            user_data["user_id"]
        )

        if not organization:
            print("\n❌ Organization not found.")
            return

        while True:

            contact_person = input(
                "\nContact Person: "
            ).strip()

            if Validators.validate_contact_name(
                contact_person
            ):
                break

            print(
                "\n❌ Contact Person must contain only "
                "letters and spaces (2-100 characters)."
            )

        while True:

            phone = input(
                "Phone: "
            ).strip()

            if Validators.validate_phone(phone):
                break

            print("\n❌ Invalid phone number.")

        while True:

            email = input(
                "Email: "
            ).strip()

            if Validators.validate_email(email):
                break

            print("\n❌ Invalid email.")

        while True:

            address = input(
                "Address: "
            ).strip()

            if address:
                break

            print("\n❌ Address required.")

        success = OrganizationRepository.update_organization(
            organization.organization_id,
            contact_person,
            phone,
            email,
            address
        )

        if success:
            print("\n✅ Organization updated successfully.")
        else:
            print("\n❌ Update failed.")

    # =====================================
    # ORGANIZATION SUMMARY
    # =====================================

    @staticmethod
    def manage_hospital_information(user_data):

        organization = OrganizationRepository.get_by_user_id(
            user_data["user_id"]
        )

        if not organization:
            print("\nOrganization not found.")
            return

        print("\n" + "=" * 70)
        print("ORGANIZATION SUMMARY")
        print("=" * 70)

        overview = OrganizationRepository.get_organization_overview(
            organization.organization_id
        )

        print(
            f"Organization : {organization.organization_name}"
        )

        print(
            f"Doctors : {overview['doctor_count']}"
        )

        print(
            f"Laboratories : {overview['laboratory_count']}"
        )

    # =====================================
    # VIEW ASSOCIATED DOCTORS
    # =====================================

    @staticmethod
    def view_associated_doctors(user_data):

        organization = OrganizationRepository.get_by_user_id(
            user_data["user_id"]
        )

        if not organization:
            print("\n❌ Organization not found.")
            return

        doctors = OrganizationRepository.get_organization_doctors(
            organization.organization_id
        )

        if not doctors:
            print("\nNo associated doctors found.")
            return

        print("\n" + "=" * 100)
        print("ASSOCIATED DOCTORS")
        print("=" * 100)

        for doctor in doctors:

            print(
                f"\nProvider ID : {doctor[0]}"
            )

            print(
                f"Doctor Name : {doctor[1]} {doctor[2]}"
            )

            print(
                f"Specialty : {doctor[4] or 'N/A'}"
            )

            print(
                f"Employment : {doctor[7]}"
            )

            print(
                f"Status : {doctor[8]}"
            )

            print(
                f"Joined On : {doctor[9]}"
            )

            print(
                f"License No : {doctor[3]}"
            )

            print(
                f"Phone : {doctor[5] or 'N/A'}"
            )

            print("-" * 100)