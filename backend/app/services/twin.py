"""The digital twin: one view over every record of a patient, each item with its source."""
import hashlib
import re
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import func, select

from app.models.web import (
    ClinicalFact, ClinicalNote, ConflictResolution, PatientDetails, ReferralDetails,
    SymptomAnalysis)
from app.services import facts as fact_service
from models.clinical_entities import Followup, Prescription, PrescriptionMedication
from models.consultation import Consultation
from models.doctor import Doctor
from models.document_entities import AuditLog
from models.ehr_entities import CarePlan, Referral
from models.healthcare_document import HealthcareDocument
from models.patient import Patient
from models.repository_entities import Appointment, Specialty
from repository.ehr_repository import EhrRepository
from repository.timeline_repository import TimelineRepository
from services.lab_trend_service import _number, _outside
from utils import drug_safety
from utils.clinical_status import followup_status


def _source(kind, label, ref=None, when=None):
    return {"kind": kind, "label": label, "id": ref, "date": when.isoformat() if when else None}


def age_on(born, day):
    return day.year - born.year - ((day.month, day.day) < (born.month, born.day)) if born else None


def profile(db, patient_id):
    p = db.get(Patient, patient_id)
    details = db.get(PatientDetails, patient_id)
    born = details.date_of_birth if details else None
    return {"patient_id": p.patient_id, "mrn": p.mrn, "first_name": p.first_name,
            "last_name": p.last_name, "gender": p.gender, "blood_group": p.blood_group,
            "phone": p.phone, "marital_status": p.marital_status, "date_of_birth": born,
            "age": age_on(born, date.today()), "medical_history": p.medical_history,
            "allergies_text": p.allergies, "emergency_contact_name": p.emergency_contact_name,
            "emergency_contact_phone": p.emergency_contact_phone, "updated_at": p.updated_at}


def _range(text):
    match = re.fullmatch(r"\s*([\d.]+)\s*(?:-|–|to)\s*([\d.]+)\s*", str(text or ""))
    return [_number(match[1]), _number(match[2])] if match else None


def _local(moment):
    """Most tables store UTC; visits are stored in local time."""
    return (moment.replace(tzinfo=timezone.utc).astimezone().replace(tzinfo=None) if moment
            else None)


def _fact_item(fact, documents):
    name, uploaded = documents.get(fact.document_id, (None, None))
    source = (_source("document", name, fact.document_id, fact.observed_on) if fact.document_id
              else _source("clinician", "Entered by a clinician", None,
                           fact.observed_on or fact.created_at))
    return {"id": f"fact:{fact.fact_id}", "fact_id": fact.fact_id, "name": fact.name,
            "details": fact.details, "verified": True, "observed_on": fact.observed_on,
            "quote": fact.quote, "source": source,
            # When it became part of the record: the upload, not its later approval.
            "recorded_at": _local(uploaded or fact.created_at)}


def _documents(db, patient_id):
    return {i: (name, uploaded) for i, name, uploaded in db.execute(
        select(HealthcareDocument.document_id, HealthcareDocument.file_name,
               HealthcareDocument.uploaded_at)
        .where(HealthcareDocument.patient_id == patient_id))}


def _facts(db, patient_id):
    documents = _documents(db, patient_id)
    grouped = {category: [] for category in fact_service.CATEGORIES}
    for f in db.scalars(select(ClinicalFact).where(
            ClinicalFact.patient_id == patient_id, ClinicalFact.status == "ACTIVE")
            .order_by(ClinicalFact.observed_on.desc().nullslast(), ClinicalFact.fact_id.desc())):
        grouped[f.category].append(_fact_item(f, documents))
    for item in fact_service.extracted_items(patient_id):
        grouped[item["label"]].append({
            "id": f"extracted:{item['extraction_id']}:{item['category']}:{item['index']}",
            "fact_id": None, "name": item["name"], "details": item["values"], "verified": False,
            "observed_on": fact_service.parse_date(item["values"].get("date")),
            "quote": item["quote"], "confidence": item["confidence"],
            "recorded_at": _local(documents.get(item["document_id"], (None, None))[1]),
            "source": _source("document", item["document_name"], item["document_id"],
                              item["uploaded_at"])})
    return grouped


