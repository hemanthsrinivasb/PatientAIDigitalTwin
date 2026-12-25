"""Medicine orders and the pharmacist role."""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

ROLES = ("PATIENT", "DOCTOR", "NURSE", "CARE_COORDINATOR", "CAREGIVER", "ADMIN", "ORGANIZATION")
STATUSES = ("PLACED", "ACCEPTED", "PACKED", "OUT_FOR_DELIVERY", "DELIVERED", "DECLINED", "CANCELLED")


def _roles(values):
    op.drop_constraint("ck_users_role_values", "users")
    op.create_check_constraint("ck_users_role_values", "users",
                               "role IN ({})".format(", ".join(f"'{v}'" for v in values)))


def upgrade():
    _roles((*ROLES, "PHARMACIST"))
    op.create_table(
        "medicine_orders",
        sa.Column("order_id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("patient_id", sa.Integer(), sa.ForeignKey("patients.patient_id"), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("phone", sa.String(), nullable=False),
        sa.Column("note", sa.Text()),
        sa.Column("payment_method", sa.String(), nullable=False),
        sa.Column("payment_status", sa.String(), nullable=False),
        sa.Column("total", sa.Numeric(10, 2)),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("status IN ({})".format(", ".join(f"'{s}'" for s in STATUSES)),
                           name="ck_medicine_orders_status_values"),
        sa.CheckConstraint("payment_method IN ('ON_DELIVERY', 'UPI_DEMO')",
                           name="ck_medicine_orders_payment_method_values"),
        sa.CheckConstraint("payment_status IN ('DUE', 'RECEIVED')",
                           name="ck_medicine_orders_payment_status_values"))
    op.create_index("ix_medicine_orders_patient_id", "medicine_orders", ["patient_id"])
    op.create_table(
        "medicine_order_items",
        sa.Column("item_id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("medicine_orders.order_id"), nullable=False),
        sa.Column("medication_id", sa.Integer(),
                  sa.ForeignKey("prescription_medications.medication_id"), nullable=False),
        sa.Column("days", sa.Integer(), nullable=False),
        sa.CheckConstraint("days > 0", name="ck_medicine_order_items_days_positive"))
    op.create_index("ix_medicine_order_items_order_id", "medicine_order_items", ["order_id"])
    op.create_index("ix_medicine_order_items_medication_id", "medicine_order_items", ["medication_id"])
    op.create_table(
        "medicine_order_events",
        sa.Column("event_id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("medicine_orders.order_id"), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("note", sa.Text()),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.user_id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False))
    op.create_index("ix_medicine_order_events_order_id", "medicine_order_events", ["order_id"])
    op.create_index("ix_medicine_order_events_user_id", "medicine_order_events", ["user_id"])


def downgrade():
    for table in ("medicine_order_events", "medicine_order_items", "medicine_orders"):
        op.drop_table(table)
    # Refused by the database while pharmacist accounts exist.
    _roles(ROLES)
