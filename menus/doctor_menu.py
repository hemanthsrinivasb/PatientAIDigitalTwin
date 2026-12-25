# menus/doctor_menu.py

from services.doctor_self_service import DoctorSelfService
from services.appointment_service import AppointmentService
from services.profile_service import ProfileService
from services.settings_service import SettingsService
from services.doctor_service import DoctorService
from services.doctor_patient_service import DoctorPatientService


def display_doctor_menu(user_data):
    """
    Display Doctor Portal Menu
    """

    print("\n" + "=" * 70)
    print("DOCTOR PORTAL")
    print("=" * 70)

    print(
        f"Welcome Dr. {user_data['username']} "
        f"({user_data['role']})"
    )

    print("=" * 70)

    print("1. Appointments")
    print("2. Prescriptions")
    print("3. My Profile")
    print("4. Settings")
    print("5. Patient EHR & Clinical Assistant")
    print(f"6. Notifications ({DoctorSelfService.unread_count(user_data)} new)")
    print("7. My Availability")
    print("8. Logout")

    print("=" * 70)


def doctor_menu(user_data):
    """
    Main Doctor Menu Controller
    """

    while True:

        display_doctor_menu(user_data)

        choice = input(
            "\nEnter your choice: "
        ).strip()

        if choice == "1":

            appointment_menu(user_data)

        elif choice == "2":

            prescription_menu(user_data)

        elif choice == "3":

            ProfileService.profile_menu(
                user_data
            )

        elif choice == "4":

            SettingsService.settings_menu(
                user_data
            )

        elif choice == "5":

            DoctorPatientService.patient_workspace(
                user_data
            )

        elif choice == "6":

            DoctorSelfService.show_notifications(user_data)

        elif choice == "7":

            DoctorSelfService.availability_menu(user_data)

        elif choice == "8":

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
    Doctor Appointment Management
    """

    while True:

        print("\n" + "=" * 60)
        print("DOCTOR APPOINTMENTS")
        print("=" * 60)

        print("1. View Pending Appointments")
        print("2. Accept Appointment")
        print("3. Reject Appointment")
        print("4. Consultation Queue")
        print("5. Start Consultation")
        print("6. Completed Consultations")
        print("7. Pre-visit Brief")
        print("8. Back")


        print("=" * 60)

        choice = input(
            "\nEnter your choice: "
        ).strip()

        if choice == "1":

            AppointmentService.view_pending_appointments(
                user_data
            )

        elif choice == "2":

            AppointmentService.accept_appointment(
                user_data
            )

        elif choice == "3":

            AppointmentService.reject_appointment(
                user_data
            )

        elif choice == "4":

            AppointmentService.view_consultation_queue(
                user_data
            )

        elif choice == "5":

            AppointmentService.start_consultation(
                user_data
            )

        elif choice == "6":

            AppointmentService.view_completed_consultations(
                user_data
            )

        elif choice == "7":

            AppointmentService.view_pre_visit_brief(
                user_data
            )

        elif choice == "8":

            return
        else:

            print(
                "\n❌ Invalid Choice."
            )


def prescription_menu(user_data):

    while True:

        print("\n" + "=" * 60)
        print("PRESCRIPTION MANAGEMENT")
        print("=" * 60)

        print("1. View Prescriptions")
        print("2. Update Prescription")
        print("3. View Patient Prescription History")
        print("4. Back")

        print("=" * 60)

        choice = input(
            "\nEnter your choice: "
        ).strip()

        if choice == "1":

            DoctorService.view_prescriptions(
                user_data
            )

        elif choice == "2":

            DoctorService.update_prescription(
                user_data
            )

        elif choice == "3":

            DoctorService.view_patient_prescription_history(
                user_data
            )

        elif choice == "4":

            return

        else:

            print(
                "\n❌ Invalid Choice."
            )