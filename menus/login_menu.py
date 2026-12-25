from services.auth_service import AuthService
from utils.validators import Validators
from menus.patient_menu import patient_menu
from menus.doctor_menu import doctor_menu
from menus.organization_menu import organization_menu
from utils.helpers import Helpers


MAX_LOGIN_ATTEMPTS = 3



def login_menu():
    """
    Login Menu

    Responsibilities:
    - Validate email format
    - Validate password input
    - Authenticate user
    - Limit failed login attempts
    - Redirect users based on role
    - Return to home menu after failure
    """

    print("\n" + "=" * 60)
    print("LOGIN")
    print("=" * 60)

    failed_attempts = 0

    while failed_attempts < MAX_LOGIN_ATTEMPTS:

        # ---------------------------------
        # EMAIL VALIDATION
        # ---------------------------------

        while True:

            email = input(
                "\nEmail: "
            ).strip()

            if Validators.validate_email(email):
                break

            print(
                "\n❌ Invalid Email Format."
            )

        # An unknown email goes straight back to the home menu.
        if not AuthService.account_exists(email):
            print("\n❌ Account not found. Please register first.")
            return

        # ---------------------------------
        # PASSWORD VALIDATION
        # ---------------------------------

        password = Helpers.masked_input(
            "Password: "
        )

        if not password.strip():

            print(
                "\n❌ Password cannot be empty."
            )

            continue

        # ---------------------------------
        # AUTHENTICATION
        # ---------------------------------

        success, result = AuthService.login(
            email=email,
            password=password
        )

        # ---------------------------------
        # SUCCESSFUL LOGIN
        # ---------------------------------

        if success:

            user_data = result

            print(
                "\n✅ Login Successful"
            )

            print(
                f"Welcome {user_data['username']}"
            )

            role = user_data["role"]

            # PATIENT
            if role == "PATIENT":

                patient_menu(user_data)

            # DOCTOR
            elif role == "DOCTOR":

                doctor_menu(user_data)

            # ORGANIZATION
            elif role == "ORGANIZATION":

                organization_menu(user_data)

            # UNSUPPORTED ROLE
            else:

                print(
                    f"\n❌ Unsupported user role: {role}"
                )

                print(
                    "Please contact the administrator."
                )

            return

        # ---------------------------------
        # FAILED LOGIN
        # ---------------------------------

        failed_attempts += 1

        remaining_attempts = (
            MAX_LOGIN_ATTEMPTS - failed_attempts
        )

        print(
            f"\n❌ {result}"
        )

        if remaining_attempts > 0:

            print(
                f"Remaining attempts: "
                f"{remaining_attempts}"
            )

    # ---------------------------------
    # MAXIMUM ATTEMPTS REACHED
    # ---------------------------------

    print(
        "\n🔒 Maximum login attempts reached."
    )

    print(
        "Too many failed login attempts."
    )

    print(
        "Please return to the Home Menu "
        "and try again later."
    )

    input(
        "\nPress ENTER to return "
        "to Home Menu..."
    )