def resolved(db, patient_id):
    """Problems and other facts a clinician closed, with the day that happened."""
    closed = dict(db.execute(
        select(AuditLog.entity_id, func.max(AuditLog.performed_at)).where(
            AuditLog.patient_id == patient_id, AuditLog.entity_name == "clinical_facts",
            AuditLog.action == "FACT_CORRECTED", AuditLog.new_value == "RESOLVED")
        .group_by(AuditLog.entity_id)).all())
    documents = _documents(db, patient_id)
    result = []
    for f in db.scalars(select(ClinicalFact).where(
            ClinicalFact.patient_id == patient_id, ClinicalFact.status == "RESOLVED")
            .order_by(ClinicalFact.fact_id.desc())):
        when = _local(closed.get(f.fact_id))
        result.append({**_fact_item(f, documents), "category": f.category, "status": "RESOLVED",
                       "resolved_on": when.date() if when else None, "resolved_at": when})
    return result


def _measurements(items):
    """Lab results or vitals grouped into dated series, oldest first."""
    series = {}
    for item in items:
        value = _number(item["details"].get("value"))
        if value is None:
            continue
        unit = item["details"].get("unit") or ""
        entry = series.setdefault((" ".join(item["name"].lower().split()), unit.lower()),
                                  {"name": item["name"], "unit": unit, "points": []})
        reference = item["details"].get("reference_range")
        when = item["observed_on"] or fact_service.parse_date(item["source"]["date"])
        entry["points"].append({
            "date": when, "value": value, "outside": _outside(value, reference),
            "range": _range(reference), "verified": item["verified"], "source": item["source"],
            "recorded_at": item["recorded_at"]})
    for entry in series.values():
        entry["points"].sort(key=lambda p: (p["date"] or date.min, p["verified"]))
        points = entry["points"]
        entry["latest"] = points[-1]
        entry["change"] = (round(points[-1]["value"] - points[-2]["value"], 4)
                           if len(points) > 1 else None)
    return sorted(series.values(), key=lambda e: (e["latest"]["outside"] is None, e["name"]))


def _allergies(who, grouped):
    result = [{"id": "profile", "fact_id": None, "name": term, "details": {}, "verified": False,
               "observed_on": None, "quote": None,
               "source": _source("profile", "Patient profile")}
              for term in drug_safety.allergy_terms(who["allergies_text"])]
    return result + grouped["allergy"]


def _medications(patient_id, grouped):
    result = [{"id": f"history:{i}", "fact_id": None, "name": m["medicine_name"], "verified": True,
               "details": {"dosage": m["dosage"], "frequency": m["frequency"],
                           "ends": m["end_date"].isoformat() if m["end_date"] else None},
               "observed_on": m["start_date"], "status": m["status"], "quote": None,
               "source": _source("prescription", "Prescribed on this platform", None,
                                 m["start_date"])}
              for i, m in enumerate(EhrRepository.get_medication_history(patient_id))]
    return result + [{**m, "status": "REPORTED"} for m in grouped["medication"]]


def conflicts(db, patient_id, who, allergies, medications, labs):
    """Disagreements between sources that a clinician should settle."""
    found = []

    def add(kind, severity, title, options):
        text = "|".join([kind, title, *sorted(o["text"] for o in options)])
        found.append({"key": hashlib.sha256(text.encode()).hexdigest()[:24], "kind": kind,
                      "severity": severity, "title": title, "options": options})

    documented = [a for a in allergies if a["source"]["kind"] != "profile"
                  and drug_safety.allergy_terms(a["name"])]
    if who["allergies_text"] and documented and not drug_safety.allergy_terms(who["allergies_text"]):
        add("allergy", "HIGH", "The profile says no allergies, but another record lists one", [
            {"text": f"Profile: {who['allergies_text']}", "source": "Patient profile"},
            *({"text": a["name"], "source": a["source"]["label"]} for a in documented)])
    current = [m for m in medications if m["status"] in ("ACTIVE", "REPORTED")]
    by_name = {}
    for m in current:
        by_name.setdefault(frozenset(drug_safety.words(m["name"])), []).append(m)
    for name, group in by_name.items():
        doses = {re.sub(r"\s", "", str(m["details"].get("dosage") or "")).lower() for m in group}
        if name and len(doses - {""}) > 1:
            add("medication", "HIGH", f"Different doses recorded for {group[0]['name']}", [
                {"text": f"{m['name']} {m['details'].get('dosage') or 'dose not recorded'}",
                 "source": m["source"]["label"]} for m in group])
    for m in current:
        warnings = drug_safety.warnings(m["name"], [(a["name"], a["source"]["label"])
                                                    for a in allergies])
        if warnings:
            add("safety", "HIGH", f"{m['name']} may conflict with a recorded allergy",
                [{"text": w, "source": m["source"]["label"]} for w in warnings])
    for series in labs:
        by_day = {}
        for p in series["points"]:
            by_day.setdefault(p["date"], []).append(p)
        for day, points in by_day.items():
            if day and len({p["value"] for p in points}) > 1:
                add("lab", "MEDIUM", f"Different {series['name']} results on {day}", [
                    {"text": f"{p['value']:g} {series['unit']}", "source": p["source"]["label"]}
                    for p in points])
    resolved = set(db.scalars(select(ConflictResolution.conflict_key).where(
        ConflictResolution.patient_id == patient_id)))
    return [c for c in found if c["key"] not in resolved]


