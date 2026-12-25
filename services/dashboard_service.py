from repository.patient_repository import PatientRepository

from repository.dashboard_repository import DashboardRepository


class DashboardService:

    # ======================================
    # VIEW PATIENT DASHBOARD
    # ======================================

    @staticmethod
    def view_dashboard(user_data):
        """
        Display Patient Dashboard.
        """

        patient = PatientRepository.get_patient_by_user(
            user_data["user_id"]
        )

        if patient is None:

            print("\n❌ Patient record not found.")
            return

        patient_id = patient.patient_id

        total_appointments = (
            DashboardService.get_total_appointments(
                patient_id
            )
        )

        total_prescriptions = (
            DashboardService.get_total_prescriptions(
                patient_id
            )
        )

        upcoming_followups = (
            DashboardService.get_followup_count(
                patient_id
            )
        )

        unread_notifications = (
            DashboardService.get_unread_notifications(
                patient_id
            )
        )

        latest_consultation = (
            DashboardService.get_latest_consultation(
                patient_id
            )
        )

        print("\n" + "=" * 70)
        print("PATIENT DASHBOARD")
        print("=" * 70)

        print(
            f"Patient : "
            f"{patient.first_name} {patient.last_name}"
        )

        print(f"MRN : {patient.mrn}")

        print("=" * 70)

        print(
            f"Total Appointments : "
            f"{total_appointments}"
        )

        print(
            f"Total Prescriptions : "
            f"{total_prescriptions}"
        )

        print(
            f"Upcoming Followups : "
            f"{upcoming_followups}"
        )

        print(
            f"Unread Notifications : "
            f"{unread_notifications}"
        )

        print("=" * 70)

        if latest_consultation:

            print(
                f"Latest Consultation : "
                f"{latest_consultation}"
            )

        else:

            print("Latest Consultation : N/A")

        print("=" * 70)

        input(
            "\nPress ENTER to continue..."
        )

    # ======================================
    # TOTAL APPOINTMENTS
    # ======================================

    @staticmethod
    def get_total_appointments(patient_id):
        """
        Count patient appointments.
        """

        return DashboardRepository.get_total_appointments(
            patient_id
        )

    # ======================================
    # TOTAL PRESCRIPTIONS
    # ======================================

    @staticmethod
    def get_total_prescriptions(patient_id):
        """
        Count patient prescriptions.
        """

        return DashboardRepository.get_total_prescriptions(
            patient_id
        )

    # ======================================
    # UPCOMING FOLLOWUPS
    # ======================================

    @staticmethod
    def get_followup_count(patient_id):
        """
        Count scheduled future followups.
        """

        return DashboardRepository.get_followup_count(
            patient_id
        )

    # ======================================
    # UNREAD NOTIFICATIONS
    # ======================================

    @staticmethod
    def get_unread_notifications(patient_id):
        """
        Count patient notifications.
        """

        return DashboardRepository.get_unread_notifications(
            patient_id
        )

    # ======================================
    # LATEST CONSULTATION
    # ======================================

    @staticmethod
    def get_latest_consultation(patient_id):
        """
        Retrieve latest consultation date.
        """

        return DashboardRepository.get_latest_consultation(
            patient_id
        )