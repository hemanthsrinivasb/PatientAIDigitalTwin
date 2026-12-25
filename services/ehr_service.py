

"""Console presentation for the unified electronic health record."""
import logging

from repository.ehr_repository import EhrRepository
from repository.extraction_repository import ExtractionRepository
from services.access_control import AccessControl
from services.audit_service import AuditService

logger = logging.getLogger(__name__)


class EhrService:
    @staticmethod
    def view_ehr(user_data, patient_id=None):
        """Patient: own record. Doctor: a patient under their care."""
        try:
            context = AccessControl.for_patient(user_data, patient_id)
        except PermissionError as error:
            print(f'\n❌ Access denied: {error}')
            return
        patient_id = context.patient_id
        try:
            AuditService.record(context.user_id, patient_id, 'VIEW_EHR')
        except Exception:
            logger.exception('EHR access could not be logged.')
            print('\nUnable to open the record right now.')
            return
        print('\nLoading health record...')
        print('\n' + '=' * 100)
        print('UNIFIED ELECTRONIC HEALTH RECORD')
        print('=' * 100)
        sections = (
            ('patient demographics', EhrService.show_patient_profile),
            ('appointments', EhrService.show_appointments),
            ('consultations', EhrService.show_consultations),
            ('prescriptions', EhrService.show_prescriptions),
            ('medication history', EhrService.show_medication_history),
            ('lab reports', EhrService.show_lab_reports),
            ('document data', EhrService.show_extracted_data),
            ('documents', EhrService.show_documents),
            ('follow-ups', EhrService.show_followups),
            ('referrals', EhrService.show_referrals),
            ('care plans', EhrService.show_care_plans),
            ('risk assessments', EhrService.show_risk_assessments),
        )
        for name, show in sections:
            try:
                show(patient_id)
            except Exception:
                logger.exception('EHR section failed: %s', name)
                print(f'\nUnable to load {name}.')
        print('\n' + '=' * 100)
        input('\nPress ENTER to continue...')

    @staticmethod
    def show_appointments(patient_id):
        rows = EhrRepository.get_appointments(patient_id)
        print('\nAPPOINTMENTS')
        print('-' * 100)
        if not rows:
            print('No appointments found.')
            return
        for a in rows:
            print(f"\nDate : {a['appointment_date']}")
            print(f"Doctor : {a['doctor'] or 'N/A'}")
            print(f"Status : {a['status']}")
            print(f"Reason : {a['reason'] or 'N/A'}")

    @staticmethod
    def show_medication_history(patient_id):
        rows = EhrRepository.get_medication_history(patient_id)
        print('\nMEDICATION HISTORY')
        print('-' * 100)
        if not rows:
            print('No medication history found.')
            return
        for m in rows:
            print(f"{m['medicine_name']} | {m['dosage']} | {m['frequency']} | "
                  f"from {m['start_date']} | {m['status']}")

    @staticmethod
    def show_extracted_data(patient_id):
        """Fields read from uploaded documents, with their source."""
        extractions = ExtractionRepository.get_for_patient(patient_id)
        print('\nDATA EXTRACTED FROM DOCUMENTS (UNVERIFIED - check the source document)')
        print('-' * 100)
        layout = (
            ('diagnoses', 'Diagnoses', ('name',)),
            ('allergies', 'Allergies', ('name',)),
            ('medications', 'Medications', ('name', 'dosage', 'frequency', 'duration', 'prescriber')),
            ('labs', 'Laboratory Results', ('name', 'value', 'unit', 'reference_range', 'flag')),
            ('vitals', 'Vital Signs', ('name', 'value', 'unit')),
            ('followups', 'Follow-up Advice', ('text',)),
            ('referrals', 'Referrals', ('text',)),
        )
        prefixes = {'reference_range': 'ref ', 'flag': 'flag '}
        shown = False
        for extraction in extractions:
            if not any(extraction[key] for key, _, _ in layout):
                continue
            shown = True
            print(f"\nSource : Document {extraction['document_id']} - "
                  f"{extraction['document_name']} ({extraction['document_type']}), "
                  f"uploaded {extraction['uploaded_at']}, method: {extraction['method']}")
            for key, title, fields in layout:
                if not extraction[key]:
                    continue
                print(f'  {title}:')
                for item in extraction[key]:
                    values = ' | '.join(
                        f"{prefixes.get(f, '')}{item[f]}" for f in fields if item.get(f))
                    when = f" [{item['date']}]" if item.get('date') else ''
                    if item.get('verification') == 'CONFIRMED':
                        when += ' (patient-confirmed)'
                    print(f'    - {values}{when}')
        if not shown:
            print('No clinical fields have been extracted from your active documents.'
                  if extractions else 'No processed documents found.')

    @staticmethod
    def show_patient_profile(patient_id):
        patient = EhrRepository.get_patient_profile(patient_id)
        if patient is None:
            return
        print('\nPATIENT DEMOGRAPHICS')
        print('-' * 100)
        print(f"Patient ID : {patient['patient_id']}")
        print(f"MRN : {patient['mrn']}")
        print(f"Name : {patient['first_name']} {patient['last_name']}")
        print(f"Phone : {patient['phone']}")
        print(f"Gender : {patient['gender']}")
        print(f"Blood Group : {patient['blood_group']}")
        print(f"Allergies : {patient['allergies'] or 'N/A'}")
        print(f"History : {patient['medical_history'] or 'N/A'}")
        print(f"Emergency : {patient['emergency_contact_name']}")
        print(f"Contact : {patient['emergency_contact_phone']}")

    @staticmethod
    def show_consultations(patient_id):
        consultations = EhrRepository.get_consultations(patient_id)
        print('\nCONSULTATIONS')
        print('-' * 100)
        if not consultations:
            print('No consultations found.')
            return
        for c in consultations:
            print(f"\nID : {c['consultation_id']}")
            print(f"Date : {c['consultation_datetime']}")
            print(f"Symptoms : {c['symptoms']}")
            print(f"Diagnosis : {c['diagnosis']}")

    @staticmethod
    def show_prescriptions(patient_id):
        rows = EhrRepository.get_prescriptions(patient_id)
        print('\nPRESCRIPTIONS')
        print('-' * 100)
        if not rows:
            print('No prescriptions found.')
            return
        for row in rows:
            print(f'\nPrescription : {row.prescription_id}')
            print(f'Issued Date : {row.issued_date}')
            print(f'Medicine : {row.medicine_name}')
            print(f'Dosage : {row.dosage}')
            print(f'Frequency : {row.frequency}')
            print(f'Duration : {row.duration_days} Days')

    @staticmethod
    def show_lab_reports(patient_id):
        reports = EhrRepository.get_lab_reports(patient_id)
        print('\nLAB REPORTS')
        print('-' * 100)
        if not reports:
            print('No lab reports found.')
            return
        for r in reports:
            print(f"\nReport ID : {r['report_id']}")
            print(f"Name : {r['report_name']}")
            print(f"Date : {r['report_date']}")
            print(f"Summary : {r['result_summary']}")

    @staticmethod
    def show_documents(patient_id):
        documents = EhrRepository.get_documents(patient_id)
        print('\nDOCUMENT REPOSITORY')
        print('-' * 100)
        if not documents:
            print('No documents found.')
            return
        for d in documents:
            print(f'\nDocument ID : {d.document_id}')
            print(f'Type : {d.document_type}')
            print(f'File Name : {d.file_name}')
            print(f'Mime Type : {d.mime_type}')
            print(f'File Size : {d.file_size} Bytes')
            print(f'Status : {d.status}')
            print(f'Uploaded : {d.uploaded_at}')
            print(f'Latest Version : {d.latest_version or 1}')
            print('-' * 100)

    @staticmethod
    def show_followups(patient_id):
        followups = EhrRepository.get_followups(patient_id)
        print('\nFOLLOWUPS')
        print('-' * 100)
        if not followups:
            print('No followups found.')
            return
        for f in followups:
            print(f"\nDate : {f['followup_date']}")
            print(f"Status : {f['status']}")
            print(f"Remarks : {f['remarks']}")

    @staticmethod
    def show_referrals(patient_id):
        referrals = EhrRepository.get_referrals(patient_id)
        print('\nREFERRALS')
        print('-' * 100)
        if not referrals:
            print('No referrals found.')
            return
        for r in referrals:
            print(f"\nReason : {r['referral_reason']}")
            print(f"Priority : {r['priority']}")
            print(f"Status : {r['status']}")

    @staticmethod
    def show_care_plans(patient_id):
        care_plans = EhrRepository.get_care_plans(patient_id)
        print('\nCARE PLANS')
        print('-' * 100)
        if not care_plans:
            print('No care plans found.')
            return
        for c in care_plans:
            print(f"\nTitle : {c['title']}")
            print(f"Goal : {c['goal']}")
            print(f"Status : {c['status']}")

    @staticmethod
    def show_risk_assessments(patient_id):
        assessments = EhrRepository.get_risk_assessments(patient_id)
        print('\nRISK ASSESSMENTS')
        print('-' * 100)
        if not assessments:
            print('No risk assessments found.')
            return
        for a in assessments:
            print(f"\nRisk Type : {a['risk_type']}")
            print(f"Score : {a['score']}")
            print(f"Severity : {a['severity']}")
            print(f"Rationale : {a['rationale']}")
