"""Waiting for a full day; everyone waiting is told when a slot opens."""
from datetime import date, datetime, timedelta

from sqlalchemy import select, update

from database import get_session
from models.doctor import Doctor
from models.repository_entities import Appointment
from models.waitlist import Waitlist
from repository.availability_repository import AvailabilityRepository, works_on
from repository.notification_repository import NotificationRepository

# Appointments in these states do not occupy a slot.
FREE_STATUSES = ('REJECTED', 'CANCELLED')


class WaitlistRepository:
    @staticmethod
    def booked_slots(session, provider_id, day):
        """'HH:MM' of every occupied slot on one date."""
        start = datetime.combine(day, datetime.min.time())
        moments = session.scalars(select(Appointment.appointment_date).where(
            Appointment.provider_id == provider_id,
            Appointment.appointment_date >= start,
            Appointment.appointment_date < start + timedelta(days=1),
            Appointment.status.not_in(FREE_STATUSES)))
        return {moment.strftime('%H:%M') for moment in moments}

    @staticmethod
    def has_free_slot(session, provider_id, day):
        """True when the doctor works that day and one of their hours is unbooked."""
        availability = AvailabilityRepository.read(session, provider_id)
        if not works_on(availability, day):
            return False
        booked = WaitlistRepository.booked_slots(session, provider_id, day)
        return any(slot not in booked for slot in availability['slots'])

    @staticmethod
    def join(patient_id, provider_id, day):
        """False when the patient is already waiting for that doctor and day."""
        with get_session() as session, session.begin():
            waiting = session.scalar(select(Waitlist.waitlist_id).where(
                Waitlist.patient_id == patient_id, Waitlist.provider_id == provider_id,
                Waitlist.wanted_date == day, Waitlist.status == 'WAITING').limit(1))
            if waiting is not None:
                return False
            session.add(Waitlist(
                patient_id=patient_id, provider_id=provider_id, wanted_date=day,
                status='WAITING', created_at=datetime.now()))
            return True

    @staticmethod
    def list_for_patient(patient_id):
        """[(id, date, doctor)] still waiting, today or later."""
        with get_session() as session:
            rows = session.execute(
                select(Waitlist.waitlist_id, Waitlist.wanted_date,
                       Doctor.first_name, Doctor.last_name)
                .join(Doctor, Doctor.provider_id == Waitlist.provider_id)
                .where(Waitlist.patient_id == patient_id, Waitlist.status == 'WAITING',
                       Waitlist.wanted_date >= date.today())
                .order_by(Waitlist.wanted_date, Waitlist.waitlist_id)).all()
        return [(r[0], r[1], f'Dr. {r[2]} {r[3]}') for r in rows]

    @staticmethod
    def leave(waitlist_id, patient_id):
        with get_session() as session, session.begin():
            result = session.execute(update(Waitlist).where(
                Waitlist.waitlist_id == waitlist_id, Waitlist.patient_id == patient_id,
                Waitlist.status == 'WAITING').values(status='CANCELLED'))
            return result.rowcount == 1

    @staticmethod
    def booked(session, patient_id, provider_id, day):
        """Close the patient's entry once they hold an appointment that day."""
        session.execute(update(Waitlist).where(
            Waitlist.patient_id == patient_id, Waitlist.provider_id == provider_id,
            Waitlist.wanted_date == day, Waitlist.status == 'WAITING').values(status='BOOKED'))

    @staticmethod
    def waiting_dates(session, provider_id):
        return set(session.scalars(select(Waitlist.wanted_date).where(
            Waitlist.provider_id == provider_id, Waitlist.status == 'WAITING',
            Waitlist.wanted_date > date.today())).all())

    @staticmethod
    def notify_if_open(session, provider_id, day, freed_by=None):
        """Within the caller's transaction, after the change has been flushed."""
        # Booking starts from tomorrow, so an opening today cannot be taken.
        if day <= date.today() or not WaitlistRepository.has_free_slot(session, provider_id, day):
            return
        patients = session.scalars(select(Waitlist.patient_id).where(
            Waitlist.provider_id == provider_id, Waitlist.wanted_date == day,
            Waitlist.status == 'WAITING').order_by(Waitlist.waitlist_id)).all()
        doctor = session.get(Doctor, provider_id)
        for patient_id in patients:
            if patient_id != freed_by:
                NotificationRepository.add(
                    session, patient_id, 'WAITLIST', 'A slot has opened',
                    f'Dr. {doctor.first_name} {doctor.last_name} has a free slot on '
                    f'{day.isoformat()}. Book it soon: the first to book gets it.')
