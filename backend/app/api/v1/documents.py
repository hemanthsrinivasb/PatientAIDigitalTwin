"""Healthcare records: upload, search, download, versions and review of extracted values."""
import mimetypes
from datetime import date, datetime, time, timedelta
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from sqlalchemy import func, or_, select, text

from app.api.common import Input, Page, Text, found, like, order, page_params, paged, utc
from app.core import config
from app.core.deps import CurrentUser, Db, audit, patient_access, require, visible_patients
from app.core.ratelimit import check
from app.core.security import utcnow
from app.integrations import storage
from app.models.web import AiJob, DocumentMeta
from app.services import facts, notify
from app.workers import jobs
from models.appointment_entities import TimelineEvent
from models.ehr_entities import ClinicalExtraction
from models.healthcare_document import HealthcareDocument
from models.patient import Patient
from models.repository_entities import DocumentChunk, KnowledgeDocument
from models.user import User
from repository.document_repository import DocumentRepository

router = APIRouter(tags=["Records and clinical intelligence"])
Kind = Literal["PRESCRIPTION", "LAB_REPORT", "DIAGNOSTIC_REPORT", "DISCHARGE_SUMMARY",
               "INSURANCE", "OTHER"]


class Review(Input):
    category: Literal[tuple(facts.SINGULAR)]
    index: Annotated[int, Query(ge=0)]
    decision: Literal["APPROVED", "EDITED", "REJECTED"]
    name: Text(500) | None = None
    values: dict[Text(40), Text(500, 0)] | None = None
    note: Text(1000, 0) | None = None


def _job_of(db, document_id):
    job = db.scalar(select(AiJob).where(AiJob.document_id == document_id)
                    .order_by(AiJob.job_id.desc()).limit(1))
    return {"status": job.status, "error": job.error if job.status == "FAILED" else None,
            "result": job.result} if job else None


def _document(db, document, meta, uploader=None):
    return {"document_id": document.document_id, "patient_id": document.patient_id,
            "type": document.document_type, "file_name": document.file_name,
            "mime_type": document.mime_type, "size": document.file_size,
            "uploaded_at": utc(document.uploaded_at), "uploaded_by": uploader,
            "description": meta.description if meta else None,
            "document_date": meta.document_date if meta else None,
            "processing": _job_of(db, document.document_id)}


def _get(db, patient_id, document_id):
    row = db.execute(
        select(HealthcareDocument, DocumentMeta, User.username)
        .outerjoin(DocumentMeta, DocumentMeta.document_id == HealthcareDocument.document_id)
        .outerjoin(User, User.user_id == HealthcareDocument.uploaded_by)
        .where(HealthcareDocument.document_id == document_id,
               HealthcareDocument.patient_id == patient_id,
               HealthcareDocument.status == "ACTIVE")).first()
    return found(row, "Document")


def _read(upload):
    try:
        return storage.read_upload(upload, storage.DOCUMENT_TYPES)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@router.get("/patients/{patient_id}/documents")
def list_documents(patient_id: int, user: CurrentUser, db: Db,
                   page: Annotated[Page, Depends(page_params)], type: Kind | None = None,
                   q: Annotated[str | None, Query(max_length=100)] = None,
                   date_from: date | None = None, date_to: date | None = None,
                   sort: str = "-uploaded_at", access=patient_access("records.read")):
    """q searches file names, descriptions and the text inside documents."""
    query = (select(HealthcareDocument, DocumentMeta, User.username)
             .outerjoin(DocumentMeta, DocumentMeta.document_id == HealthcareDocument.document_id)
             .outerjoin(User, User.user_id == HealthcareDocument.uploaded_by)
             .where(HealthcareDocument.patient_id == patient_id,
                    HealthcareDocument.status == "ACTIVE")
             .order_by(order(sort, {"uploaded_at": HealthcareDocument.uploaded_at,
                                    "file_name": HealthcareDocument.file_name,
                                    "type": HealthcareDocument.document_type}),
                       HealthcareDocument.document_id.desc()))
    if type:
        query = query.where(HealthcareDocument.document_type == type)
    if date_from:
        query = query.where(HealthcareDocument.uploaded_at >= datetime.combine(date_from, time()))
    if date_to:
        query = query.where(HealthcareDocument.uploaded_at
                            < datetime.combine(date_to, time()) + timedelta(days=1))
    if q:
        inside = (select(DocumentChunk.chunk_id)
                  .join(KnowledgeDocument,
                        KnowledgeDocument.knowledge_doc_id == DocumentChunk.knowledge_doc_id)
                  .where(KnowledgeDocument.file_path == func.concat(
                      "healthcare-document://", HealthcareDocument.document_id),
                      DocumentChunk.chunk_text.ilike(like(q))).exists())
        query = query.where(or_(HealthcareDocument.file_name.ilike(like(q)),
                                DocumentMeta.description.ilike(like(q)), inside))
    if page.offset == 0:
        audit(db, user, "VIEW_DOCUMENTS", patient_id=patient_id)
    return paged(db, query, page, lambda r: _document(db, *r))


