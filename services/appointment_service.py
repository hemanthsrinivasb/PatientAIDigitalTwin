import logging
import random
from datetime import datetime, timedelta

from repository.patient_repository import PatientRepository
from repository.doctor_repository import DoctorRepository
from repository.appointment_repository import AppointmentRepository, BookingError
from repository.availability_repository import AvailabilityRepository, works_on
from repository.waitlist_repository import WaitlistRepository
from services.audit_service import AuditService
from services.visit_brief_service import VisitBriefService


logger = logging.getLogger(__name__)


class AppointmentService:
    @staticmethod
    def get_specialties():
        return AppointmentRepository.get_specialties()

    @staticmethod
    def get_doctors_by_specialty(specialty_id):
        return AppointmentRepository.get_doctors_by_specialty(specialty_id)

    @staticmethod
    def get_all_physicians():
        return AppointmentRepository.get_all_physicians()

    @staticmethod
    def get_recommended_physicians():
        doctors = AppointmentService.get_all_physicians()
        return random.sample(doctors, min(3, len(doctors))) if doctors else []

    @staticmethod
    def search_physicians():
        keyword = input('\nSearch Doctor Name: ').strip()
        return AppointmentRepository.search_physicians(keyword)

    @staticmethod
    def choose_physician():
        specialties = AppointmentService.get_specialties()
        if not specialties:
            print('\n❌ No specialties found.')
            return None
        print('\nAVAILABLE SPECIALTIES')
        print('=' * 60)
        for index, specialty in enumerate(specialties, start=1):
            print(f'{index}. {specialty[1]}')
        try:
            specialty_choice = int(input('\nChoose Specialty: '))
            if not 1 <= specialty_choice <= len(specialties):
                print('\n❌ Invalid Specialty Selection.')
                return None
            specialty_id = specialties[specialty_choice - 1][0]
            doctors = AppointmentService.get_doctors_by_specialty(specialty_id)
            if not doctors:
                print('\n❌ No doctors found.')
                return None
            print('\nAVAILABLE DOCTORS')
            print('=' * 60)
            for index, doctor in enumerate(doctors, start=1):
                print(f'{index}. Dr. {doctor[1]} {doctor[2]} ({doctor[3]})')
            doctor_choice = int(input('\nChoose Doctor: '))
            if not 1 <= doctor_choice <= len(doctors):
                print('\n❌ Invalid Doctor Selection.')
                return None
            return doctors[doctor_choice - 1]
        except ValueError:
            print('\n❌ Please enter a valid number.')
            return None

    @staticmethod
    def choose_slot(provider_id, patient_id=None):
        """Ask for one of the doctor's free slots in the next 7 days."""
        current_time = datetime.now()
        print('\nCurrent System Time:', current_time.strftime('%Y-%m-%d %H:%M'))
        availability = AvailabilityRepository.get(provider_id)
        next_week = [current_time.date() + timedelta(days=i) for i in range(1, 8)]
        available_dates = [str(day) for day in next_week if works_on(availability, day)]
        if not available_dates:
            print('\n❌ This doctor has no available dates in the next 7 days.')
            return None
        print('\nAVAILABLE DATES')
        print('-' * 40)
        for index, date in enumerate(available_dates, start=1):
            print(f'{index}. {date}')
        date_choice = int(input('\nChoose Date: '))
        if not 1 <= date_choice <= len(available_dates):
            print('\n❌ Invalid Date Selection.')
            return None
        appointment_date = available_dates[date_choice - 1]
        booked_slots = AppointmentRepository.get_booked_slots(provider_id, appointment_date)
        available_slots = [slot for slot in availability['slots'] if slot not in booked_slots]
        if not available_slots:
            print('\n❌ No slots available for selected date.')
            if patient_id is not None:
                AppointmentService.offer_waitlist(patient_id, provider_id, appointment_date)
            return None
        print('\nAVAILABLE SLOTS')
        print('-' * 40)
        for index, slot in enumerate(available_slots, start=1):
            print(f'{index}. {slot}')
        slot_choice = int(input('\nChoose Slot: '))
        if not 1 <= slot_choice <= len(available_slots):
            print('\n❌ Invalid Slot Selection.')
            return None
        return datetime.strptime(
            f'{appointment_date} {available_slots[slot_choice - 1]}', '%Y-%m-%d %H:%M')

    @staticmethod
    def offer_waitlist(patient_id, provider_id, appointment_date):
        answer = input('Join the waitlist for that day? (Y/N): ').strip().upper()
        if answer != 'Y':
            return
        day = datetime.strptime(appointment_date, '%Y-%m-%d').date()
        if WaitlistRepository.join(patient_id, provider_id, day):
            print('\n✅ You will be notified if a slot opens.')
        else:
            print('\nYou are already on the waitlist for that day.')

    @staticmethod
    def show_waitlist(user_data):
        patient = PatientRepository.get_patient_by_user(user_data['user_id'])
        if not patient:
            print('\n❌ Patient not found.')
            return
        rows = WaitlistRepository.list_for_patient(patient.patient_id)
        if not rows:
            print('\nYou are not on any waitlist.')
            return
        print('\nMY WAITLIST')
        print('-' * 60)
        for waitlist_id, day, doctor in rows:
            print(f'{waitlist_id} | {day} | {doctor}')
        value = input('\nID to leave (blank to go back): ').strip()
        if not value:
            return
        if value.isdigit() and WaitlistRepository.leave(int(value), patient.patient_id):
            print('\n✅ Removed from the waitlist.')
        else:
            print('\n❌ Invalid ID.')

    @staticmethod
    def view_pre_visit_brief(user_data):
        rows = AppointmentService.view_consultation_queue(user_data)
        if not rows:
            return
        value = input('\nAppointment ID for the brief (blank to go back): ').strip()
        if not value:
            return
        row = next((r for r in rows if str(r[0]) == value), None)
        if row is None:
            print('\n❌ Invalid Appointment ID.')
            return
        try:
            VisitBriefService.show(user_data, row[1], row[5])
        except PermissionError as error:
            print(f'\n❌ Access denied: {error}')
            return
        except Exception:
            logger.exception('Pre-visit brief failed.')
            print('\n❌ Unable to prepare the brief.')
            return
        input('\nPress ENTER to continue...')

    @staticmethod
    def _choose_changeable(user_data, action):
        """One of the signed-in patient's future appointments, or None."""
        patient = PatientRepository.get_patient_by_user(user_data['user_id'])
        if not patient:
            print('\n❌ Patient not found.')
            return None
        rows = AppointmentRepository.get_changeable_appointments(patient.patient_id)
        if not rows:
            print(f'\nNo upcoming appointments to {action}.')
            return None
        print('\nUPCOMING APPOINTMENTS')
        print('-' * 70)
        for row in rows:
            print(f'{row[0]} | Dr. {row[2]} {row[3]} | {row[4]:%Y-%m-%d %H:%M} | {row[5]}')
        value = input(f'\nAppointment ID to {action} (blank to go back): ').strip()
        if not value:
            return None
        for row in rows:
            if value == str(row[0]):
                return patient.patient_id, row
        print('\n❌ Invalid Appointment ID.')
        return None

    @staticmethod
    def cancel_appointment(user_data):
        chosen = AppointmentService._choose_changeable(user_data, 'cancel')
        if chosen is None:
            return
        patient_id, row = chosen
        if input(f'Cancel appointment {row[0]}? (Y/N): ').strip().upper() != 'Y':
            print('\nNothing changed.')
            return
        if AppointmentRepository.cancel_appointment(row[0], patient_id):
            print('\n✅ Appointment Cancelled.')
        else:
            print('\n❌ This appointment can no longer be cancelled.')

    @staticmethod
    def reschedule_appointment(user_data):
        chosen = AppointmentService._choose_changeable(user_data, 'reschedule')
        if chosen is None:
            return
        patient_id, row = chosen
        try:
            new_datetime = AppointmentService.choose_slot(row[1], patient_id)
        except ValueError:
            print('\n❌ Invalid Date or Slot Selection.')
            return
        if new_datetime is None:
            return
        try:
            moved = AppointmentRepository.reschedule_appointment(
                row[0], patient_id, new_datetime)
        except BookingError as error:
            print(f'\n❌ {error}')
            return
        if moved:
            print('\n✅ Appointment Rescheduled. The doctor must approve the new time.')
        elif moved is None:
            print('\n❌ This slot has already been booked.')
        else:
            print('\n❌ This appointment can no longer be rescheduled.')

    @staticmethod
    def create_appointment(user_data):
        patient = PatientRepository.get_patient_by_user(user_data['user_id'])
        if not patient:
            print('\n❌ Patient record not found.')
            return
        try:
            print('\nBOOK APPOINTMENT')
            selected_doctor = AppointmentService.choose_physician()
            if not selected_doctor:
                return
            provider_id = selected_doctor[0]
            print(f'\nSelected Doctor: Dr. {selected_doctor[1]} {selected_doctor[2]}')
            appointment_datetime = AppointmentService.choose_slot(provider_id, patient.patient_id)
            if appointment_datetime is None:
                return
            symptoms = input('\nSymptoms / Reason: ').strip()
            if not symptoms:
                print('\n❌ Symptoms are required.')
                return
            while True:
                consent = input('\nDo you consent to share your medical information with the physician? (YES/NO): ').strip().upper()
                if consent in ('YES', 'NO'):
                    break
                print('\n❌ Please enter YES or NO.')
            if consent == 'NO':
                print('\n❌ Appointment cancelled.')
                print('Patient consent is required.')
                return
            appointment_id = AppointmentRepository.create_appointment_with_consent(
                patient.patient_id, provider_id, appointment_datetime, symptoms)
            if appointment_id is None:
                print('\n❌ This slot has already been booked.')
                return
            print('\n✅ Consent Captured.')
            print('✅ Appointment Booked Successfully.')
        except ValueError:
            print('\n❌ Invalid Date or Slot Selection.')
        except BookingError as error:
            print(f'\n❌ {error}')
        except Exception:
            logger.exception('Booking failed.')
            print('\n❌ The appointment could not be booked.')

    @staticmethod
    def show_availability_changes(user_data):
        patient = PatientRepository.get_patient_by_user(user_data['user_id'])
        affected = patient and AvailabilityRepository.affected_appointments(patient.patient_id)
        if affected:
            numbers = ', '.join(str(number) for number in sorted(affected))
            print(f"\n⚠ Doctor availability has changed. Please rebook appointment {numbers} "
                  '(Reschedule Appointment).')

    @staticmethod
    def view_appointments(user_data):
        patient = PatientRepository.get_patient_by_user(user_data['user_id'])
        if not patient:
            print('\n❌ Patient not found.')
            return
        rows = AppointmentRepository.get_patient_appointments(patient.patient_id)
        if not rows:
            print('\nNo appointments found.')
            return
        print('\n' + '=' * 80)
        print('MY APPOINTMENTS')
        print('=' * 80)
        affected = AvailabilityRepository.affected_appointments(patient.patient_id)
        for row in rows:
            print(f'\nAppointment ID : {row[0]}')
            print(f'Doctor : Dr. {row[1]} {row[2]}')
            print(f'Appointment Date : {row[3]}')
            print(f'Reason : {row[4]}')
            print(f'Status : {row[5]}')
            if row[0] in affected:
                print('⚠ Doctor availability has changed. Please rebook this appointment.')

    @staticmethod
    def view_pending_appointments(user_data):
        doctor = DoctorRepository.get_doctor_by_user(user_data['user_id'])
        if not doctor:
            print('\n❌ Doctor not found.')
            return []
        rows = AppointmentRepository.get_pending_appointments(doctor.provider_id)
        if not rows:
            print('\nNo pending appointments.')
            return []
        print('\n' + '=' * 80)
        print('PENDING APPOINTMENTS')
        print('=' * 80)
        for row in rows:
            print(f'\nAppointment ID : {row[0]}')
            print(f'Patient ID : {row[1]}')
            print(f'Patient : {row[2]} {row[3]}')
            print(f'Appointment : {row[4]}')
            print(f'Remarks : {row[5]}')
            if row[4] <= datetime.now():
                print('Note : the time has passed, so it can only be rejected.')
            print('-' * 80)
        return rows

    @staticmethod
    def accept_appointment(user_data):
        doctor = DoctorRepository.get_doctor_by_user(user_data['user_id'])
        if not doctor:
            print('\n❌ Doctor not found.')
            return
        if not AppointmentService.view_pending_appointments(user_data):
            return
        appointment_id = input('\nSelect Appointment ID To Approve: ').strip()
        if not appointment_id.isdigit():
            print('\n❌ Invalid Appointment ID.')
            return
        if not AppointmentRepository.update_appointment_status(int(appointment_id), doctor.provider_id, 'APPROVED'):
            print('\n❌ Appointment not found, already processed or its time has passed.')
            return
        print('\n✅ Appointment Approved.')

    @staticmethod
    def reject_appointment(user_data):
        doctor = DoctorRepository.get_doctor_by_user(user_data['user_id'])
        if not doctor:
            print('\n❌ Doctor not found.')
            return
        if not AppointmentService.view_pending_appointments(user_data):
            return
        appointment_id = input('\nSelect Appointment ID To Reject: ').strip()
        if not appointment_id.isdigit():
            print('\n❌ Invalid Appointment ID.')
            return
        if not AppointmentRepository.update_appointment_status(int(appointment_id), doctor.provider_id, 'REJECTED'):
            print('\n❌ Appointment not found or already processed.')
            return
        print('\n✅ Appointment Rejected.')

    @staticmethod
    def view_consultation_queue(user_data):
        doctor = DoctorRepository.get_doctor_by_user(user_data['user_id'])
        if not doctor:
            return []
        rows = AppointmentRepository.get_consultation_queue(doctor.provider_id)
        if not rows:
            print('\nNo patients waiting for consultation.')
            return []
        print('\n' + '=' * 80)
        print('CONSULTATION QUEUE')
        print('=' * 80)
        for row in rows:
            print(f'\nAppointment ID : {row[0]}')
            print(f'Patient : {row[2]} {row[3]}')
            print(f'Scheduled : {row[4]}')
            if row[6] == 'CONSENT_REVOKED':
                print('Note : consent revoked; the patient must grant it again to continue.')
            if row[6] == 'CONSULTING':
                print('Note : consultation in progress; select it to resume.')
            print(f'Remarks : {row[5]}')
            print('-' * 80)
        return rows

    @staticmethod
    def view_completed_consultations(user_data):
        doctor = DoctorRepository.get_doctor_by_user(user_data['user_id'])
        if not doctor:
            print('\nDoctor record not found.')
            return
        rows = AppointmentRepository.get_completed_consultations(doctor.provider_id)
        if not rows:
            print('\nNo consultations found.')
            return
        AuditService.record_each(
            user_data['user_id'], [row[5] for row in rows], 'VIEW_CONSULTATIONS')
        print('\n' + '=' * 80)
        print('DOCTOR APPOINTMENTS')
        print('=' * 80)
        for row in rows:
            print(f'\nConsultation ID : {row[0]}')
            print(f'Patient : {row[1]} {row[2]}')
            print(f'Consultation Time : {row[3]}')
            print(f'Diagnosis : {row[4] or "N/A"}')
            print('-' * 80)

    @staticmethod
    def start_consultation(user_data):
        rows = AppointmentService.view_consultation_queue(user_data)
        if not rows:
            return
        doctor = DoctorRepository.get_doctor_by_user(user_data['user_id'])
        if not doctor:
            return
        appointment_id = input('\nSelect Appointment ID: ').strip()
        if not appointment_id.isdigit():
            print('\n❌ Invalid Appointment ID.')
            return
        if not AppointmentRepository.is_approved_appointment(int(appointment_id), doctor.provider_id):
            print('\n❌ Invalid Appointment ID.')
            return
        from services.consultation_workbench_service import ConsultationWorkbenchService
        ConsultationWorkbenchService.start_consultation(user_data, int(appointment_id))
