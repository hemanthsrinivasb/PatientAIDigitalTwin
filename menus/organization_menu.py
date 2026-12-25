# menus/organization_menu.py

from services.organization_service import OrganizationService
from services.profile_service import ProfileService
from services.settings_service import SettingsService
from services.assistant_service import AssistantService


def display_organization_menu(user_data):
    """
    Display Organization Portal
    """

    print("\n" + "=" * 70)
    print("ORGANIZATION PORTAL")
    print("=" * 70)

    print(
        f"Welcome {user_data['username']} "
        f"({user_data['role']})"
    )

    print("=" * 70)

    print("1. Manage Doctors")
    print("2. Manage Labs")
    print("3. Manage Organization")
    print("4. Settings")
    print("5. Organization Assistant")
    print("6. Logout")

    print("=" * 70)


def organization_menu(user_data):
    """
    Main Organization Menu
    """

    while True:

        display_organization_menu(user_data)

        choice = input(
            "\nEnter your choice: "
        ).strip()

        if choice == "1":

            manage_doctors_menu(
                user_data
            )

        elif choice == "2":

            labs_menu(
                user_data
            )

        elif choice == "3":

            manage_organization_menu(
                user_data
            )

    

        elif choice == "4":

            SettingsService.settings_menu(
                user_data
            )

        elif choice == "5":

            AssistantService.chat(
                user_data
            )

        elif choice == "6":

            print(
                "\n✅ Logout Successful"
            )

            return

        else:

            print(
                "\n❌ Invalid Choice."
            )


def manage_doctors_menu(user_data):
    """
    Doctor Management Menu
    """

    while True:

        print("\n" + "=" * 60)
        print("MANAGE DOCTORS")
        print("=" * 60)

        print("1. Add Doctor")
        print("2. View Doctors")
        print("3. Update Doctor Details")
        print("4. Remove Doctor Association")
        print("5. Back")

        print("=" * 60)

        choice = input(
            "\nEnter your choice: "
        ).strip()

        if choice == "1":

            OrganizationService.add_doctor(
                user_data
            )

        elif choice == "2":

            OrganizationService.view_doctors(
                user_data
            )

        elif choice == "3":

            OrganizationService.update_doctor(
                user_data
            )

        elif choice == "4":

            OrganizationService.remove_doctor(
                user_data
            )


        elif choice == "5":

            return

        else:

            print(
                "\n❌ Invalid Choice."
            )


def labs_menu(user_data):
    """
    Laboratory Management
    """

    while True:

        print("\n" + "=" * 60)
        print("LABORATORY MANAGEMENT")
        print("=" * 60)

        print("1. Add Laboratory")
        print("2. View Laboratories")
        print("3. Update Laboratory")
        print("4. Back")

        print("=" * 60)

        choice = input(
            "\nEnter your choice: "
        ).strip()

        if choice == "1":

            OrganizationService.add_laboratory(
                user_data
            )

        elif choice == "2":

            OrganizationService.view_laboratories(
                user_data
            )

        elif choice == "3":

            OrganizationService.update_laboratory(
                user_data
            )


        elif choice == "4":

            return

        else:

            print(
                "\n❌ Invalid Choice."
            )


def manage_organization_menu(user_data):
    """
    Organization Management
    """

    while True:

        print("\n" + "=" * 60)
        print("ORGANIZATION MANAGEMENT")
        print("=" * 60)

        print("1. Organization Profile")
        print("2. Update Organization Profile")
        print("3. Organization Summary")
        print("4. Associated Doctors")
        print("5. Laboratories")
        print("6. Back")

        print("=" * 60)

        choice = input(
            "\nEnter your choice: "
        ).strip()

        if choice == "1":

            OrganizationService.view_organization_details(
                user_data
            )

        elif choice == "2":

            OrganizationService.update_organization_details(
                user_data
            )

        elif choice == "3":

            OrganizationService.manage_hospital_information(
                user_data
            )

        elif choice == "4":

            OrganizationService.view_associated_doctors(
                user_data
            )

        elif choice == "5":

            OrganizationService.view_laboratories(
                user_data
            )

        elif choice == "6":

            return

        else:

            print(
                "\n❌ Invalid Choice."
            )