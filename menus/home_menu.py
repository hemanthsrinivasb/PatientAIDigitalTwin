# menus/home_menu.py

from menus.registration_menu import registration_menu
from menus.login_menu import login_menu


def display_welcome_banner():
    print("\n" + "=" * 70)
    print("          AI POWERED PATIENT DIGITAL TWIN PLATFORM")
    print("=" * 70)
    print("Healthcare Copilot | Care Coordination | Digital Twin")
    print("=" * 70)


def display_main_menu():
    print("\nPlease select an option:")
    print("1. Register")
    print("2. Login")
    print("3. Exit")


def validate_choice(choice: str) -> bool:
    return choice in ["1", "2", "3"]


def start_application():
    while True:

        display_welcome_banner()
        display_main_menu()

        choice = input("\nEnter your choice: ").strip()

        if not validate_choice(choice):
            print("\n❌ Invalid option. Please select 1, 2, or 3.")
            continue

        if choice == "1":
            registration_menu()

        elif choice == "2":
            login_menu()

        elif choice == "3":
            print("\nThank you for using AI Patient Digital Twin Platform.")
            print("Goodbye!")
            break