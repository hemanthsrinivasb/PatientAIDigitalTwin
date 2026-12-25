# utils/validators.py

import re
from datetime import (
    datetime,
    timedelta
)


class Validators:

    @staticmethod
    def validate_name(name):

        if not name:
            return False

        return name.replace(
            " ", ""
        ).isalpha()
    
    
    # =====================================
    # REQUIRED FIELD
    # =====================================

    @staticmethod
    def validate_required(value):

        if value is None:
            return False

        return len(str(value).strip()) > 0

    # =====================================
    # EMAIL
    # =====================================

    @staticmethod
    def validate_email(email, role=None):
        """
        Validate an email address using practical
        application-level validation rules.

        Supports:
        - General email validation
        - Optional role-specific domain policies
        - Case-insensitive domain matching

        Returns:
            bool
        """

        if not isinstance(email, str):
            return False

        email = email.strip()

        # ---------------------------------
        # BASIC VALIDATION
        # ---------------------------------

        if not email or len(email) > 254:
            return False

        if email.count("@") != 1:
            return False

        local, domain = email.rsplit("@", 1)

        if not local or not domain:
            return False

        if len(local) > 64:
            return False

        if len(domain) > 253:
            return False

        # ---------------------------------
        # LOCAL PART VALIDATION
        # ---------------------------------

        local_pattern = (
            r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+"
            r"(?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*"
        )

        if not re.fullmatch(local_pattern, local):
            return False

        # ---------------------------------
        # DOMAIN VALIDATION
        # ---------------------------------

        domain = domain.lower()

        if "." not in domain:
            return False

        labels = domain.split(".")

        for label in labels:

            if not 1 <= len(label) <= 63:
                return False

            if not re.fullmatch(
                r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?",
                label
            ):
                return False

        # Require alphabetic TLD of 2-63 characters
        if not re.fullmatch(r"[a-z]{2,63}", labels[-1]):
            return False

        # ---------------------------------
        # ROLE-SPECIFIC DOMAIN POLICY
        # ---------------------------------

        allowed_domains = {
            "patient": None,
            "doctor": None,
            "organization": None
        }

        if role is None:
            return True

        if not isinstance(role, str):
            return False

        role = role.lower()

        if role not in allowed_domains:
            return False

        domains = allowed_domains[role]

        if domains is None:
            return True

        return domain in domains  

  
    @staticmethod
    def validate_followup_date(date_str):
        try:
            date_value = datetime.strptime(
                date_str,
                "%Y-%m-%d"
            ).date()

            today = datetime.today().date()

            return (
                today <= date_value <=
                today + timedelta(days=365)
            )

        except ValueError:
            return False
    # =====================================
    # PASSWORD
    # =====================================

    @staticmethod
    def validate_password(password):

        if len(password) < 8:
            return False

        if not re.search(
            r"[A-Z]",
            password
        ):
            return False

        if not re.search(
            r"[a-z]",
            password
        ):
            return False

        if not re.search(
            r"\d",
            password
        ):
            return False

        return True

    # =====================================
    # PASSWORD CONFIRMATION
    # =====================================

    @staticmethod
    def validate_password_confirmation(
            password,
            confirm_password):

        return (
            password ==
            confirm_password
        )

    # =====================================
    # USERNAME
    # =====================================

    @staticmethod
    def validate_username(username):

        return (
            len(username.strip()) >= 3
        )

    # =====================================
    # PHONE
    # =====================================

    @staticmethod
    def validate_phone(phone):

        return bool(
            re.fullmatch(
                r"[6-9][0-9]{9}",
                phone
            )
        )
    # =====================================
    # NAME
    # =====================================

    @staticmethod
    def validate_name(name):

        pattern = (
            r"^[A-Za-z ]+$"
        )

        return bool(
            re.match(pattern, name)
        )

    # =====================================
    # GENDER
    # =====================================

    @staticmethod
    def validate_gender(gender):

        return gender.upper() in [

            "MALE",

            "FEMALE",

            "OTHER"
        ]

    # =====================================
    # BLOOD GROUP
    # =====================================

    @staticmethod
    def validate_blood_group(
            blood_group):

        valid_groups = [

            "A+",
            "A-",

            "B+",
            "B-",

            "AB+",
            "AB-",

            "O+",
            "O-"
        ]

        return (
            blood_group.upper()
            in valid_groups
        )

    # =====================================
    # INTEGER
    # =====================================

    @staticmethod
    def validate_integer(value):
        try:
            value = int(value)
            return 0 <= value < 100
        except (ValueError, TypeError):
            return False
    
    # =====================================
    # ALLERGIES
    # =====================================

    @staticmethod
    def validate_allergies(allergies):

        if allergies == "":
            return True

        return len(allergies.strip()) <= 500


    # =====================================
    # MEDICAL HISTORY
    # =====================================

    @staticmethod
    def validate_medical_history(history):

        if history == "":
            return True

        return len(history.strip()) <= 2000
    # =====================================
    # MARITAL STATUS
    # =====================================

    @staticmethod
    def validate_marital_status(status):

        valid_statuses = [
            "SINGLE",
            "MARRIED",
            "DIVORCED",
            "WIDOWED"
        ]

        return status.upper() in valid_statuses

    # =====================================
    # EMERGENCY CONTACT NAME
    # =====================================

    @staticmethod
    def validate_contact_name(name):

        if not name:
            return False

        return bool(
            re.fullmatch(
                r"[A-Za-z ]{2,100}",
                name.strip()
            )
        )

    # =====================================
    # POSITIVE INTEGER
    # =====================================

    @staticmethod
    def validate_positive_integer(
            value):

        try:

            return int(value) > 0

        except Exception:

            return False

    # =====================================
    # DATE
    # =====================================

    @staticmethod
    def validate_date(date_string):

        try:

            datetime.strptime(
                date_string,
                "%Y-%m-%d"
            )

            return True

        except ValueError:

            return False

    # =====================================
    # TIME
    # =====================================

    @staticmethod
    def validate_time(time_string):

        try:

            datetime.strptime(
                time_string,
                "%H:%M"
            )

            return True

        except ValueError:

            return False
        
    # LICENSE NUMBER VALIDATOR
    
    @staticmethod
    def validate_license_number(license_number):
        if not license_number:
            return False

        license_number = license_number.strip()

        # 5-20 characters, letters, numbers, hyphen allowed
        return bool(
            re.fullmatch(
                r"^[A-Za-z0-9-]{5,20}$",
                license_number
            )
        )
    # =====================================
    # FUTURE DATE
    # =====================================

    @staticmethod
    def validate_future_date(
            date_string):

        try:

            selected_date = (
                datetime.strptime(
                    date_string,
                    "%Y-%m-%d"
                )
            )

            return (
                selected_date.date()
                >= datetime.now().date()
            )

        except Exception:

            return False

    # =====================================