def build(db, patient_id):
    who = profile(db, patient_id)
    grouped = _facts(db, patient_id)
    allergies = _allergies(who, grouped)
    medications = _medications(patient_id, grouped)
    labs = _measurements(grouped["lab"])
    doctors = {d.provider_id: f"Dr. {d.first_name} {d.last_name}" for d in db.scalars(select(Doctor))}
    consultations = [
        {"consultation_id": c.consultation_id, "date": c.consultation_datetime,
         "doctor": doctors.get(c.provider_id), "diagnosis": c.diagnosis, "symptoms": c.symptoms,
         "notes": c.notes}
        for c in db.scalars(select(Consultation).where(Consultation.patient_id == patient_id)
                            .order_by(Consultation.consultation_datetime.desc()))]
    diagnoses = [
        {"id": f"consultation:{c['consultation_id']}", "fact_id": None, "name": c["diagnosis"],
         "details": {}, "verified": True, "observed_on": c["date"].date(), "quote": None,
         "source": _source("consultation", c["doctor"], c["consultation_id"], c["date"])}
        for c in consultations if c["diagnosis"]] + grouped["diagnosis"]
    unverified = sum(not i["verified"] for items in grouped.values() for i in items)
    return {
        "profile": who, "allergies": allergies, "diagnoses": diagnoses,
        "medications": medications, "labs": labs, "vitals": _measurements(grouped["vital"]),
        "blood_pressure": [i for i in grouped["vital"] if "/" in str(i["details"].get("value"))],
        "findings": grouped["finding"], "history": grouped["history"],
        "consultations": consultations, "prescriptions": prescriptions(db, patient_id),
        "referrals": referrals(db, Referral.patient_id == patient_id),
        "followups": followups(db, patient_id),
        "care_plans": [
            {"care_plan_id": c.care_plan_id, "title": c.title, "goal": c.goal, "status": c.status,
             "created_at": c.created_at} for c in db.scalars(
                 select(CarePlan).where(CarePlan.patient_id == patient_id))],
        "resolved": resolved(db, patient_id),
        "conflicts": conflicts(db, patient_id, who, allergies, medications, labs),
        "unverified_count": unverified,
        "document_count": db.scalar(select(func.count()).select_from(HealthcareDocument).where(
            HealthcareDocument.patient_id == patient_id, HealthcareDocument.status == "ACTIVE"))}


def prescriptions(db, patient_id):
    rows = db.execute(
        select(Prescription, PrescriptionMedication, Doctor)
        .outerjoin(PrescriptionMedication,
                   PrescriptionMedication.prescription_id == Prescription.prescription_id)
        .outerjoin(Doctor, Doctor.provider_id == Prescription.provider_id)
        .where(Prescription.patient_id == patient_id)
        .order_by(Prescription.prescription_id.desc(), PrescriptionMedication.medication_id)).all()
    result = {}
    for prescription, medicine, doctor in rows:
        entry = result.setdefault(prescription.prescription_id, {
            "prescription_id": prescription.prescription_id, "issued_date": prescription.issued_date,
            "doctor": doctor.full_name() if doctor else None, "items": []})
        if medicine:
            entry["items"].append({
                "medicine": medicine.medicine_name, "dosage": medicine.dosage,
                "frequency": medicine.frequency, "duration_days": medicine.duration_days,
                "instructions": medicine.instructions})
    return list(result.values())


def followups(db, patient_id):
    return [{"followup_id": f.followup_id, "date": f.followup_date, "remarks": f.remarks,
             "status": followup_status(f.status, f.followup_date), "doctor":
             d.full_name() if d else None}
            for f, d in db.execute(
                select(Followup, Doctor).outerjoin(Doctor, Doctor.provider_id == Followup.provider_id)
                .where(Followup.patient_id == patient_id).order_by(Followup.followup_date.desc()))]


