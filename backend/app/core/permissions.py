"""
Roles and permissions. An administrator can switch permissions off or back on,
but never beyond CEILING: e.g. nobody but a doctor can approve a prescription.
"""
ROLES = ("PATIENT", "DOCTOR", "NURSE", "CARE_COORDINATOR", "CAREGIVER", "PHARMACIST", "ADMIN")
STAFF = ("NURSE", "CARE_COORDINATOR")  # may join a care team

DESCRIPTIONS = {
    "records.read": "View records and documents",
    "records.write": "Upload documents",
    "records.delete": "Delete documents",
    "twin.read": "View the digital twin and timeline",
    "twin.correct": "Correct clinical facts and resolve conflicts",
    "copilot.use": "Ask the healthcare copilot",
    "symptoms.analyze": "Run symptom-to-specialty analysis",
    "extraction.review": "Approve values read from documents",
    "referral.create": "Create referrals",
    "referral.manage": "Update referral status",
    "appointment.book": "Book and change own appointments",
    "appointment.manage": "Accept or reject appointments",
    "consultation.manage": "Run consultations and write notes",
    "prescription.draft": "Draft prescriptions",
    "prescription.approve": "Approve and issue prescriptions",
    "followup.manage": "Schedule and update follow-ups",
    "consent.manage": "Grant and withdraw own consents",
    "medicines.order": "Order prescribed medicines",
    "pharmacy.manage": "Prepare and deliver medicine orders",
    "admin.users": "Manage user accounts and verify doctors",
    "admin.roles": "Change role permissions",
    "admin.audit": "Read audit logs and consent status",
    "admin.monitor": "View system health, jobs, errors and analytics",
    "admin.directory": "Manage laboratories and specialties",
}

CEILING = {
    "PATIENT": {"records.read", "records.write", "records.delete", "twin.read", "copilot.use",
                "symptoms.analyze", "appointment.book", "consent.manage", "medicines.order"},
    "DOCTOR": {"records.read", "records.write", "twin.read", "twin.correct", "copilot.use",
               "symptoms.analyze", "extraction.review", "referral.create", "referral.manage",
               "appointment.manage", "consultation.manage", "prescription.draft",
               "prescription.approve", "followup.manage"},
    "NURSE": {"records.read", "records.write", "twin.read", "copilot.use", "symptoms.analyze",
              "prescription.draft", "followup.manage"},
    "CARE_COORDINATOR": {"records.read", "twin.read", "symptoms.analyze", "referral.manage",
                         "followup.manage"},
    "CAREGIVER": {"records.read", "records.write", "twin.read", "copilot.use"},
    # Sees orders and what was prescribed for them, never a health record.
    "PHARMACIST": {"pharmacy.manage"},
    "ADMIN": {"admin.users", "admin.roles", "admin.audit", "admin.monitor", "admin.directory"},
}
# Switching these off would lock every administrator out.
LOCKED = {("ADMIN", "admin.roles"), ("ADMIN", "admin.users"), ("PATIENT", "consent.manage")}

# What a caregiver may do for one patient, chosen by that patient.
CAREGIVER_SCOPES = {"VIEW": {"records.read", "twin.read"}, "UPLOAD": {"records.write"},
                    "COPILOT": {"copilot.use"}}
