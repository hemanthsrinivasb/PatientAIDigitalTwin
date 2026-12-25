# menus/registration_menu.py

from menus.register_forms import (
    register_patient_form,
    register_doctor_form,
    register_organization_form
)


def display_registration_menu():
    print("\n" + "=" * 60)
    print("                 REGISTRATION PORTAL")
    print("=" * 60)
    print("Select your role")
    print()
    print("1. Patient")
    print("2. Doctor")
    print("3. Organization")
    print("4. Back")
    print("=" * 60)


def validate_choice(choice: str) -> bool:
    return choice in ["1", "2", "3", "4"]


def registration_menu():
    """
    Registration Menu Controller

    Handles role selection and routes users
    to the appropriate registration form.
    """

    while True:

        display_registration_menu()

        choice = input("\nEnter your choice: ").strip()

        if not validate_choice(choice):
            print("\n❌ Invalid selection.")
            print("Please enter 1, 2, 3 or 4.")
            continue

        if choice == "1":
            register_patient_form()

        elif choice == "2":
            register_doctor_form()

        elif choice == "3":
            register_organization_form()

        elif choice == "4":
            return