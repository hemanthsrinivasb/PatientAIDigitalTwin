# main.py

from database import (
    initialize_system
)

from menus.home_menu import (
    start_application
)


def run():

    try:

        print("\n")

        print("=" * 80)
        print(
            "AI PATIENT DIGITAL TWIN PLATFORM"
            .center(80)
        )
        print("=" * 80)

        initialize_system()

        start_application()

    except KeyboardInterrupt:

        print(
            "\n\nApplication terminated by user."
        )

    except Exception as ex:

        print(
            f"\nUnexpected Error: "
            f"{str(ex)}"
        )


if __name__ == "__main__":

    run()