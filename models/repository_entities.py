from datetime import date, datetime

from sqlalchemy import (
    Integer,
    String,
    Text,
    Date,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    func
)

from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class Specialty(Base):
    __tablename__ = "specialties"

    specialty_id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )
    specialty_name: Mapped[str | None] = mapped_column(
        String, unique=True
    )


class Department(Base):
    __tablename__ = "departments"

    department_id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )
    department_name: Mapped[str] = mapped_column(
        String, unique=True, nullable=False
    )


class Appointment(Base):
    __tablename__ = "appointments"

    appointment_id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )
    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patients.patient_id"), nullable=False
    )
    provider_id: Mapped[int | None] = mapped_column(
        ForeignKey("providers.provider_id")
    )
    appointment_date: Mapped[datetime] = mapped_column(
        DateTime, nullable=False
    )
    appointment_reason: Mapped[str | None] = mapped_column(Text)
    patient_remarks: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str | None] = mapped_column(
        String, server_default="PENDING"
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime | None] = mapped_column(
        DateTime, server_default=func.current_timestamp()
    )


class Laboratory(Base):
    __tablename__ = "laboratories"

    laboratory_id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )
    organization_id: Mapped[int | None] = mapped_column(
        ForeignKey("organizations.organization_id")
    )
    laboratory_name: Mapped[str] = mapped_column(
        String, nullable=False
    )
    license_number: Mapped[str | None] = mapped_column(String)
    contact_person: Mapped[str | None] = mapped_column(String)
    phone: Mapped[str | None] = mapped_column(String)
    email: Mapped[str | None] = mapped_column(String)
    address: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str | None] = mapped_column(String)
    created_at: Mapped[datetime | None] = mapped_column(
        DateTime, server_default=func.current_timestamp()
    )


class OrganizationProvider(Base):
    __tablename__ = "organization_providers"

    __table_args__ = (
        UniqueConstraint("organization_id", "provider_id"),
    )

    organization_provider_id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )
    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.organization_id"),
        nullable=False
    )
    provider_id: Mapped[int] = mapped_column(
        ForeignKey("providers.provider_id"),
        nullable=False
    )
    employment_type: Mapped[str | None] = mapped_column(String)
    joined_on: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str | None] = mapped_column(String)


class OrganizationDepartment(Base):
    __tablename__ = "organization_departments"

    department_id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )
    organization_id: Mapped[int | None] = mapped_column(
        ForeignKey("organizations.organization_id")
    )
    department_name: Mapped[str | None] = mapped_column(String)
    description: Mapped[str | None] = mapped_column(Text)


class ProviderDepartmentMap(Base):
    __tablename__ = "provider_department_map"

    provider_department_id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )
    provider_id: Mapped[int | None] = mapped_column(
        ForeignKey("providers.provider_id")
    )
    department_id: Mapped[int | None] = mapped_column(
        ForeignKey("organization_departments.department_id")
    )


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"

    knowledge_doc_id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )
    title: Mapped[str | None] = mapped_column(String)
    source_type: Mapped[str | None] = mapped_column(String)
    file_path: Mapped[str | None] = mapped_column(String)
    uploaded_at: Mapped[datetime | None] = mapped_column(DateTime)


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    chunk_id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )
    knowledge_doc_id: Mapped[int | None] = mapped_column(
        ForeignKey("knowledge_documents.knowledge_doc_id")
    )
    chunk_index: Mapped[int | None] = mapped_column(Integer)
    chunk_text: Mapped[str | None] = mapped_column(Text)
    page_start: Mapped[int | None] = mapped_column(Integer)
    page_end: Mapped[int | None] = mapped_column(Integer)
    section: Mapped[str | None] = mapped_column(String)
    vector_store_reference: Mapped[str | None] = mapped_column(String)
    embedding_model: Mapped[str | None] = mapped_column(String)
    embedding_dimension: Mapped[int | None] = mapped_column(Integer)
    embedded_at: Mapped[datetime | None] = mapped_column(DateTime)
