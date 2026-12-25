"""
Background work, kept in the ai_jobs table so nothing is lost on a restart.
One thread inside the API process: no Redis or Celery is needed on Windows.
"""
import logging
import threading
from datetime import date, timedelta

from sqlalchemy import delete, select, update

from app.core import config
from app.core.security import utcnow
from app.integrations import email, storage
from app.models.web import (
    AiJob, ClinicalNote, DocumentMeta, EmailMessage, PatientDetails, ReminderSent)
from app.services import models, notify
from database import SessionLocal
from models.clinical_entities import Followup
from models.document_entities import AuditLog, DocumentVersion
from models.healthcare_document import HealthcareDocument
from models.patient import Patient
from models.repository_entities import DocumentChunk, KnowledgeDocument
from models.user import User
from rag.llm_client import external_ai_allowed

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 3
wake = threading.Event()
_stop = threading.Event()
_thread = None


def enqueue(db, kind, user, patient_id=None, document_id=None, note_id=None):
    job = AiJob(kind=kind, requested_by=user.user_id, patient_id=patient_id,
                document_id=document_id, note_id=note_id)
    db.add(job)
    db.flush()
    return job


def allows_external_ai(patient_id):
    with SessionLocal() as db:
        details = db.get(PatientDetails, patient_id)
        return bool(details and details.allow_external_ai)


def process_document(job):
    models.prepare()
    from services.document_ingestion_service import DocumentIngestionService
    from services.document_service import DocumentService

    with SessionLocal() as db:
        document = db.get(HealthcareDocument, job.document_id)
        if document.status != "ACTIVE":
            return {"skipped": "The document was deleted."}
        owner = db.scalar(select(User).join(Patient, Patient.user_id == User.user_id)
                          .where(Patient.patient_id == job.patient_id))
    result = DocumentIngestionService.process_document(
        {"user_id": owner.user_id, "role": "PATIENT"}, job.document_id)
    # The pipeline writes readable working copies; the database holds what is needed.
    DocumentService.cleanup_generated_document_files(
        job.patient_id, job.document_id, result["knowledge_doc_id"])
    return {"chunks": result["chunks_saved"],
            "extraction": result["extraction_status"], "method": result["extraction_method"],
            "vectors": result["vector_status"]}


def draft_note(job):
    from app.agents import voice
    voice.draft(job.note_id)
    with SessionLocal() as db:
        return {"note_status": db.get(ClinicalNote, job.note_id).status}


HANDLERS = {"PROCESS_DOCUMENT": process_document, "VOICE_NOTE": draft_note}


def run_next():
    """Run one waiting job. False when there is none."""
    with SessionLocal() as db, db.begin():
        job = db.scalar(select(AiJob).where(
            AiJob.status == "QUEUED", AiJob.run_after <= utcnow())
            .order_by(AiJob.job_id).limit(1).with_for_update(skip_locked=True))
        if job is None:
            return False
        job.status, job.started_at, job.attempts = "RUNNING", utcnow(), job.attempts + 1
    token = external_ai_allowed.set(allows_external_ai(job.patient_id))
    try:
        values = {"status": "SUCCEEDED", "result": HANDLERS[job.kind](job), "error": None}
    except Exception as error:
        logger.exception("Job %s (%s) failed.", job.job_id, job.kind)
        # Bad input will fail again; anything else may be temporary.
        final = isinstance(error, (ValueError, FileNotFoundError, PermissionError))
        retry = not final and job.attempts < MAX_ATTEMPTS
        values = {"status": "QUEUED" if retry else "FAILED",
                  "error": f"{type(error).__name__}: {error}"[:300] if final
                  else type(error).__name__,
                  "run_after": utcnow() + timedelta(seconds=30 * job.attempts)}
    finally:
        external_ai_allowed.reset(token)
    with SessionLocal() as db, db.begin():
        db.execute(update(AiJob).where(AiJob.job_id == job.job_id)
                   .values(finished_at=utcnow(), **values))
        if values["status"] != "QUEUED" and job.kind == "PROCESS_DOCUMENT":
            ok = values["status"] == "SUCCEEDED"
            notify.patient(db, job.patient_id, "DOCUMENT",
                           "Document processed" if ok else "Document could not be read",
                           "Its contents are now in your digital twin, marked unverified until a "
                           "clinician reviews them." if ok else
                           "The file is stored safely, but no information could be read from it.")
    return True


