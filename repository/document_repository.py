"""Persistence for patient healthcare documents, versions and audit records."""
from datetime import datetime, timezone
from sqlalchemy import select, func, delete
from database import get_session
from models.healthcare_document import HealthcareDocument
from models.document_entities import DocumentVersion, AuditLog
from models.ehr_entities import ClinicalExtraction


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class DocumentRepository:
    @staticmethod
    def get_active_documents(patient_id):
        with get_session() as session:
            return session.execute(
                select(HealthcareDocument.document_id, HealthcareDocument.document_type,
                       HealthcareDocument.file_name, HealthcareDocument.status,
                       HealthcareDocument.uploaded_at)
                .where(HealthcareDocument.patient_id == patient_id,
                       HealthcareDocument.status == 'ACTIVE')
                .order_by(HealthcareDocument.uploaded_at.desc())
            ).all()

    @staticmethod
    def get_active_file_paths(patient_id):
        with get_session() as session:
            return session.execute(
                select(HealthcareDocument.document_id, HealthcareDocument.file_path)
                .where(HealthcareDocument.patient_id == patient_id,
                       HealthcareDocument.status == 'ACTIVE')
            ).all()

    @staticmethod
    def create_document(patient_id, uploaded_by, document_type, file_name,
                        file_path, mime_type, file_size, uploaded_at):
        with get_session() as session:
            with session.begin():
                document = HealthcareDocument(
                    patient_id=patient_id, uploaded_by=uploaded_by,
                    document_type=document_type, file_name=file_name,
                    file_path=str(file_path), mime_type=mime_type,
                    file_size=file_size, status='ACTIVE', uploaded_at=uploaded_at)
                session.add(document)
                session.flush()
                return document.document_id

    @staticmethod
    def get_document_versions(document_id, patient_id):
        with get_session() as session:
            # Ownership is verified here as well as by the calling service.
            return session.execute(
                select(DocumentVersion.version_number, DocumentVersion.modified_at)
                .join(HealthcareDocument,
                      DocumentVersion.document_id == HealthcareDocument.document_id)
                .where(DocumentVersion.document_id == document_id,
                       HealthcareDocument.patient_id == patient_id)
                .order_by(DocumentVersion.version_number.desc())
            ).all()

    @staticmethod
    def create_document_version(document_id, file_path):
        # Compatibility with the original public service method.
        # Only call this from a trusted, already-authorized context.
        with get_session() as session:
            with session.begin():
                max_version = session.scalar(
                    select(func.max(DocumentVersion.version_number))
                    .where(DocumentVersion.document_id == document_id))
                next_version = (max_version or 0) + 1
                session.add(DocumentVersion(
                    document_id=document_id, version_number=next_version,
                    file_path=str(file_path), modified_at=utc_now()))
                return next_version

    @staticmethod
    def update_document(document_id, patient_id, file_name, file_path,
                        mime_type, file_size):
        """Save old path as a version and update metadata in one transaction."""
        with get_session() as session:
            with session.begin():
                current = session.scalar(
                    select(HealthcareDocument).where(
                        HealthcareDocument.document_id == document_id,
                        HealthcareDocument.patient_id == patient_id,
                        HealthcareDocument.status == 'ACTIVE'))
                if current is None:
                    raise PermissionError('Document update not authorized.')
                max_version = session.scalar(
                    select(func.max(DocumentVersion.version_number))
                    .where(DocumentVersion.document_id == document_id))
                next_version = (max_version or 0) + 1
                session.add(DocumentVersion(
                    document_id=document_id, version_number=next_version,
                    file_path=current.file_path, modified_at=utc_now()))
                current.file_name = file_name
                current.file_path = str(file_path)
                current.mime_type = mime_type
                current.file_size = file_size
                current.status = 'ACTIVE'
                return next_version

    @staticmethod
    def soft_delete_document(document_id, patient_id, user_id):
        """Soft delete and audit atomically. Never delete the original file."""
        with get_session() as session:
            with session.begin():
                current = session.scalar(
                    select(HealthcareDocument).where(
                        HealthcareDocument.document_id == document_id,
                        HealthcareDocument.patient_id == patient_id,
                        HealthcareDocument.status == 'ACTIVE'))
                if current is None:
                    raise PermissionError('Document not found or access denied.')
                current.status = 'DELETED'
                session.execute(delete(ClinicalExtraction).where(
                    ClinicalExtraction.document_id == document_id))
                session.add(AuditLog(
                    user_id=user_id, patient_id=patient_id,
                    action='DELETE_DOCUMENT', entity_name='healthcare_documents',
                    entity_id=document_id, old_value='ACTIVE', new_value='DELETED',
                    performed_at=utc_now()))
                return True
