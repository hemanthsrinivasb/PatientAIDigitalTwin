# AI Patient Digital Twin Platform

**Python CLI | SQLAlchemy 2.x | SQLite | Document ETL | ChromaDB | Patient-authorized retrieval**

> Project handoff and implementation status, updated December 2026. This README reflects the implementation described and tested during development conversations. It is not a substitute for running the tests against the current checkout.

## Databases from before December 2026 (do this first)

The schema went from 54 to 30 tables, and there is no upgrade script. If your `healthcare.db`
is older, close the application, rename or delete the file and run `python main.py` to create a
new one. Accounts and records in the old file are not carried over. `python seed_data.py` adds
the test logins.

## Consent, appointments and patient tools

- A doctor sees a patient only with an accepted appointment **and** that patient's consent
  for that doctor. Booking with YES grants it; the patient can revoke it under Consents.
- Patient menu: cancel / reschedule (under Appointments), Notifications, Who Accessed My
  Records, Medications & Follow-ups, Export Health Summary (PDF, saved in
  `data/exports/`).
- Doctor menu: Notifications, and My Availability (working days, hours and leave), and a
  Pre-visit Brief under Appointments. Prescribing warns about allergies and duplicate medicines.
- Patient Appointments has My Waitlist; a full day offers to join it.
- An existing 30-table database gets the new columns and `waitlist` table automatically at startup.

## Hybrid search, assistant and EHR (current)

See [IMPLEMENTATION_REPORT.md](IMPLEMENTATION_REPORT.md) for status, limitations and test results, and
[SPRINT2_REPORT.md](SPRINT2_REPORT.md) for re-ranking, grounding, evaluation and the demo
(`python -m evaluation.console_demo`).

- AI Assistant: patient menu 9, doctor menu 5 (pick an assigned patient), organization menu 5.
- Retrieval: authorized SQL records + BM25 + ChromaDB, fused with Reciprocal Rank Fusion, then re-ranked
  by a local cross-encoder. Embeddings use a local MiniLM model by default.
- OpenAI is used only if `OPENAI_API_KEY` is set in `.env` (see `.env.example`). Without it, answers list matching
  records and extraction uses rules.
- Fields extracted from documents are stored in `clinical_extractions` and shown in the EHR as unverified.

Where the older handoff text below conflicts with this section or the report, the report is current.

## Overview

The AI Patient Digital Twin Platform is a role-based healthcare console application for **PATIENT**, **DOCTOR**, and **ORGANIZATION** users. It manages healthcare records and document ingestion, prepares validated document chunks for retrieval, and links relational records with a persistent vector index.

**Current interface:** Python CLI. **Future architecture:** independently removable `menus/` console interface and separate FastAPI `api/`, both using shared UI-independent services, repositories, and ORM models. FastAPI is **not yet implemented**.

## Implemented workflow

1. Patient uploads a PDF, DOCX, or supported image into managed patient-specific storage.
2. `data_processing/processor.py` extracts text (OCR for images/scanned content when local models are available), cleans it, and creates chunks.
3. `ETLPipeline` repairs encoding (`ftfy`), normalizes Unicode and whitespace, removes duplicate chunks, and validates quality.
4. Only `VALID` chunks are persisted in `healthcare.db` using SQLAlchemy. Review-required and rejected chunks are retained in ETL output, not automatically indexed.
5. The system generates 384-dimensional semantic vectors with the local `all-MiniLM-L6-v2` model (word hashing is only the fallback).
6. ChromaDB persists embeddings and metadata; `vector_metadata` in SQLite maps vectors back to current chunk IDs.
7. Patient-authorized retrieval filters candidates against active healthcare documents, current chunks, and vector metadata in SQLite.
8. Reprocessing replaces current chunks and synchronizes vectors, removing stale entries. Soft deletion marks a document `DELETED`, records an audit event, and triggers vector cleanup.

**Pipeline:** Upload → Extract/OCR → Chunk → Sanitize → Deduplicate → Validate → SQLAlchemy/SQLite → Embed → ChromaDB → Authorized retrieval.

## Project structure (key files)

