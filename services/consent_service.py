import logging
"""Console workflow and business validation for patient consent management."""
from repository.consent_repository import ConsentRepository


logger = logging.getLogger(__name__)


class ConsentService:
    @staticmethod
    def get_patient_id(session, user_id):
        """Compatibility wrapper: session is accepted but persistence is repository-owned."""
        return ConsentRepository.get_patient_id(user_id)

    @staticmethod
    def consent_menu(user_data):
        while True:
            print('\n' + '=' * 60)
            print('CONSENT MANAGEMENT')
            print('=' * 60)
            print('1. View My Consents')
            print('2. Modify Consent')
            print('3. Back')
            choice = input('\nEnter choice: ').strip()
            if choice == '1':
                ConsentService.view_consents(user_data)
            elif choice == '2':
                ConsentService.modify_consent(user_data)
            elif choice == '3':
                break
            else:
                print('Invalid choice. Please try again.')

    @staticmethod
    def view_consents(user_data):
        try:
            patient_id = ConsentRepository.get_patient_id(user_data['user_id'])
            if patient_id is None:
                print('\nPatient profile not found.')
                return

            consents = ConsentRepository.get_patient_consents(patient_id)
            if not consents:
                print('\nNo consent records found.')
                return

            print('\n' + '=' * 80)
            print('MY CONSENTS')
            print('=' * 80)
            for consent in consents:
                print(f'\nConsent ID : {consent.consent_id}')
                print(f'Consent Type : {consent.consent_type}')
                print(f"Doctor : {'Dr. ' + consent.doctor if consent.doctor else 'Not linked'}")
                print(f'Purpose : {consent.purpose}')
                print(f'Status : {consent.status}')
                print(f'Granted On : {consent.granted_on}')
                print('-' * 80)
        except Exception:
            logger.exception('Consents could not be loaded.')
            print('Unable to load your consents.')

    @staticmethod
    def modify_consent(user_data):
        try:
            patient_id = ConsentRepository.get_patient_id(user_data['user_id'])
            if patient_id is None:
                print('\nPatient profile not found.')
                return

            consents = ConsentRepository.get_modifiable_consents(patient_id)
            if not consents:
                print('\nNo consent records found.')
                return

            print('\nAVAILABLE CONSENTS')
            print('-' * 60)
            for consent in consents:
                print(f'ID: {consent.consent_id} | '
                      f'Type: {consent.consent_type} | '
                      f"Doctor: {consent.doctor or 'Not linked'} | "
                      f'Status: {consent.status}')

            consent_id = input('\nEnter Consent ID to modify: ').strip()
            if not consent_id.isdigit():
                print('Invalid Consent ID.')
                return

            # Validate ownership before asking for the new status.
            selected = ConsentRepository.get_consent_by_patient(int(consent_id), patient_id)
            if selected is None:
                print('Invalid Consent ID.')
                return

            print('\nChoose New Status')
            print('1. GRANTED')
            print('2. REVOKED')
            print('3. EXPIRED')
            status_choice = input('Enter choice: ').strip()
            status_mapping = {'1': 'GRANTED', '2': 'REVOKED', '3': 'EXPIRED'}
            new_status = status_mapping.get(status_choice)
            if new_status is None:
                print('Invalid option.')
                return

            remarks = input('Remarks (Optional): ').strip()
            updated = ConsentRepository.update_consent(
                consent_id=int(consent_id),
                patient_id=patient_id,
                new_status=new_status,
                modified_by=user_data['user_id'],
                remarks=remarks,
            )
            if not updated:
                print('Invalid Consent ID.')
                return
            print('\nConsent updated successfully.')
        except Exception:
            logger.exception('Consent could not be updated.')
            print('Unable to update the consent.')
