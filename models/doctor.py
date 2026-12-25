from datetime import datetime

from sqlalchemy import (
    Integer,
    String,
    DateTime,
    ForeignKey,
    func
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column
)

from database import Base


class Doctor(Base):

    __tablename__ = "providers"

    provider_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.user_id"),
        unique=True
    )

    first_name: Mapped[str] = mapped_column(
        String,
        nullable=False
    )

    last_name: Mapped[str] = mapped_column(
        String,
        nullable=False
    )

    specialty_id: Mapped[int | None] = mapped_column(
        ForeignKey("specialties.specialty_id")
    )

    license_number: Mapped[str] = mapped_column(
        String,
        unique=True,
        nullable=False
    )

    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("departments.department_id")
    )

    availability: Mapped[str | None] = mapped_column(
        String
    )

    phone: Mapped[str | None] = mapped_column(
        String
    )

    years_of_experience: Mapped[int | None] = mapped_column(
        Integer
    )

    created_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        server_default=func.current_timestamp()
    )

    def full_name(self):

        return f"Dr. {self.first_name} {self.last_name}"

    def to_dict(self):

        return {
            "provider_id": self.provider_id,
            "user_id": self.user_id,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "specialty_id": self.specialty_id,
            "license_number": self.license_number,
            "department_id": self.department_id,
            "phone": self.phone,
            "years_of_experience": self.years_of_experience
        }