```text
AI_Patient_Digital_Twin/
├── main.py
├── database.py
├── schema.sql
├── requirements.txt
├── models/
│   ├── user.py, patient.py, doctor.py, organization.py
│   ├── healthcare_document.py
│   ├── repository_entities.py       # KnowledgeDocument, DocumentChunk, VectorMetadata
│   ├── document_entities.py         # DocumentVersion, AuditLog
│   ├── clinical_entities.py, ehr_entities.py
│   └── ...
├── repository/
│   ├── document_chunk_repository.py
│   ├── vector_repository.py
│   └── ...
├── services/
│   ├── document_service.py
│   ├── document_ingestion_service.py
│   ├── etl_service.py
│   ├── vector_sync_service.py
│   ├── ehr_service.py
│   └── ...
├── data_processing/                # Renamed from ingestion/
│   ├── processor.py, pdf_loader.py, docx_loader.py, ocr_loader.py
│   ├── cleaner.py, chunker.py, metadata_extractor.py
│   ├── chunk_loader.py, encoding_fixer.py, text_sanitizer.py
│   ├── duplicate_detector.py, chunk_validator.py
│   ├── validation_report.py, etl_pipeline.py
│   ├── extraction_schema.py, nuextract_service.py
│   └── ...
├── rag/
│   ├── embedding_service.py
│   ├── vector_store.py
│   └── retriever.py
├── menus/                          # Current console menus
├── utils/
├── tests/
├── data/
│   ├── input/                      # Samples and managed patient uploads
│   ├── processed/                  # Raw extraction/chunk output
│   └── sanitized/
│       └── knowledge_document_<id>/
│           ├── sanitized_chunks.json
│           └── validation_report.json
├── model_ocr/                      # Locally supplied OCR weights, if available
├── vector_db/                      # ChromaDB persistent storage
└── healthcare.db                   # Application SQLite database
```

Some files shown are phase-specific or planned and may not exist in every checkout. Check the repository before importing them. In particular, NuExtract model inference is blocked until approved local weights are available.

## Databases and storage

| Store | Owner | Purpose |
|---|---|---|
| `healthcare.db` | SQLAlchemy ORM | Users, patients, clinical records, documents, validated chunks, audit logs, vector references |
| `vector_db/` | ChromaDB `PersistentClient` | Embeddings, collection metadata, similarity index |
| `vector_db/chroma.sqlite3` | ChromaDB internal | ChromaDB persistence; do not modify with application SQL |
| `data/processed/` | Document processor | Raw extracted/chunked JSON for traceability |
| `data/sanitized/knowledge_document_<id>/` | ETL | Validated chunks and per-document validation report |

`knowledge_documents.file_path` uses stable references such as `healthcare-document://<document_id>`. `vector_metadata.vector_store_reference` uses identifiers such as `chunk_<chunk_id>`. The patient-facing document ID and knowledge document ID are **not interchangeable**.

## Document lifecycle

### Upload and reprocess

- Verify authenticated patient ownership and active document status.
- Extract and chunk the document; sanitize and validate **before** relational persistence.
- `DocumentChunkRepository.save_validated_document()` replaces chunks in a SQLAlchemy transaction, captures obsolete vector references, and returns source-to-stored chunk mapping.
- `VectorSyncService.sync_document()` generates embeddings, upserts ChromaDB records, writes vector metadata, removes stale vectors, and verifies consistency.
- SQLite and ChromaDB cannot share a transaction. If vector synchronization fails, SQLite remains the source of truth and synchronization must be retried.

### Delete

- Default deletion is **soft deletion** (`healthcare_documents.status = DELETED`) with `audit_logs` entry.
- Vector cleanup removes the document's ChromaDB vectors and related `vector_metadata`.
- Historical SQLite chunks and the original managed document are preserved by default; permanent removal requires separately authorized cleanup.
- Document-specific `data/processed/patient_<id>/document_<id>/` and `data/sanitized/knowledge_document_<id>/` folders can be removed by the **optional generated-artifact cleanup method**. Verify that this method is wired into `delete_document()` before claiming automatic folder removal is active. Do not delete shared sample files in `data/input/` or the entire `vector_db/` folder.
- Authorized retrieval must reject deleted documents even when ChromaDB cleanup is incomplete.

## Patient Document Management menu

1. View Documents
2. Upload Document
3. View Document Details
4. View ETL Pipeline Status
5. View Extracted Chunks
6. Reprocess Document
7. Update Document
8. Delete Document
9. Back

ETL status displays ingestion status, stored chunks, valid/review/rejected counts, duplicates removed, and locations of sanitized JSON and validation report.

## Local setup (Windows CMD)

From the project root:

```cmd
venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python main.py
```

