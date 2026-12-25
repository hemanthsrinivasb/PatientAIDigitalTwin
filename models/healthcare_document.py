from datetime import datetime

from sqlalchemy import (
    Integer,
    String,
    DateTime,
    ForeignKey
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column
)

from database import Base


class HealthcareDocument(Base):

    __tablename__ = "healthcare_documents"

    document_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    patient_id: Mapped[int | None] = mapped_column(
        ForeignKey("patients.patient_id")
    )

    uploaded_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.user_id")
    )

    document_type: Mapped[str | None] = mapped_column(String)

    file_name: Mapped[str | None] = mapped_column(String)

    file_path: Mapped[str | None] = mapped_column(String)

    mime_type: Mapped[str | None] = mapped_column(String)

    file_size: Mapped[int | None] = mapped_column(Integer)

    status: Mapped[str | None] = mapped_column(String)

    uploaded_at: Mapped[datetime | None] = mapped_column(DateTime)