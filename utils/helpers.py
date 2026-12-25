from datetime import datetime

from utils.validators import Validators

import os
import sys

try:
    import msvcrt          # Windows
except ImportError:
    msvcrt = None          # Linux
    import termios
    import tty


class Helpers:
    # =====================================
    # PASSWORD MASKER
    # =====================================

    @staticmethod
    def masked_input(prompt="Password: "):
        """
        Read password input while displaying
        asterisks instead of actual characters.

        Works in Windows and Linux terminals.
        """

        print(prompt, end="", flush=True)

        if msvcrt is None:
            return Helpers._masked_input_posix()

        password = ""

        while True:

            ch = msvcrt.getwch()

            if ch in ("\r", "\n"):
                print()
                break

            elif ch == "\x08":

                if password:
                    password = password[:-1]

                    print(
                        "\b \b",
                        end="",
                        flush=True
                    )

            elif ch in ("\x00", "\xe0"):

                # Ignore special keys
                msvcrt.getwch()

            elif ch.isprintable():

                password += ch

                print(
                    "*",
                    end="",
                    flush=True
                )

        return password

    @staticmethod
    def _masked_input_posix():
        if not sys.stdin.isatty():          # piped input, e.g. scripts
            return sys.stdin.readline().rstrip("\n")

        fd = sys.stdin.fileno()
        previous = termios.tcgetattr(fd)
        password = ""
        try:
            tty.setcbreak(fd)               # Ctrl+C still works
            while True:
                data = os.read(fd, 1024).decode("utf-8", errors="ignore")
                if data.startswith("\x1b"):     # arrow and function keys
                    continue
                for ch in data:
                    if ch in ("\r", "\n"):
                        print()
                        return password
                    if ch == "\x04":            # Ctrl+D
                        raise EOFError
                    if ch in ("\x7f", "\x08"):  # Backspace
                        if password:
                            password = password[:-1]
                            print("\b \b", end="", flush=True)
                    elif ch.isprintable():
                        password += ch
                        print("*", end="", flush=True)
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, previous)

    # =====================================
    # HEADER
    # =====================================

    @staticmethod
    def print_header(title):

        print("\n")

        print("=" * 80)

        print(title.center(80))

        print("=" * 80)

    # =====================================
    # SUB HEADER
    # =====================================

    @staticmethod
    def print_sub_header(title):

        print("\n")

        print("-" * 80)

        print(title)

        print("-" * 80)

    # =====================================
    # SUCCESS
    # =====================================

    @staticmethod
    def success(message):

        print(f"\n✅ {message}")

    # =====================================
    # ERROR
    # =====================================

    @staticmethod
    def error(message):

        print(f"\n❌ {message}")

    # =====================================
    # WARNING
    # =====================================

    @staticmethod
    def warning(message):

        print(f"\n⚠️ {message}")

    # =====================================
    # PAUSE
    # =====================================

    @staticmethod
    def pause():

        input(
            "\nPress ENTER to continue..."
        )

    # =====================================
    # CURRENT TIMESTAMP
    # =====================================

    @staticmethod
    def current_timestamp():

        return datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )

    # =====================================
    # CONFIRMATION
    # =====================================

    @staticmethod
    def confirm(message):

        choice = input(
            f"\n{message} (Y/N): "
        )

        return choice.upper() == "Y"

    # =====================================
    # SCREEN BREAK
    # =====================================

    @staticmethod
    def line():

        print("-" * 80)

    # =====================================
    # VALID EMAIL
    # =====================================

    @staticmethod
    def get_valid_email():

        while True:

            value = input(
                "Email: "
            ).strip()

            if Validators.validate_email(
                    value):
                return value

            print(
                "\n❌ Invalid Email."
            )

    # =====================================
    # VALID PASSWORD
    # =====================================

    @staticmethod
    def get_valid_password():

        while True:

            value = input(
                "Password: "
            ).strip()

            if Validators.validate_password(
                    value):
                return value

            print(
                "\n❌ Password must:"
            )
            print(
                "   - Be at least 8 characters"
            )
            print(
                "   - Contain one uppercase letter"
            )
            print(
                "   - Contain one lowercase letter"
            )
            print(
                "   - Contain one number"
            )

    # =====================================
    # VALID PHONE
    # =====================================

    @staticmethod
    def get_valid_phone():

        while True:

            value = input(
                "Phone: "
            ).strip()

            if Validators.validate_phone(
                    value):
                return value

            print(
                "\n❌ Invalid phone number."
            )

    # =====================================
    # VALID GENDER
    # =====================================

    @staticmethod
    def get_valid_gender():

        while True:

            value = input(
                "Gender "
                "(MALE/FEMALE/OTHER): "
            ).strip().upper()

            if Validators.validate_gender(
                    value):
                return value

            print(
                "\n❌ Invalid Gender."
            )

    # =====================================
    # VALID INTEGER
    # =====================================

    @staticmethod
    def get_valid_integer(prompt):

        while True:

            value = input(
                prompt
            ).strip()

            if Validators.validate_integer(
                    value):
                return int(value)

            print(
                "\n❌ Enter a valid number."
            )