The requirements should include project dependencies as applicable: `SQLAlchemy`, `PyMuPDF`, `python-docx`, `easyocr`, `Pillow`, `nltk`, `ftfy`, `numpy`, `scikit-learn`, `chromadb`, and `pytest`. Check installed package compatibility with your Python version (development used Python 3.14.5). EasyOCR requires approved local model weights for offline execution.

Do **not** run `Base.metadata.create_all()` or schema migrations against an existing production database without a reviewed migration and backup. `database.py` uses a SQLAlchemy engine, `SessionLocal`/`get_session()`, and enables SQLite foreign keys.

## Verification

Run automated tests from the project root:

```cmd
python -m pytest tests/test_etl_pipeline.py -v
python -m pytest tests/test_automated_ingestion.py -v
```

Run vector synchronization verification using **actual test IDs**:

```cmd
python -c "from services.vector_sync_service import VectorSyncService; print(VectorSyncService.verify_sync(patient_id=1,document_id=5,knowledge_doc_id=4))"
```

Expected consistency indicators: `synchronized: True`, no missing/stale vector IDs, and matching counts for SQLite chunks, ChromaDB vectors, and SQLAlchemy vector metadata. Replace example IDs before running.

Manual synthetic-data acceptance flow:

1. Upload a disposable PDF/DOCX through `python main.py`.
2. Confirm ingestion, ETL, SQLite chunk persistence, and vector synchronization.
3. View ETL Pipeline Status; inspect the two JSON outputs under `data/sanitized/knowledge_document_<id>/`.
4. Reprocess the document and verify no stale vectors or duplicate current chunks remain.
5. Test patient-authorized retrieval; confirm active, owned SQLite chunks are returned.
6. Soft-delete the disposable document; verify it disappears from active documents and its vectors are excluded/removed.
7. If generated-file cleanup is enabled, confirm only its document-specific processed/sanitized directories are removed.

**Reported verification:** The user confirmed successful manual upload, reprocessing, vector synchronization, retrieval, and deletion checks. Automated test code was provided, but no final vector integration test-suite result was shared. Do not equate implemented code with production readiness.

## Security and operational notes

- Use synthetic records for demonstrations; never commit patient PHI, database files, OCR weights, generated outputs, or vector stores.
- ChromaDB metadata filters are **not authorization**. Retrieval verifies patient ownership, active document status, current chunk text, and vector metadata against SQLite.
- The embedding model is general-purpose, not medical; `HashingVectorizer` is only the fallback. NuExtract 1.5-tiny integration is deferred until approved weights are accessible; structured clinical extraction and EHR auto-population are not confirmed complete.
- OCR output may contain clinically significant recognition errors. ETL `VALID` means technical quality checks passed, not clinical correctness.
- File operations and ChromaDB operations are not atomic with SQLite. Build durable retry/reconciliation handling before production use.
- Soft deletion is not physical erasure; retention, audit, consent, access controls, and cleanup policy require review.
- Avoid using `seed_data.py` cleanup against real data; broad deletion and foreign-key toggling are unsafe.

Suggested `.gitignore` entries:

```gitignore
healthcare.db
vector_db/
model_ocr/
model_nuextract/
data/processed/
data/sanitized/
data/input/patient_*/
__pycache__/
.pytest_cache/
venv/
```

Keep synthetic sample inputs under `data/input/` if desired. If any sensitive files were previously committed, `.gitignore` alone does not remove them from Git history.

## Roadmap

**Current focus:** stabilize and test the full document/vector lifecycle, including retriever authorization, deletion cleanup, vector reconciliation, and automated integration tests.

**Next:** NuExtract clinical key-value extraction with source verification, structured clinical persistence, and Unified EHR display of clearly marked unverified data.

**Later:** refactor all `input()`/`print()` presentation into removable `menus/`; keep services UI-independent and repositories session-injectable; add an independent FastAPI `api/` with Pydantic schemas. Both interfaces should share one backend. FastAPI is **future work**, not part of the current CLI deliverable.

## Handoff guidance

Work incrementally, **one existing file at a time**. Review the current file before proposing edits. Do not recreate completed `VectorSyncService`, `DocumentChunkRepository`, `VectorRepository`, `VectorStore`, or `EmbeddingService`. Preserve existing schema and patient records. Supply complete file replacements when requested and Windows CMD commands for verification. Clearly distinguish code supplied, local test results, and features still pending.