def referrals(db, *conditions):
    to, sender = Doctor.__table__.alias("to_d"), Doctor.__table__.alias("from_d")
    rows = db.execute(
        select(Referral, ReferralDetails, Specialty.specialty_name, Patient,
               to.c.first_name.label("tf"), to.c.last_name.label("tl"),
               sender.c.first_name.label("ff"), sender.c.last_name.label("fl"))
        .join(Patient, Patient.patient_id == Referral.patient_id)
        .outerjoin(ReferralDetails, ReferralDetails.referral_id == Referral.referral_id)
        .outerjoin(Specialty, Specialty.specialty_id == ReferralDetails.specialty_id)
        .outerjoin(to, to.c.provider_id == Referral.to_provider_id)
        .outerjoin(sender, sender.c.provider_id == Referral.from_provider_id)
        .where(*conditions).order_by(Referral.referral_id.desc())).all()
    return [{"referral_id": r.Referral.referral_id, "patient_id": r.Referral.patient_id,
             "patient": f"{r.Patient.first_name} {r.Patient.last_name}",
             "reason": r.Referral.referral_reason, "priority": r.Referral.priority,
             "status": r.Referral.status, "created_at": r.Referral.created_at,
             "specialty": r.specialty_name, "to_provider_id": r.Referral.to_provider_id,
             "from_provider_id": r.Referral.from_provider_id,
             "clinical_summary": r.ReferralDetails.clinical_summary if r.ReferralDetails else None,
             "to": f"Dr. {r.tf} {r.tl}" if r.tf else None,
             "from": f"Dr. {r.ff} {r.fl}" if r.ff else None} for r in rows]


def timeline(db, patient_id):
    """Every dated event, newest first."""
    events = [{"date": e["date"], "type": e["type"], "description": e["description"]}
              for e in TimelineRepository.get_patient_timeline(patient_id)]
    for a, d in db.execute(select(Appointment, Doctor).outerjoin(
            Doctor, Doctor.provider_id == Appointment.provider_id)
            .where(Appointment.patient_id == patient_id)):
        events.append({"date": a.appointment_date, "type": "APPOINTMENT", "description":
                       f"Appointment with {d.full_name() if d else 'a doctor'} "
                       f"({a.status.lower()})"})
    for f in db.scalars(select(ClinicalFact).where(
            ClinicalFact.patient_id == patient_id, ClinicalFact.status == "ACTIVE",
            ClinicalFact.observed_on.is_not(None))):
        value = " ".join(str(f.details[k]) for k in ("value", "unit", "dosage") if f.details.get(k))
        events.append({"date": f.observed_on, "type": f.category.upper(),
                       "description": f"{f.name} {value}".strip()})
    for n in db.scalars(select(ClinicalNote).where(
            ClinicalNote.patient_id == patient_id, ClinicalNote.status == "SIGNED")):
        events.append({"date": n.signed_at, "type": "NOTE", "description": "Clinical note signed"})

    def moment(event):
        when = event["date"]
        if isinstance(when, datetime):
            return when
        return datetime.combine(when, time()) if when else datetime.min
    return sorted(events, key=moment, reverse=True)


def care_gaps(db, patient_id, twin=None):
    """Rule-based prompts. Each names the record it comes from; none is a diagnosis."""
    twin = twin or build(db, patient_id)
    today, gaps = date.today(), []

    def add(severity, title, detail, basis):
        gaps.append({"severity": severity, "title": title, "detail": detail, "basis": basis})

    for f in twin["followups"]:
        if f["status"] == "PAST":
            add("HIGH", "Follow-up date has passed",
                f["remarks"] or "No remarks recorded.", f"Follow-up planned for {f['date']}")
    last_visit = max((c["date"].date() for c in twin["consultations"]), default=None)
    for lab in twin["labs"]:
        latest = lab["latest"]
        if latest["outside"] and latest["date"] and (not last_visit or last_visit < latest["date"]):
            add("HIGH", f"{lab['name']} is {latest['outside']} against its printed range",
                "No consultation is recorded since this result.",
                f"{latest['value']:g} {lab['unit']} on {latest['date']}, {latest['source']['label']}")
    for r in twin["referrals"]:
        if r["status"] == "PENDING" and r["created_at"].date() < today - timedelta(days=14):
            add("MEDIUM", "Referral has waited more than two weeks", r["reason"],
                f"Referral created {r['created_at']:%Y-%m-%d}")
    for m in twin["medications"]:
        ends = fact_service.parse_date(m["details"].get("ends"))
        if m["status"] == "ACTIVE" and ends and today <= ends <= today + timedelta(days=7):
            add("MEDIUM", f"{m['name']} finishes within a week",
                "Check whether the course should end or continue.", f"Course ends {ends}")
    if last_visit and last_visit < today - timedelta(days=365):
        add("MEDIUM", "No consultation in the past year", "A routine review may be due.",
            f"Last consultation on {last_visit}")
    if twin["unverified_count"]:
        add("LOW", f"{twin['unverified_count']} values are waiting for clinician review",
            "They were read from documents automatically.", "Not part of the clinical record until then")
    order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    return sorted(gaps, key=lambda g: order[g["severity"]])


