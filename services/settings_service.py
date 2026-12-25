from getpass import getpass

from services.auth_service import AuthService
from utils.validators import Validators


class SettingsService:

    # =====================================
    # SETTINGS MENU
    # =====================================

    @staticmethod
    def settings_menu(user_data):

        while True:

            print("\n" + "=" * 60)
            print("SETTINGS")
            print("=" * 60)

            print("1. Change Password")
            print("2. Account Information")
            print("3. Security Information")
            print("4. Back")

            print("=" * 60)

            choice = input(
                "\nEnter your choice: "
            ).strip()

            if choice == "1":

                SettingsService.change_password(
                    user_data
                )

            elif choice == "2":

                SettingsService.account_information(
                    user_data
                )

            elif choice == "3":

                SettingsService.security_information()

            elif choice == "4":

                return

            else:

                print("\n❌ Invalid Choice.")

    # =====================================
    # CHANGE PASSWORD
    # =====================================

    @staticmethod
    def change_password(user_data):

        print("\nCHANGE PASSWORD")
        print("-" * 40)

        current_password = getpass(
            "Current Password: "
        )

        # =====================================
        # VALIDATE NEW PASSWORD
        # =====================================

        while True:

            new_password = getpass(
                "New Password: "
            )

            if Validators.validate_password(
                new_password
            ):
                break

            print("\n❌ Password must:")
            print(" - Be at least 8 characters")
            print(" - Have one uppercase letter")
            print(" - Have one lowercase letter")
            print(" - Have one number")

        # =====================================
        # CONFIRM PASSWORD
        # =====================================

        while True:

            confirm_password = getpass(
                "Confirm Password: "
            )

            if new_password == confirm_password:
                break

            print(
                "\n❌ Passwords do not match."
            )

        # =====================================
        # UPDATE PASSWORD USING AUTH SERVICE
        # =====================================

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

    # =====================================
    # ACCOUNT INFORMATION
    # =====================================

    @staticmethod
    def account_information(user_data):

        print("\nACCOUNT INFORMATION")
        print("-" * 40)

        print(
            f"User ID : {user_data['user_id']}"
        )

        print(
            f"Username : {user_data['username']}"
        )

        print(
            f"Email : {user_data['email']}"
        )

        print(
            f"Role : {user_data['role']}"
        )

        input(
            "\nPress ENTER to continue..."
        )

    # =====================================
    # SECURITY INFORMATION
    # =====================================

    @staticmethod
    def security_information():

        print("\nSECURITY INFORMATION")
        print("-" * 40)

        print(
            "Password Hashing : PBKDF2-SHA256"
        )

        print(
            "Authentication : Role Based Access Control"
        )

        print(
            "Authorization : PATIENT / DOCTOR / ORGANIZATION"
        )

        print(
            "Database : SQLite"
        )

        print(
            "ORM : SQLAlchemy 2.x"
        )

        print(
            "Database Access : SQLAlchemy ORM"
        )

        print(
            "Query Security : Parameterized Queries"
        )

        input(
            "\nPress ENTER to continue..."
        )