@router.post("/patients/{patient_id}/documents", status_code=201)
def upload_document(patient_id: int, user: CurrentUser, db: Db,
                    file: Annotated[UploadFile, File()], type: Annotated[Kind, Form()],
                    description: Annotated[str | None, Form(max_length=1000)] = None,
                    document_date: Annotated[date | None, Form()] = None,
                    access=patient_access("records.write")):
    check(("upload", user.user_id), 30, 3600)
    name, suffix, data = _read(file)
    digest = storage.digest(data)
    # One upload at a time per patient, so the duplicate check cannot be raced.
    db.execute(text("SELECT pg_advisory_xact_lock(7001, :id)"), {"id": patient_id})
    duplicate = db.scalar(
        select(HealthcareDocument.file_name)
        .join(DocumentMeta, DocumentMeta.document_id == HealthcareDocument.document_id)
        .where(HealthcareDocument.patient_id == patient_id, HealthcareDocument.status == "ACTIVE",
               DocumentMeta.sha256 == digest).limit(1))
    if duplicate:
        raise HTTPException(409, f'This file is already uploaded as "{duplicate}".')
    path = storage.save(patient_id, suffix, data)
    try:
        document = HealthcareDocument(
            patient_id=patient_id, uploaded_by=user.user_id, document_type=type, file_name=name,
            file_path=str(path), mime_type=storage.DOCUMENT_TYPES[suffix], file_size=len(data),
            status="ACTIVE", uploaded_at=utcnow())
        db.add(document)
        db.flush()
        db.add(DocumentMeta(document_id=document.document_id, sha256=digest,
                            description=description or None, document_date=document_date))
        db.add(TimelineEvent(patient_id=patient_id, event_type="DOCUMENT_UPLOAD",
                             reference_id=document.document_id, event_date=document.uploaded_at,
                             description="Healthcare document uploaded", created_at=utcnow()))
        jobs.enqueue(db, "PROCESS_DOCUMENT", user, patient_id, document.document_id)
        audit(db, user, "UPLOAD_DOCUMENT", patient_id, "healthcare_documents", document.document_id)
        if user.patient_id != patient_id:
            notify.patient(db, patient_id, "DOCUMENT", "Document added to your record",
                           f"{name} was uploaded by your care team or caregiver.")
        db.commit()
    except Exception:
        storage.delete(path)
        raise
    jobs.wake.set()
    return _document(db, document, db.get(DocumentMeta, document.document_id), user.username)


@router.get("/patients/{patient_id}/documents/{document_id}")
def document_detail(patient_id: int, document_id: int, user: CurrentUser, db: Db,
                    access=patient_access("records.read")):
    row = _get(db, patient_id, document_id)
    audit(db, user, "VIEW_DOCUMENT", patient_id, "healthcare_documents", document_id)
    chunks = db.scalars(
        select(DocumentChunk).join(
            KnowledgeDocument, KnowledgeDocument.knowledge_doc_id == DocumentChunk.knowledge_doc_id)
        .where(KnowledgeDocument.file_path == f"healthcare-document://{document_id}")
        .order_by(DocumentChunk.chunk_index)).all()
    return {**_document(db, *row),
            "versions": [{"version": v.version_number, "modified_at": utc(v.modified_at)}
                         for v in DocumentRepository.get_document_versions(document_id, patient_id)],
            "text": [{"page_start": c.page_start, "page_end": c.page_end, "section": c.section,
                      "text": c.chunk_text} for c in chunks],
            "extracted": [i for i in facts.extracted_items(patient_id, pending_only=False)
                          if i["document_id"] == document_id]}


@router.get("/patients/{patient_id}/documents/{document_id}/file")
def download_document(patient_id: int, document_id: int, user: CurrentUser, db: Db,
                      access=patient_access("records.read")):
    document = _get(db, patient_id, document_id)[0]
    audit(db, user, "DOWNLOAD_DOCUMENT", patient_id, "healthcare_documents", document_id)
    try:
        data = storage.load(document.file_path)
    except FileNotFoundError as error:
        raise HTTPException(404, str(error)) from error
    return Response(data, media_type=document.mime_type or "application/octet-stream", headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(document.file_name)}",
        "Cache-Control": "no-store"})


