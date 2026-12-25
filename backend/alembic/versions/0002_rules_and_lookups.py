"""Rules from schema.sql that the models do not carry, slot uniqueness, indexes and lookups."""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

CHECKS = {
    ("users", "role"): ("PATIENT", "DOCTOR", "NURSE", "CARE_COORDINATOR", "CAREGIVER", "ADMIN",
                        "ORGANIZATION"),
    ("appointments", "status"): ("PENDING", "APPROVED", "REJECTED", "CONSULTING", "COMPLETED",
                                 "CANCELLED"),
    ("medication_history", "status"): ("ACTIVE", "COMPLETED", "DISCONTINUED"),
    ("followups", "status"): ("SCHEDULED", "COMPLETED", "CANCELLED"),
    ("consents", "status"): ("GRANTED", "REVOKED", "EXPIRED"),
    ("waitlist", "status"): ("WAITING", "BOOKED", "CANCELLED"),
    ("provider_verifications", "status"): ("PENDING", "VERIFIED", "REJECTED"),
    ("care_links", "status"): ("PENDING", "ACTIVE", "DECLINED", "REVOKED"),
    ("clinical_facts", "status"): ("ACTIVE", "SUPERSEDED", "RESOLVED", "ENTERED_IN_ERROR"),
    ("prescription_drafts", "status"): ("DRAFT", "APPROVED", "REJECTED"),
    ("clinical_notes", "status"): ("PROCESSING", "NEEDS_TRANSCRIPT", "DRAFT", "SIGNED"),
    ("ai_jobs", "status"): ("QUEUED", "RUNNING", "SUCCEEDED", "FAILED"),
}
INDEXES = {
    "patients": ("last_name",), "appointments": ("patient_id", "provider_id"),
    "consultations": ("patient_id", "provider_id"), "prescriptions": ("patient_id",),
    "prescription_medications": ("prescription_id",), "medication_history": ("patient_id",),
    "lab_reports": ("patient_id",), "clinical_extractions": ("patient_id", "document_id"),
    "referrals": ("patient_id", "to_provider_id", "from_provider_id"),
    "followups": ("patient_id", "followup_date"), "care_plans": ("patient_id",),
    "consents": ("patient_id", "provider_id"), "audit_logs": ("patient_id", "user_id", "action"),
    "notifications": ("patient_id", "provider_id"), "healthcare_documents": ("patient_id",),
    "document_versions": ("document_id",), "document_chunks": ("knowledge_doc_id",),
    "knowledge_documents": ("file_path",), "timeline_events": ("patient_id",),
    "specialist_recommendations": ("patient_id",), "waitlist": ("provider_id",),
}
SPECIALTIES = ("PHYSICIAN", "CARDIOLOGIST", "DERMATOLOGIST", "NEUROLOGIST", "ORTHOPEDIC SURGEON",
               "PEDIATRICIAN", "GYNECOLOGIST", "OPHTHALMOLOGIST", "ENT SPECIALIST", "PSYCHIATRIST")
DEPARTMENTS = ("General Medicine", "Cardiology", "Dermatology", "Neurology", "Orthopedics",
               "Pediatrics", "Gynecology", "Ophthalmology", "ENT", "Psychiatry")


def upgrade():
    for (table, column), values in CHECKS.items():
        allowed = ", ".join(f"'{v}'" for v in values)
        op.create_check_constraint(f"ck_{table}_{column}_values", table, f"{column} IN ({allowed})")
    for table, columns in INDEXES.items():
        for column in columns:
            op.create_index(f"idx_{table}_{column}", table, [column])
    # Two people booking at the same moment: the database lets only one through.
    op.create_index("uq_appointment_slot", "appointments", ["provider_id", "appointment_date"],
                    unique=True,
                    postgresql_where=sa.text("status NOT IN ('REJECTED', 'CANCELLED')"))
    for table, column, values in (("specialties", "specialty_name", SPECIALTIES),
                                  ("departments", "department_name", DEPARTMENTS)):
        op.bulk_insert(sa.table(table, sa.column(column, sa.String)), [{column: v} for v in values])
    # The audit log can be added to, never edited.
    op.execute("""CREATE FUNCTION audit_is_append_only() RETURNS trigger LANGUAGE plpgsql AS
                  $$ BEGIN RAISE EXCEPTION 'audit_logs is append-only'; END $$""")
    op.execute("""CREATE TRIGGER audit_append_only BEFORE UPDATE OR DELETE ON audit_logs
                  FOR EACH ROW EXECUTE FUNCTION audit_is_append_only()""")


def downgrade():
    op.execute("DROP TRIGGER audit_append_only ON audit_logs")
    op.execute("DROP FUNCTION audit_is_append_only()")
    op.execute("DELETE FROM departments")
    op.execute("DELETE FROM specialties")
    op.drop_index("uq_appointment_slot", "appointments")
    for table, columns in INDEXES.items():
        for column in columns:
            op.drop_index(f"idx_{table}_{column}", table)
    for table, column in CHECKS:
        op.drop_constraint(f"ck_{table}_{column}_values", table)
