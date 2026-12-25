from datetime import datetime

from sqlalchemy import (
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    CheckConstraint,
    func
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column
)

from database import Base


class Patient(Base):

    __tablename__ = "patients"

    __table_args__ = (
        CheckConstraint(
            "gender IN ('MALE', 'FEMALE', 'OTHER')",
            name="ck_patient_gender"
        ),

        CheckConstraint(
            """
            blood_group IN (
                'A+', 'A-',
                'B+', 'B-',
                'AB+', 'AB-',
                'O+', 'O-'
            )
            """,
            name="ck_patient_blood_group"
        ),
    )

    patient_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.user_id"),
        unique=True
    )

    mrn: Mapped[str] = mapped_column(
        String,
        unique=True,
        nullable=False
    )

    first_name: Mapped[str] = mapped_column(
        String,
        nullable=False
    )

    last_name: Mapped[str] = mapped_column(
        String,
        nullable=False
    )

    phone: Mapped[str | None] = mapped_column(
        String
    )

    allergies: Mapped[str | None] = mapped_column(
        Text
    )

    medical_history: Mapped[str | None] = mapped_column(
        Text
    )

    marital_status: Mapped[str | None] = mapped_column(
        String
    )

    emergency_contact_name: Mapped[str | None] = mapped_column(
        String
    )

    emergency_contact_phone: Mapped[str | None] = mapped_column(
        String
    )

    gender: Mapped[str | None] = mapped_column(
        String
    )

    blood_group: Mapped[str | None] = mapped_column(
        String
    )

    created_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        server_default=func.current_timestamp()
    )

    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        server_default=func.current_timestamp()
    )

    def full_name(self):

        return f"{self.first_name} {self.last_name}"

    def to_dict(self):

        return {
            "patient_id": self.patient_id,
            "user_id": self.user_id,
            "mrn": self.mrn,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "gender": self.gender,
            "phone": self.phone,
            "blood_group": self.blood_group
        }