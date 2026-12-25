import logging

from services.auth_service import AuthService
from utils.helpers import Helpers
from repository.doctor_repository import DoctorRepository
from repository.consultation_workbench_repository import ConsultationWorkbenchRepository
from utils.validators import Validators
from services.audit_service import AuditService
from services.prescription_safety_service import PrescriptionSafetyService
from services.visit_brief_service import VisitBriefService


logger = logging.getLogger(__name__)


def required(prompt):
    while True:
        value = input(prompt).strip()
        if value:
            return value
        print('\n❌ This field is required.')


class ConsultationWorkbenchService:
    PASSWORD_ATTEMPTS = 3

    @classmethod
    def ensure_consent(cls, user_id, patient_id, provider_id):
        """
        True while the patient's consent stands. Once withdrawn, only the
        patient can restore it, by entering their own password.
        """
        if ConsultationWorkbenchRepository.has_consent(patient_id, provider_id):
            return True
        print('\n⚠ CONSENT REVOKED: the patient has withdrawn access to their record.')
        print('To grant access again, the patient must enter their own password.')
        login = ConsultationWorkbenchRepository.patient_login(patient_id)
        for _ in range(cls.PASSWORD_ATTEMPTS):
            password = Helpers.masked_input('Patient password (blank to decline): ')
            if not password:
                break
            if login and AuthService.verify_password(password, login.password_hash):
                ConsultationWorkbenchRepository.grant_consent_again(patient_id, provider_id)
                print('\n✅ Consent granted again by the patient.')
                return True
            AuditService.record(user_id, patient_id, 'ACCESS_DENIED')
            print('❌ Incorrect password.')
        print('\nAccess was not granted. The consultation cannot be continued or saved.')
        return False

    @staticmethod
    def start_consultation(user_data, appointment_id):
        doctor = DoctorRepository.get_doctor_by_user(user_data['user_id'])
        if not doctor:
            print('\n❌ Doctor record not found.')
            return
        try:
            unfinished = ConsultationWorkbenchRepository.consulting_patient(
                appointment_id, doctor.provider_id)
            if unfinished is not None and not ConsultationWorkbenchService.ensure_consent(
                    user_data['user_id'], unfinished, doctor.provider_id):
                return
            context = ConsultationWorkbenchRepository.start_consultation(
                appointment_id, doctor.provider_id)
            if context is None:
                print('\n❌ Appointment not found or not approved.')
                return
            AuditService.record(
                user_data['user_id'], context['patient_id'], 'VIEW_CONSULTATION')
            context['user_id'] = user_data['user_id']
            VisitBriefService.show(
                user_data, context['patient_id'], context['patient_remarks'])
            ConsultationWorkbenchService.consultation_menu(context, doctor.provider_id)
        except Exception:
            logger.exception('Consultation failed.')
            print('\n❌ The consultation could not be opened or continued.')

    @staticmethod
    def consultation_menu(context, provider_id):
        draft_symptoms = []
        draft_medications = []
        draft_followups = []
        diagnosis = ''
        notes = ''
        while True:
            print('\n' + '=' * 70)
            print('CONSULTATION WORKBENCH')
            print('=' * 70)
            print('1. Add Symptom')
            print('2. Add Medication')
            print('3. Add Followup')
            print('4. Set Diagnosis')
            print('5. Add Clinical Notes')
            print('6. Show Draft Prescription')
            print('7. End Consultation')
            print('8. Back (leave without saving)')
            choice = input('\nEnter choice: ').strip()
            # consent can be withdrawn while this screen is open
            if choice != '8' and not ConsultationWorkbenchService.ensure_consent(
                    context['user_id'], context['patient_id'], provider_id):
                print('Choose 8 to leave.')
                continue
            if choice == '1':
                symptom_name = required('Symptom: ')
                severity = input('Severity: ').strip()
                try:
                    duration = int(input('Duration Days: '))
                    if duration < 0:
                        raise ValueError
                except ValueError:
                    print('\n❌ Duration must be a non-negative integer.')
                    continue
                draft_symptoms.append({
                    'symptom_name': symptom_name, 'severity': severity, 'duration': duration
                })
            elif choice == '2':
                medicine = required('Medicine Name: ')
                if not PrescriptionSafetyService.confirm(
                        context['user_id'], context['patient_id'], medicine,
                        draft=[m['medicine'] for m in draft_medications]):
                    print('\nMedicine not added.')
                    continue
                dosage = required('Dosage: ')
                frequency = required('Frequency: ')
                try:
                    duration_days = int(input('Duration Days: '))
                    if duration_days <= 0:
                        raise ValueError
                except ValueError:
                    print('\n❌ Duration must be a positive integer.')
                    continue
                instructions = input('Instructions: ').strip()
                draft_medications.append({
                    'medicine': medicine, 'dosage': dosage, 'frequency': frequency,
                    'duration': duration_days, 'instructions': instructions
                })
            elif choice == '3':
                while True:
                    followup_date = input('Followup Date (YYYY-MM-DD): ').strip()
                    if Validators.validate_followup_date(followup_date):
                        break
                    print('\n❌ Invalid date. Must be between today and one year from today.')
                remarks = input('Remarks: ').strip()
                draft_followups.append({'date': followup_date, 'remarks': remarks})
            elif choice == '4':
                diagnosis = input('Diagnosis: ').strip()
            elif choice == '5':
                notes = input('Clinical Notes: ').strip()
            elif choice == '6':
                ConsultationWorkbenchService.show_draft(draft_medications, draft_followups)
            elif choice == '7':
                if not diagnosis:
                    print('\n❌ Set a diagnosis before ending the consultation.')
                    continue
                completed = ConsultationWorkbenchService.end_consultation(
                    context=context, provider_id=provider_id,
                    symptoms=draft_symptoms, medications=draft_medications,
                    followups=draft_followups, diagnosis=diagnosis, notes=notes
                )
                if completed:
                    return
            elif choice == '8':
                if input('Leave and discard what you entered? (Y/N): ').strip().upper() == 'Y':
                    ConsultationWorkbenchRepository.leave_consultation(
                        context['appointment_id'], provider_id)
                    print('\nThe appointment is back in the consultation queue.')
                    return
            else:
                print('\n❌ Invalid choice.')

    @staticmethod
    def show_draft(medications, followups):
        print('\n' + '=' * 70)
        print('DRAFT PRESCRIPTION')
        print('=' * 70)
        if not medications:
            print('\nNo medications added.')
        for med in medications:
            print(f"\n{med['medicine']}")
            print(f"Dosage : {med['dosage']}")
            print(f"Frequency : {med['frequency']}")
            print(f"Duration : {med['duration']} Days")
            print(f"Instructions : {med['instructions']}")
        print('\nFOLLOWUPS')
        print('-' * 50)
        if not followups:
            print('No followups added.')
        for followup in followups:
            print(f"{followup['date']} | {followup['remarks']}")

    @staticmethod
    def end_consultation(context, provider_id, symptoms, medications,
                         followups, diagnosis, notes):
        print('\n' + '=' * 70)
        print('CONSULTATION SUMMARY')
        print('=' * 70)
        print(f"Patient ID : {context['patient_id']}")
        print(f'Diagnosis : {diagnosis}')
        print(f'Symptoms : {len(symptoms)}')
        print(f'Medications : {len(medications)}')
        print(f'Followups : {len(followups)}')
        confirm = input('\nConfirm Consultation? (Y/N): ').strip().upper()
        if confirm != 'Y':
            print('\nConsultation not finalized.')
            return False
        try:
            result = ConsultationWorkbenchRepository.complete_consultation(
                appointment_id=context['appointment_id'], provider_id=provider_id,
                symptoms=symptoms, medications=medications, followups=followups,
                diagnosis=diagnosis, notes=notes
            )
            if result is None:
                print('\n❌ Not saved: the appointment is not in consultation, or consent was revoked.')
                return False
            consultation_id, prescription_id = result
            print(f'\n✅ Consultation {consultation_id} completed.')
            print(f'✅ Prescription Created : {prescription_id}')
            return True
        except Exception:
            logger.exception('Consultation could not be completed.')
            print('\n❌ The consultation could not be completed.')
            return False
