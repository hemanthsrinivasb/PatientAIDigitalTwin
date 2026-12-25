"""Status of medicines and follow-ups, worked out from their dates when read."""
from datetime import date, timedelta


def medication_end(start_date, duration_days, end_date=None):
    """The recorded end date, else start plus duration, else None."""
    if end_date:
        return end_date
    if start_date and duration_days:
        return start_date + timedelta(days=duration_days)
    return None


def medication_status(status, start_date, duration_days, end_date=None):
    end = medication_end(start_date, duration_days, end_date)
    if status == "ACTIVE" and end and end < date.today():
        return "COMPLETED"
    return status


def followup_status(status, followup_date):
    """A scheduled date that has gone by is PAST; attendance is not recorded."""
    if status == "SCHEDULED" and followup_date and followup_date < date.today():
        return "PAST"
    return status
