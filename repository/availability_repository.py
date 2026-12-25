"""A doctor's working days, hours and leave, kept as JSON in providers.availability."""
import json
from datetime import datetime

from sqlalchemy import select

from database import get_session
from models.doctor import Doctor
from models.repository_entities import Appointment

ALL_SLOTS = ('09:00', '10:00', '11:00', '12:00', '14:00', '15:00', '16:00', '17:00')
DAY_NAMES = ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')


def defaults():
    """Used until a doctor sets their own: every day, every slot, no leave."""
    return {'days': list(range(7)), 'slots': list(ALL_SLOTS), 'leave': []}


def works_on(availability, day):
    return day.weekday() in availability['days'] and day.isoformat() not in availability['leave']


def is_open(availability, moment):
    return (works_on(availability, moment.date())
            and moment.strftime('%H:%M') in availability['slots'])


class AvailabilityRepository:
    @staticmethod
    def read(session, provider_id):
        stored = session.scalar(
            select(Doctor.availability).where(Doctor.provider_id == provider_id))
        return {**defaults(), **(json.loads(stored) if stored else {})}

    @staticmethod
    def get(provider_id):
        with get_session() as session:
            return AvailabilityRepository.read(session, provider_id)

    @staticmethod
    def save(provider_id, availability):
        # imported here: the waitlist builds on this module
        from repository.waitlist_repository import WaitlistRepository

        with get_session() as session, session.begin():
            waiting = WaitlistRepository.waiting_dates(session, provider_id)
            full = [day for day in waiting
                    if not WaitlistRepository.has_free_slot(session, provider_id, day)]
            session.get(Doctor, provider_id).availability = json.dumps(availability)
            session.flush()
            for day in full:
                WaitlistRepository.notify_if_open(session, provider_id, day)

    @staticmethod
    def affected_appointments(patient_id):
        """IDs of the patient's upcoming visits that no longer fit the doctor's times."""
        with get_session() as session:
            rows = session.execute(
                select(Appointment.appointment_id, Appointment.provider_id,
                       Appointment.appointment_date)
                .join(Doctor, Doctor.provider_id == Appointment.provider_id)
                .where(Appointment.patient_id == patient_id,
                       Appointment.status.in_(('PENDING', 'APPROVED')),
                       Appointment.appointment_date > datetime.now(),
                       # only doctors who have set their own times
                       Doctor.availability.is_not(None))).all()
            return {appointment_id for appointment_id, provider_id, moment in rows
                    if not is_open(AvailabilityRepository.read(session, provider_id), moment)}

    @staticmethod
    def conflicts(provider_id):
        """Future open appointments that fall outside the current availability."""
        with get_session() as session:
            availability = AvailabilityRepository.read(session, provider_id)
            moments = session.scalars(select(Appointment.appointment_date).where(
                Appointment.provider_id == provider_id,
                Appointment.status.in_(('PENDING', 'APPROVED')),
                Appointment.appointment_date > datetime.now())).all()
        return sum(not is_open(availability, moment) for moment in moments)
