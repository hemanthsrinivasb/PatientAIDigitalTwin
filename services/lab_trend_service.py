"""How each extracted lab value changed over time. No medical interpretation."""
import re

from repository.extraction_repository import ExtractionRepository
from services.access_control import AccessControl
from services.audit_service import AuditService


def _number(value):
    try:
        return float(str(value).replace(",", ""))
    except ValueError:
        return None


def _outside(value, reference_range):
    """'high'/'low' against the range printed on the report, else None."""
    match = re.fullmatch(r"\s*([\d.]+)\s*(?:-|–|to)\s*([\d.]+)\s*",
                         str(reference_range or ""))
    if not match:
        return None
    low, high = _number(match[1]), _number(match[2])
    if low is None or high is None:
        return None
    return "high" if value > high else "low" if value < low else None


class LabTrendService:

    @staticmethod
    def trends(patient_id):
        """
        [{name, unit, points: [{date, value, outside, confirmed, source}],
        change}] with points oldest first. Caller must have authorized.
        """
        series = {}
        for extraction in ExtractionRepository.get_for_patient(patient_id):
            for item in extraction["labs"]:
                value = _number(item.get("value"))
                if value is None:
                    continue
                unit = item.get("unit") or ""
                key = (" ".join(item["name"].lower().split()), unit.lower())
                entry = series.setdefault(
                    key, {"name": item["name"], "unit": unit, "points": {}})
                uploaded = extraction["uploaded_at"]
                date = item.get("date") or (
                    uploaded.date().isoformat() if uploaded else "")
                # the same result uploaded twice counts once
                entry["points"].setdefault((date, value), {
                    "date": date, "value": value,
                    "dated_by_upload": not item.get("date"),
                    "outside": _outside(value, item.get("reference_range")),
                    "confirmed": item.get("verification") == "CONFIRMED",
                    "source": extraction["document_name"]})

        results = []
        for key in sorted(series):
            entry = series[key]
            points = [entry["points"][k] for k in sorted(entry["points"])]
            change = (round(points[-1]["value"] - points[-2]["value"], 4)
                      if len(points) > 1 else None)
            results.append({"name": entry["name"], "unit": entry["unit"],
                            "points": points, "change": change})
        return results

    @classmethod
    def show(cls, user_data, patient_id=None):
        try:
            context = AccessControl.for_patient(user_data, patient_id)
        except PermissionError as error:
            print(f"\nAccess denied: {error}")
            return
        AuditService.record(context.user_id, context.patient_id, "VIEW_LAB_TRENDS")
        results = cls.trends(context.patient_id)
        print("\n" + "=" * 70)
        print("LAB TRENDS (read from documents - check the source)")
        print("=" * 70)
        if not results:
            print("No laboratory values have been extracted.")
        for trend in results:
            print(f"\n{trend['name']} ({trend['unit'] or 'no unit'})")
            for point in trend["points"]:
                notes = []
                if point["outside"]:
                    notes.append(f"{point['outside']} vs printed range")
                if point["confirmed"]:
                    notes.append("patient-confirmed")
                if point["dated_by_upload"]:
                    notes.append("upload date")
                suffix = f"  [{', '.join(notes)}]" if notes else ""
                print(f"  {point['date']}  {point['value']:g}{suffix}")
            change = trend["change"]
            if change is None:
                print("  Only one result: no trend yet.")
            else:
                direction = "up" if change > 0 else "down" if change < 0 else "no change"
                print(f"  Latest change: {direction} {abs(change):g}")
        input("\nPress ENTER to continue...")
