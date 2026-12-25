from models.user import User
from models.patient import Patient
from models.doctor import Doctor
from models.organization import Organization
from models.appointment_entities import Consent, TimelineEvent
from models.consultation import Consultation
from models.clinical_entities import (
    Prescription,
    PrescriptionMedication,
    MedicationHistory,
    Followup
)
from models.notification import Notification
from models.healthcare_document import HealthcareDocument
from models.document_entities import (
    DocumentVersion,
    AuditLog
)
from models.ehr_entities import (
    LabReport,
    Referral,
    CarePlan,
    RiskAssessment
)
from models.specialist_recommendation import (
    SpecialistRecommendation
)