# APPOINTMENT DATE
# =====================================

@staticmethod
def validate_appointment_date(
        date_string):

    try:

        appointment_date = (
            datetime.strptime(
                date_string,
                "%Y-%m-%d"
            ).date()
        )

        today = (
            datetime.now().date()
        )

        max_allowed_date = (
            today +
            timedelta(days=10)
        )

        return (
            today <
            appointment_date <=
            max_allowed_date
        )

    except Exception:

        return False
    # =====================================
    # MENU CHOICE
    # =====================================

    @staticmethod
    def validate_menu_choice(
            choice,
            valid_choices):

        return (
            choice in valid_choices
        )

    # =====================================
    # FILE PATH
    # =====================================

    @staticmethod
    def validate_file_path(
            file_path):

        return len(
            file_path.strip()
        ) > 0

    # =====================================
    # LICENSE NUMBER
    # =====================================

    @staticmethod
    def validate_license_number(
            license_number):

        return (
            len(
                license_number.strip()
            ) >= 5
        )

    # =====================================
    # MRN
    # =====================================

    @staticmethod
    def validate_mrn(mrn):

        return (
            len(
                mrn.strip()
            ) >= 3
        )
    
    @staticmethod
    def validate_username(username):

        if not username:
            return False

        if username != username.strip():
            return False

        return bool(
            re.match(
                r"^[A-Za-z0-9_]{3,30}$",
                username
            )
        )