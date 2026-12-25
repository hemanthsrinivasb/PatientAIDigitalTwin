from datetime import datetime

from sqlalchemy import (
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column
)

from database import Base


class DocumentVersion(Base):

    __tablename__ = "document_versions"

    version_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    document_id: Mapped[int | None] = mapped_column(
        ForeignKey("healthcare_documents.document_id")
    )

    version_number: Mapped[int | None] = mapped_column(
        Integer
    )

    file_path: Mapped[str | None] = mapped_column(
        String
    )

    modified_at: Mapped[datetime | None] = mapped_column(
        DateTime
    )


class AuditLog(Base):

    __tablename__ = "audit_logs"

    audit_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.user_id")
    )

    patient_id: Mapped[int | None] = mapped_column(
        ForeignKey("patients.patient_id")
    )

    action: Mapped[str | None] = mapped_column(
        String
    )

    entity_name: Mapped[str | None] = mapped_column(
        String
    )

    entity_id: Mapped[int | None] = mapped_column(
        Integer
    )

    old_value: Mapped[str | None] = mapped_column(
        Text
    )

    new_value: Mapped[str | None] = mapped_column(
        Text
    )

    ip_address: Mapped[str | None] = mapped_column(
        String
    )

    performed_at: Mapped[datetime | None] = mapped_column(
        DateTime
    )