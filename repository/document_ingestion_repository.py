from sqlalchemy import select

from database import get_session

from models.healthcare_document import HealthcareDocument


from models.user import User
from models.patient import Patient


class DocumentIngestionRepository:

    # =====================================
    # GET AUTHORIZED PATIENT ID
    # =====================================

    @staticmethod
    def get_authorized_patient_id(user_id):
        """
        Retrieve patient ID only when:

        1. User exists
        2. User account is ACTIVE
        3. PATIENT role is assigned
        4. Patient profile exists
        """

        with get_session() as session:

            stmt = (
                select(
                    Patient.patient_id
                )
                .join(
                    User,
                    Patient.user_id == User.user_id
                )
                .where(
                    User.user_id == user_id,
                    User.status == "ACTIVE",
                    User.role == "PATIENT"
                )
            )

            return session.scalar(stmt)

    # =====================================
    # GET AUTHORIZED HEALTHCARE DOCUMENT
    # =====================================

    @staticmethod
    def get_authorized_document(
        document_id,
        patient_id
    ):
        """
        Retrieve healthcare document metadata
        only when the document belongs to
        the specified patient.

        Returns a dictionary instead of
        a detached SQLAlchemy ORM object.
        """

        with get_session() as session:

            stmt = (
                select(
                    HealthcareDocument
                )
                .where(
                    HealthcareDocument.document_id
                    == document_id,

                    HealthcareDocument.patient_id
                    == patient_id
                )
            )

            document = session.scalar(stmt)

            if document is None:
                return None

            return {
                "document_id": document.document_id,
                "patient_id": document.patient_id,
                "uploaded_by": document.uploaded_by,
                "document_type": document.document_type,
                "file_name": document.file_name,
                "file_path": document.file_path,
                "mime_type": document.mime_type,
                "file_size": document.file_size,
                "status": document.status,
                "uploaded_at": document.uploaded_at
            }