@router.put("/patients/{patient_id}/documents/{document_id}/file")
def replace_document(patient_id: int, document_id: int, user: CurrentUser, db: Db,
                     file: Annotated[UploadFile, File()], access=patient_access("records.write")):
    """Store a new version; the previous file is kept."""
    check(("upload", user.user_id), 30, 3600)
    _get(db, patient_id, document_id)
    name, suffix, data = _read(file)
    path = storage.save(patient_id, suffix, data)
    try:
        version = DocumentRepository.update_document(
            document_id, patient_id, name, path,
            mimetypes.guess_type(name)[0] or storage.DOCUMENT_TYPES[suffix], len(data))
    except Exception:
        storage.delete(path)
        raise
    from services.document_ingestion_service import DocumentIngestionService
    DocumentIngestionService.purge_derived_data(patient_id, document_id)
    meta = db.get(DocumentMeta, document_id)
    if meta:
        meta.sha256 = storage.digest(data)
    jobs.enqueue(db, "PROCESS_DOCUMENT", user, patient_id, document_id)
    audit(db, user, "REPLACE_DOCUMENT", patient_id, "healthcare_documents", document_id)
    db.commit()
    jobs.wake.set()
    return {"version_kept": version}


@router.post("/patients/{patient_id}/documents/{document_id}/reprocess", status_code=202)
def reprocess(patient_id: int, document_id: int, user: CurrentUser, db: Db,
              access=patient_access("records.write")):
    _get(db, patient_id, document_id)
    state = _job_of(db, document_id)
    if state and state["status"] in ("QUEUED", "RUNNING"):
        raise HTTPException(409, "This document is already being processed.")
    jobs.enqueue(db, "PROCESS_DOCUMENT", user, patient_id, document_id)
    audit(db, user, "REPROCESS_DOCUMENT", patient_id, "healthcare_documents", document_id)
    db.commit()
    jobs.wake.set()
    return {"status": "QUEUED"}


@router.delete("/patients/{patient_id}/documents/{document_id}", status_code=204)
def delete_document(patient_id: int, document_id: int, user: CurrentUser, db: Db,
                    access=patient_access("records.delete")):
    """Hidden everywhere at once; the encrypted file stays until the retention date."""
    _get(db, patient_id, document_id)
    DocumentRepository.soft_delete_document(document_id, patient_id, user.user_id)
    meta = db.get(DocumentMeta, document_id)
    if meta:
        meta.deleted_at = utcnow()
        meta.retain_until = date.today() + timedelta(days=config.RETENTION_DAYS)
    from rag.vector_store import VectorStore
    VectorStore.forget_patient_records(patient_id)
    VectorStore.delete_document_vectors(document_id=document_id, patient_id=patient_id)


@router.get("/clinical-intelligence/queue")
def review_queue(db: Db, user=require("extraction.review"), patient_id: int | None = None):
    """Unreviewed values from documents of patients this doctor may open."""
    query = select(Patient).where(visible_patients(user), select(ClinicalExtraction.extraction_id)
                                  .where(ClinicalExtraction.patient_id == Patient.patient_id).exists())
    if patient_id:
        query = query.where(Patient.patient_id == patient_id)
    result = []
    for patient in db.scalars(query.limit(100)):
        items = facts.extracted_items(patient.patient_id)
        if items:
            audit(db, user, "VIEW_EXTRACTIONS", patient_id=patient.patient_id)
            result.append({"patient_id": patient.patient_id,
                           "patient": patient.full_name(), "mrn": patient.mrn, "items": items})
    return result


@router.post("/patients/{patient_id}/extractions/{extraction_id}/review")
def review_extraction(patient_id: int, extraction_id: int, form: Review, user: CurrentUser, db: Db,
                      access=patient_access("extraction.review")):
    """Only an approved value becomes authoritative clinical data."""
    if form.decision == "EDITED" and not (form.name or form.values):
        raise HTTPException(422, "Give the corrected name or values.")
    edited = form.decision == "EDITED"
    try:
        fact = facts.review(db, user, patient_id, extraction_id, form.category, form.index,
                            form.decision, form.name if edited else None,
                            form.values if edited else None, form.note)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    except ValueError as error:
        raise HTTPException(409, str(error)) from error
    audit(db, user, "REVIEW_EXTRACTION", patient_id, "clinical_extractions", extraction_id,
          new=form.decision)
    return {"decision": form.decision, "fact_id": fact.fact_id if fact else None}