def _standing(old, new):
    """How a new result compares with the one before it, against its printed range."""
    def beyond(point):
        if not point["range"]:
            return 0 if not point["outside"] else None
        low, high = point["range"]
        return max(low - point["value"], point["value"] - high, 0)
    if old is None:
        return "NEW"
    before, after = beyond(old), beyond(new)
    if before is None or after is None or before == after:
        return "CHANGED" if old["value"] != new["value"] else "SAME"
    return "BETTER" if after < before else "WORSE"


def changes(db, patient_id, twin=None):
    """What reached the record since the latest finished visit. Its own findings are not news."""
    twin = twin or build(db, patient_id)
    visit = twin["consultations"][0] if twin["consultations"] else None
    if visit is None:
        return {"since": None, "doctor": None, "results": [], "medicines": [], "problems": [],
                "documents": []}
    since = visit["date"]

    def fresh(item, when):
        return bool((when and when > since.date())
                    or (item.get("recorded_at") and item["recorded_at"] > since))
    results = []
    for series in [*twin["labs"], *twin["vitals"]]:
        new = [p for p in series["points"] if fresh(p, p["date"])]
        if new and series["points"][-1] is new[-1]:
            old = next((p for p in reversed(series["points"]) if not any(p is n for n in new)), None)
            latest = new[-1]
            results.append({"name": series["name"], "unit": series["unit"], "latest": latest,
                            "previous": old, "status": _standing(old, latest)})
    pressure = twin["blood_pressure"]
    if pressure and fresh(pressure[0], pressure[0]["observed_on"]):
        old = next((p for p in pressure if not fresh(p, p["observed_on"])), None)
        text = [f"{p['details'].get('value')} {p['details'].get('unit') or ''}".strip() if p else None
                for p in (old, pressure[0])]
        results.append({"name": pressure[0]["name"], "unit": "", "text": text[1], "old_text": text[0],
                        "latest": None, "previous": None,
                        "status": "NEW" if not old else "SAME" if text[0] == text[1] else "CHANGED"})
    today = date.today()
    medicines = []
    for m in twin["medications"]:
        ends = fact_service.parse_date(m["details"].get("ends"))
        if ends and since.date() <= ends < today:
            medicines.append({"name": m["name"], "status": "ENDED", "date": ends,
                              "dosage": m["details"].get("dosage")})
        elif fresh(m, m["observed_on"]):
            medicines.append({"name": m["name"], "status": "NEW", "date": m["observed_on"],
                              "dosage": m["details"].get("dosage"), "verified": m["verified"]})
    problems = [{"name": d["name"], "status": "NEW", "date": d["observed_on"], "verified": d["verified"]}
                for d in twin["diagnoses"] if fresh(d, d["observed_on"])]
    problems += [{"name": r["name"], "status": "RESOLVED", "date": r["resolved_on"], "verified": True}
                 for r in twin["resolved"] if r["category"] in ("diagnosis", "finding", "history")
                 and r["resolved_at"] and r["resolved_at"] >= since]
    documents = [{"document_id": d.document_id, "name": d.file_name, "date": _local(d.uploaded_at)}
                 for d in db.scalars(select(HealthcareDocument).where(
                     HealthcareDocument.patient_id == patient_id,
                     HealthcareDocument.status == "ACTIVE")
                     .order_by(HealthcareDocument.uploaded_at.desc()))
                 if d.uploaded_at and _local(d.uploaded_at) > since]
    return {"since": since, "doctor": visit["doctor"], "results": results, "medicines": medicines,
            "problems": problems, "documents": documents}


def symptom_checks(db, patient_id, since=None):
    """What the patient described and marked since the last visit, newest first."""
    rows = db.scalars(select(SymptomAnalysis).where(SymptomAnalysis.patient_id == patient_id)
                      .order_by(SymptomAnalysis.analysis_id.desc()).limit(5))
    return [{"analysis_id": a.analysis_id, "symptoms": a.symptoms, "at": _local(a.created_at),
             "places": a.result.get("places", []), "emergency": a.result.get("emergency", False)}
            for a in rows if since is None or _local(a.created_at) > since]
