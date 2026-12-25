from datetime import datetime, timezone

from sqlalchemy import select, update, func, or_, and_
from database import get_session
from models.doctor import Doctor
from models.patient import Patient
from models.repository_entities import Specialty, Appointment
from models.appointment_entities import Consent, TimelineEvent
from models.document_entities import AuditLog
from repository.notification_repository import NotificationRepository
from repository.waitlist_repository import FREE_STATUSES, WaitlistRepository
from repository.availability_repository import AvailabilityRepository, is_open
from services.access_control import consent_given

# Appointments a patient may still cancel or move.
CHANGEABLE_STATUSES = ('PENDING', 'APPROVED')


class BookingError(Exception):
    """A time that cannot be booked; the message is safe to show."""


class AppointmentRepository:
    @staticmethod
    def get_specialties():
        with get_session() as session:
            stmt = select(Specialty.specialty_id, Specialty.specialty_name).order_by(Specialty.specialty_name)
            return [tuple(row) for row in session.execute(stmt).all()]

    @staticmethod
    def get_doctors_by_specialty(specialty_id):
        with get_session() as session:
            stmt = (select(Doctor.provider_id, Doctor.first_name, Doctor.last_name, Specialty.specialty_name)
                    .join(Specialty, Doctor.specialty_id == Specialty.specialty_id)
                    .where(Doctor.specialty_id == specialty_id).order_by(Doctor.first_name))
            return [tuple(row) for row in session.execute(stmt).all()]

    @staticmethod
    def get_all_physicians():
        with get_session() as session:
            stmt = (select(Doctor.provider_id, Doctor.first_name, Doctor.last_name, Specialty.specialty_name)
                    .join(Specialty, Doctor.specialty_id == Specialty.specialty_id)
                    .where(func.upper(Specialty.specialty_name) == 'PHYSICIAN')
                    .order_by(Doctor.first_name))
            return [tuple(row) for row in session.execute(stmt).all()]

    @staticmethod
    def search_physicians(keyword):
        with get_session() as session:
            stmt = (select(Doctor.provider_id, Doctor.first_name, Doctor.last_name, Specialty.specialty_name)
                    .join(Specialty, Doctor.specialty_id == Specialty.specialty_id)
                    .where(and_(func.upper(Specialty.specialty_name) == 'PHYSICIAN',
                                or_(Doctor.first_name.ilike(f'%{keyword}%'),
                                    Doctor.last_name.ilike(f'%{keyword}%'))))
                    .order_by(Doctor.first_name))
            return [tuple(row) for row in session.execute(stmt).all()]

    @staticmethod
    def get_booked_slots(provider_id, appointment_date):
        with get_session() as session:
            day = datetime.strptime(str(appointment_date), '%Y-%m-%d').date()
            return WaitlistRepository.booked_slots(session, provider_id, day)

    @staticmethod
    def create_appointment_with_consent(patient_id, provider_id, appointment_datetime, symptoms):
        """Atomically save consent, appointment and timeline. Return ID or None if occupied.

        Note: the existence check alone cannot prevent concurrent bookings; enforce a
        database-level uniqueness/slot reservation strategy for concurrent writers.
        """
        with get_session() as session:
            with session.begin():
                existing = session.scalar(
                    select(Appointment.appointment_id).where(
                        Appointment.provider_id == provider_id,
                        Appointment.appointment_date == appointment_datetime,
                        Appointment.status.not_in(FREE_STATUSES)).limit(1))
                if existing is not None:
                    return None
                AppointmentRepository._check_time(
                    session, patient_id, provider_id, appointment_datetime)
                AppointmentRepository._grant_consent(session, patient_id, provider_id)
                appointment = Appointment(patient_id=patient_id, provider_id=provider_id,
                                          appointment_date=appointment_datetime,
                                          appointment_reason=symptoms, patient_remarks=symptoms,
                                          status='PENDING')
                session.add(appointment)
                session.flush()
                appointment_id = appointment.appointment_id
                WaitlistRepository.booked(
                    session, patient_id, provider_id, appointment_datetime.date())
                session.add(TimelineEvent(patient_id=patient_id, event_type='APPOINTMENT',
                                          reference_id=appointment_id,
                                          event_date=appointment_datetime,
                                          description='Appointment Requested',
                                          created_at=datetime.now()))
                NotificationRepository.add(
                    session, patient_id, 'APPOINTMENT', 'Appointment requested',
                    f'Request for {appointment_datetime:%Y-%m-%d %H:%M} '
                    'is waiting for the doctor.')
                NotificationRepository.add_for_provider(
                    session, provider_id, 'APPOINTMENT', 'New appointment request',
                    f'Appointment {appointment_id} requested for '
                    f'{appointment_datetime:%Y-%m-%d %H:%M}.')
            return appointment_id

    @staticmethod
    def _check_time(session, patient_id, provider_id, moment, appointment_id=None):
        """Raise BookingError when the doctor is away or the patient is already busy."""
        if not is_open(AvailabilityRepository.read(session, provider_id), moment):
            raise BookingError('The doctor is not available at that time.')
        conditions = [Appointment.patient_id == patient_id,
                      Appointment.appointment_date == moment,
                      Appointment.status.not_in(FREE_STATUSES)]
        if appointment_id is not None:
            conditions.append(Appointment.appointment_id != appointment_id)
        if session.scalar(select(Appointment.appointment_id).where(*conditions).limit(1)):
            raise BookingError('You already have an appointment at that time.')

    @staticmethod
    def _grant_consent(session, patient_id, provider_id):
        """The patient answered YES for this doctor: create or re-grant consent."""
        consent = session.scalar(select(Consent).where(
            Consent.patient_id == patient_id,
            Consent.provider_id == provider_id).limit(1))
        old_status = consent.status if consent else None
        if consent is None:
            consent = Consent(patient_id=patient_id, provider_id=provider_id,
                              consent_type='APPOINTMENT',
                              purpose='Medical Consultation')
            session.add(consent)
        elif consent.status == 'GRANTED' and consent.effective_until is None:
            return
        consent.status = 'GRANTED'
        consent.granted_on = datetime.now()
        consent.effective_until = None
        session.flush()
        user_id = session.scalar(
            select(Patient.user_id).where(Patient.patient_id == patient_id))
        session.add(AuditLog(
            user_id=user_id, patient_id=patient_id, action='CONSENT_CHANGE',
            entity_name='consents', entity_id=consent.consent_id,
            old_value=old_status, new_value='GRANTED',
            performed_at=datetime.now(timezone.utc).replace(tzinfo=None)))

    @staticmethod
    def get_changeable_appointments(patient_id):
        """Future PENDING or APPROVED appointments of one patient."""
        with get_session() as session:
            rows = session.execute(
                select(Appointment.appointment_id, Appointment.provider_id,
                       Doctor.first_name, Doctor.last_name,
                       Appointment.appointment_date, Appointment.status)
                .join(Doctor, Appointment.provider_id == Doctor.provider_id)
                .where(Appointment.patient_id == patient_id,
                       Appointment.status.in_(CHANGEABLE_STATUSES),
                       Appointment.appointment_date > datetime.now())
                .order_by(Appointment.appointment_date)).all()
            return [tuple(row) for row in rows]

    @staticmethod
    def _changeable(appointment_id, patient_id):
        return (Appointment.appointment_id == appointment_id,
                Appointment.patient_id == patient_id,
                Appointment.status.in_(CHANGEABLE_STATUSES),
                Appointment.appointment_date > datetime.now())

    @staticmethod
    def cancel_appointment(appointment_id, patient_id):
        with get_session() as session, session.begin():
            result = session.execute(
                update(Appointment)
                .where(*AppointmentRepository._changeable(appointment_id, patient_id))
                .values(status='CANCELLED'))
            if result.rowcount != 1:
                return False
            NotificationRepository.add(
                session, patient_id, 'APPOINTMENT', 'Appointment cancelled',
                f'You cancelled appointment {appointment_id}.')
            appointment = session.get(Appointment, appointment_id)
            NotificationRepository.add_for_provider(
                session, appointment.provider_id, 'APPOINTMENT', 'Appointment cancelled',
                f'Appointment {appointment_id} on '
                f'{appointment.appointment_date:%Y-%m-%d %H:%M} was cancelled.')
            WaitlistRepository.notify_if_open(
                session, appointment.provider_id, appointment.appointment_date.date(),
                freed_by=patient_id)
            return True

    @staticmethod
    def reschedule_appointment(appointment_id, patient_id, new_datetime):
        """True when moved, None if the slot is taken, False if not changeable.

        The appointment goes back to PENDING so the doctor approves the new time.
        """
        with get_session() as session, session.begin():
            appointment = session.scalar(
                select(Appointment).where(
                    *AppointmentRepository._changeable(appointment_id, patient_id)))
            if appointment is None:
                return False
            taken = session.scalar(
                select(Appointment.appointment_id).where(
                    Appointment.provider_id == appointment.provider_id,
                    Appointment.appointment_date == new_datetime,
                    Appointment.status.not_in(FREE_STATUSES)).limit(1))
            if taken is not None:
                return None
            AppointmentRepository._check_time(
                session, patient_id, appointment.provider_id, new_datetime, appointment_id)
            old_day = appointment.appointment_date.date()
            appointment.appointment_date = new_datetime
            appointment.status = 'PENDING'
            appointment.approved_at = None
            session.flush()
            WaitlistRepository.booked(
                session, patient_id, appointment.provider_id, new_datetime.date())
            WaitlistRepository.notify_if_open(
                session, appointment.provider_id, old_day, freed_by=patient_id)
            NotificationRepository.add(
                session, patient_id, 'APPOINTMENT', 'Appointment rescheduled',
                f'Appointment {appointment_id} moved to {new_datetime:%Y-%m-%d %H:%M}; '
                'waiting for the doctor to approve.')
            NotificationRepository.add_for_provider(
                session, appointment.provider_id, 'APPOINTMENT', 'Appointment rescheduled',
                f'Appointment {appointment_id} moved to {new_datetime:%Y-%m-%d %H:%M} '
                'and needs your approval.')
            return True

    @staticmethod
    def get_patient_appointments(patient_id):
        with get_session() as session:
            stmt = (select(Appointment.appointment_id, Doctor.first_name, Doctor.last_name,
                           Appointment.appointment_date, Appointment.appointment_reason,
                           Appointment.status)
                    .join(Doctor, Appointment.provider_id == Doctor.provider_id)
                    .where(Appointment.patient_id == patient_id)
                    .order_by(Appointment.appointment_date.desc()))
            return [tuple(row) for row in session.execute(stmt).all()]

    @staticmethod
    def get_pending_appointments(provider_id):
        with get_session() as session:
            stmt = (select(Appointment.appointment_id, Patient.patient_id, Patient.first_name,
                           Patient.last_name, Appointment.appointment_date,
                           Appointment.patient_remarks)
                    .join(Patient, Appointment.patient_id == Patient.patient_id)
                    .where(Appointment.provider_id == provider_id, Appointment.status == 'PENDING',
                           consent_given(Patient.patient_id, provider_id))
                    .order_by(Appointment.appointment_date))
            return [tuple(row) for row in session.execute(stmt).all()]

    @staticmethod
    def update_appointment_status(appointment_id, provider_id, status):
        if status not in ('APPROVED', 'REJECTED'):
            raise ValueError('Unsupported appointment status')
        values = {'status': status}
        if status == 'APPROVED':
            values['approved_at'] = datetime.now()
        conditions = [Appointment.appointment_id == appointment_id,
                      Appointment.provider_id == provider_id,
                      Appointment.status == 'PENDING']
        if status == 'APPROVED':
            conditions.append(consent_given(Appointment.patient_id, provider_id))
            conditions.append(Appointment.appointment_date > datetime.now())
        with get_session() as session, session.begin():
            result = session.execute(
                update(Appointment).where(*conditions).values(**values))
            if result.rowcount < 1:
                return False
            appointment = session.get(Appointment, appointment_id)
            NotificationRepository.add(
                session, appointment.patient_id, 'APPOINTMENT',
                f'Appointment {status.lower()}',
                f'Your appointment on {appointment.appointment_date:%Y-%m-%d %H:%M} '
                f'was {status.lower()}.')
            if status == 'REJECTED':
                WaitlistRepository.notify_if_open(
                    session, provider_id, appointment.appointment_date.date(),
                    freed_by=appointment.patient_id)
            return True

    @staticmethod
    def _openable(provider_id):
        """Approved with consent, or already started (consent is re-checked on opening)."""
        return or_(Appointment.status == 'CONSULTING',
                   and_(Appointment.status == 'APPROVED',
                        consent_given(Appointment.patient_id, provider_id)))

    @staticmethod
    def get_consultation_queue(provider_id):
        with get_session() as session:
            stmt = (select(Appointment.appointment_id, Patient.patient_id, Patient.first_name,
                           Patient.last_name, Appointment.appointment_date,
                           Appointment.patient_remarks, Appointment.status)
                    .join(Patient, Appointment.patient_id == Patient.patient_id)
                    .add_columns(consent_given(Patient.patient_id, provider_id))
                    .where(Appointment.provider_id == provider_id,
                           AppointmentRepository._openable(provider_id))
                    .order_by(Appointment.appointment_date))
            # without consent: only enough to recognise the visit, never the remarks
            return [tuple(row[:5]) + ((row[5], row[6]) if row[7]
                                      else (None, 'CONSENT_REVOKED'))
                    for row in session.execute(stmt).all()]

    @staticmethod
    def get_completed_consultations(provider_id):
        from models.consultation import Consultation
        with get_session() as session:
            stmt = (select(Consultation.consultation_id, Patient.first_name, Patient.last_name,
                           Consultation.consultation_datetime, Consultation.diagnosis,
                           Consultation.patient_id)
                    .join(Patient, Consultation.patient_id == Patient.patient_id)
                    .where(Consultation.provider_id == provider_id,
                           consent_given(Consultation.patient_id, provider_id))
                    .order_by(Consultation.consultation_datetime.desc()))
            return [tuple(row) for row in session.execute(stmt).all()]

    @staticmethod
    def is_approved_appointment(appointment_id, provider_id):
        with get_session() as session:
            return session.scalar(select(Appointment.appointment_id).where(
                Appointment.appointment_id == appointment_id,
                Appointment.provider_id == provider_id,
                AppointmentRepository._openable(provider_id)).limit(1)) is not None
