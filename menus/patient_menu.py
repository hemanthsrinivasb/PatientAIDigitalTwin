# menus/patient_menu.py

import logging

from services.dashboard_service import DashboardService
from services.appointment_service import AppointmentService
from services.timeline_service import TimelineService
from services.ehr_service import EhrService
from services.document_service import DocumentService
from services.profile_service import ProfileService
from services.settings_service import SettingsService
from services.consent_service import ConsentService
from services.assistant_service import AssistantService
from services.reconciliation_service import ReconciliationService
from services.patient_record_service import PatientRecordService
from services.health_summary_service import HealthSummaryService


logger = logging.getLogger(__name__)


def export_summary(user_data):
    path = HealthSummaryService.export(user_data)
    print(f"\n✅ Health summary saved to {path}")


EXTRA_ACTIONS = {
    "10": PatientRecordService.show_medications,
    "11": PatientRecordService.show_notifications,
    "12": PatientRecordService.show_access_history,
    "13": export_summary,
}


def display_patient_menu(user_data):
    """
    Display Patient Dashboard Menu
    """

    print("\n" + "=" * 70)
    print("PATIENT PORTAL")
    print("=" * 70)

    print(
        f"Welcome : {user_data['username']} "
        f"({user_data['role']})"
    )

    print("=" * 70)

    print("1. Dashboard")
    print("2. Appointments")
    print("3. Timelines")
    print("4. Unified EHR")
    print("5. My Documents")
    print("6. My Profile")
    print("7. Consents")
    print("8. Settings")
    print("9. AI Assistant")
    print("10. Medications & Follow-ups")
    print(f"11. Notifications ({PatientRecordService.unread_count(user_data)} new)")
    print("12. Who Accessed My Records")
    print("13. Export Health Summary (PDF)")
    print("14. Logout")

    print("=" * 70)


def patient_menu(user_data):
    """
    Main Patient Menu
    """

    # Retry any document whose processing did not complete.
    ReconciliationService.run_and_report(user_data)

    while True:

        display_patient_menu(user_data)

        choice = input(
            "\nEnter your choice: "
        ).strip()

        if choice == "1":
            DashboardService.view_dashboard(
                user_data
            )

        elif choice == "2":
            appointment_menu(
                user_data
            )

        elif choice == "3":
            TimelineService.view_timeline(
                user_data
            )

        elif choice == "4":
            EhrService.view_ehr(
                user_data
            )

        elif choice == "5":
            DocumentService.documents_menu(
                user_data
            )

        elif choice == "6":
            ProfileService.profile_menu(
                user_data
            )
        
        elif choice == "7":
            ConsentService.consent_menu(
                user_data
            )

        elif choice == "8":
            SettingsService.settings_menu(
                user_data
            )

        elif choice == "9":
            AssistantService.chat(
                user_data
            )

        elif choice in EXTRA_ACTIONS:
            try:
                EXTRA_ACTIONS[choice](user_data)
            except PermissionError as error:
                print(f"\n❌ Access denied: {error}")
            except Exception:
                logger.exception("Patient menu action failed.")
                print("\n❌ The action could not be completed.")

        elif choice == "14":

            print(
                "\n✅ Logout Successful"
            )
            return

        else:

            print(
                "\n❌ Invalid Choice."
            )


def appointment_menu(user_data):
    """
    Appointment Sub Menu
    """

    while True:

        print("\n" + "=" * 60)
        print("APPOINTMENTS")
        print("=" * 60)

        print("1. Create Appointment")
        print("2. View Appointments")
        print("3. Cancel Appointment")
        print("4. Reschedule Appointment")
        print("5. My Waitlist")
        print("6. Back")

        print("=" * 60)
        AppointmentService.show_availability_changes(user_data)

        choice = input(
            "\nEnter your choice: "
        ).strip()

        if choice == "1":

            AppointmentService.create_appointment(
                user_data
            )

        elif choice == "2":

            AppointmentService.view_appointments(
                user_data
            )

        elif choice == "3":

            AppointmentService.cancel_appointment(
                user_data
            )

        elif choice == "4":

            AppointmentService.reschedule_appointment(
                user_data
            )

        elif choice == "5":

            AppointmentService.show_waitlist(
                user_data
            )

        elif choice == "6":

            return

        else:

            print(
                "\n❌ Invalid Choice."
            )