def send_emails():
    if not email.configured():
        return
    with SessionLocal() as db, db.begin():
        rows = db.execute(
            select(EmailMessage, User.email).join(User, User.user_id == EmailMessage.user_id)
            .where(EmailMessage.status == "PENDING").order_by(EmailMessage.email_id).limit(20)
            .with_for_update(of=EmailMessage, skip_locked=True)).all()
        for message, address in rows:
            message.attempts += 1
            try:
                email.send(address, message.subject, message.body)
                message.status, message.sent_at = "SENT", utcnow()
            except Exception as error:
                logger.warning("Email %s not sent (%s).", message.email_id, type(error).__name__)
                if message.attempts >= MAX_ATTEMPTS:
                    message.status = "FAILED"


def send_reminders():
    """One notification per follow-up, up to two days before it."""
    today = date.today()
    with SessionLocal() as db, db.begin():
        for f in db.scalars(select(Followup).where(
                Followup.status == "SCHEDULED",
                Followup.followup_date.between(today, today + timedelta(days=2)))):
            key = f"followup:{f.followup_id}:{f.followup_date}"
            if db.get(ReminderSent, key) is None:
                db.add(ReminderSent(key=key))
                notify.patient(db, f.patient_id, "FOLLOWUP", "Follow-up reminder",
                               f"You have a follow-up on {f.followup_date}. {f.remarks or ''}".strip())


def erase_expired():
    """Erase the files and text of deleted documents whose retention period is over."""
    with SessionLocal() as db, db.begin():
        rows = db.execute(
            select(HealthcareDocument, DocumentMeta)
            .join(DocumentMeta, DocumentMeta.document_id == HealthcareDocument.document_id)
            .where(HealthcareDocument.status == "DELETED", DocumentMeta.retain_until < date.today(),
                   HealthcareDocument.file_path.is_not(None)).limit(100)).all()
        for document, meta in rows:
            versions = db.scalars(select(DocumentVersion).where(
                DocumentVersion.document_id == document.document_id)).all()
            for item in (document, *versions):
                if item.file_path:
                    storage.delete(item.file_path)
                    item.file_path = None
            knowledge = select(KnowledgeDocument.knowledge_doc_id).where(
                KnowledgeDocument.file_path == f"healthcare-document://{document.document_id}")
            db.execute(delete(DocumentChunk).where(DocumentChunk.knowledge_doc_id.in_(knowledge)))
            db.add(AuditLog(patient_id=document.patient_id, action="RETENTION_ERASE",
                            entity_name="healthcare_documents", entity_id=document.document_id,
                            performed_at=utcnow()))
    return len(rows)


def _loop():
    try:
        models.prepare()
    except Exception:
        logger.exception("The models could not be loaded.")
    reminders_due = utcnow()
    while not _stop.is_set():
        try:
            busy = run_next()
            send_emails()
            if utcnow() >= reminders_due:
                send_reminders()
                erase_expired()
                reminders_due = utcnow() + timedelta(hours=1)
        except Exception:
            logger.exception("Background loop error.")
            busy = False
        if not busy:
            wake.wait(2)
            wake.clear()


def alive():
    return _thread is not None and _thread.is_alive()


def start():
    global _thread
    if not config.RUN_WORKER or alive():
        return
    with SessionLocal() as db, db.begin():  # interrupted by a restart
        db.execute(update(AiJob).where(AiJob.status == "RUNNING", AiJob.kind.in_(HANDLERS))
                   .values(status="QUEUED"))
        # Nobody is waiting for these answers any more.
        db.execute(update(AiJob).where(AiJob.status == "RUNNING").values(
            status="FAILED", error="Interrupted by a restart", finished_at=utcnow()))
    _stop.clear()
    _thread = threading.Thread(target=_loop, name="worker", daemon=True)
    _thread.start()


def stop():
    _stop.set()
    wake.set()
    if _thread is not None:
        _thread.join(timeout=10)
