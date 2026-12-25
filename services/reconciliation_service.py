"""
Retry incomplete document processing.

For each of the patient's active documents: run ingestion if it has no stored
chunks, re-synchronize vectors if they are inconsistent, and extract fields if
none are stored. Safe to run repeatedly; no scheduler is involved.
"""
import logging

from rag.embedding_service import EmbeddingService
from repository.document_chunk_repository import DocumentChunkRepository
from repository.document_repository import DocumentRepository
from repository.extraction_repository import ExtractionRepository
from repository.vector_repository import VectorRepository
from services.document_ingestion_service import DocumentIngestionService
from services.vector_sync_service import VectorSyncService

logger = logging.getLogger(__name__)


class ReconciliationService:

    @classmethod
    def reconcile(cls, user_data):
        """Return [(document_id, action, outcome)] for documents needing work."""
        patient_id = DocumentIngestionService.get_patient_id(user_data)
        results = []
        for row in DocumentRepository.get_active_documents(patient_id):
            action = "check"
            try:
                existing = DocumentIngestionService.find_existing_knowledge_document(
                    row.document_id)
                knowledge_id = existing and existing["knowledge_doc_id"]

                if not knowledge_id or not DocumentChunkRepository.count_chunks(knowledge_id):
                    action = "process"
                    DocumentIngestionService.process_document(user_data, row.document_id)
                    results.append((row.document_id, action, "OK"))
                    continue

                if not cls.vectors_current(patient_id, row.document_id, knowledge_id):
                    action = "sync vectors"
                    VectorSyncService.sync_document(patient_id, row.document_id, knowledge_id)
                    results.append((row.document_id, action, "OK"))

                if not ExtractionRepository.exists(row.document_id):
                    action = "extract fields"
                    DocumentIngestionService.extract_fields(
                        patient_id, row.document_id, knowledge_id)
                    results.append((row.document_id, action, "OK"))

            except FileNotFoundError:
                results.append((row.document_id, action, "SOURCE FILE MISSING"))
            except PermissionError as error:
                # e.g. a stored path that points outside this installation
                results.append((row.document_id, action, f"SKIPPED: {error}"))
            except Exception as error:
                logger.exception("Reconciliation failed for document %s", row.document_id)
                results.append((row.document_id, action, f"FAILED ({type(error).__name__})"))
        return results

    @staticmethod
    def vectors_current(patient_id, document_id, knowledge_id):
        EmbeddingService.ensure_ready()
        metadata = VectorRepository.get_by_knowledge_document(knowledge_id)
        if any(m["embedding_model"] != EmbeddingService.MODEL_NAME for m in metadata):
            return False
        return VectorSyncService.verify_sync(
            patient_id, document_id, knowledge_id)["synchronized"]

    @classmethod
    def run_and_report(cls, user_data, quiet=True):
        try:
            results = cls.reconcile(user_data)
        except Exception:
            logger.exception("Document reconciliation could not run.")
            print("\nDocument synchronization check failed. Check application logs.")
            return
        if not results:
            if not quiet:
                print("\nAll active documents are processed and synchronized.")
            return
        print("\nDocument synchronization:")
        for document_id, action, outcome in results:
            print(f"  Document {document_id}: {action} - {outcome}")
