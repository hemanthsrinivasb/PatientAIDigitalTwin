"""Patient document management and processing orchestration."""
import json
import logging
import mimetypes
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy.exc import SQLAlchemyError

from data_processing.processor import DocumentProcessor
from repository.document_repository import DocumentRepository
from repository.document_chunk_repository import DocumentChunkRepository
from services.document_ingestion_service import DocumentIngestionService
from services.vector_sync_service import VectorSyncService
from rag.vector_store import VectorStore
from services.timeline_service import TimelineService
from utils import config

logger = logging.getLogger(__name__)


class DocumentService:
    PROJECT_ROOT = Path(__file__).resolve().parent.parent
    DOCUMENT_ROOT = (config.DATA_ROOT / 'input').resolve()
    ALLOWED_EXTENSIONS = {'.pdf', '.docx', '.png', '.jpg', '.jpeg', '.tif', '.tiff', '.bmp'}
    MAX_FILE_SIZE = 25 * 1024 * 1024

    @staticmethod
    def get_patient_id(user_data):
        return DocumentIngestionService.get_patient_id(user_data)

    @staticmethod
    def validate_file(file_path):
        path = Path(file_path).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError('Selected document does not exist.')
        if path.suffix.lower() not in DocumentService.ALLOWED_EXTENSIONS:
            raise ValueError('Unsupported document format. Allowed: PDF, DOCX, PNG, JPG, TIFF, BMP.')
        file_size = path.stat().st_size
        if file_size == 0:
            raise ValueError('Cannot upload an empty document.')
        if file_size > DocumentService.MAX_FILE_SIZE:
            raise ValueError('Document exceeds the 25 MB limit.')
        return path

    @staticmethod
    def find_duplicate(source_path, patient_id):
        """Document ID of an active upload with identical content, or None."""
        digest = DocumentProcessor.generate_document_hash(source_path)
        for row in DocumentRepository.get_active_file_paths(patient_id):
            existing = Path(row.file_path or '')
            if not existing.is_absolute():
                existing = DocumentService.PROJECT_ROOT / existing
            if existing.is_file() and DocumentProcessor.generate_document_hash(existing) == digest:
                return row.document_id
        return None

    @staticmethod
    def store_document(source_path, patient_id):
        source = DocumentService.validate_file(source_path)
        patient_directory = DocumentService.DOCUMENT_ROOT / f'patient_{patient_id}'
        patient_directory.mkdir(parents=True, exist_ok=True)
        destination = patient_directory / f'{uuid.uuid4().hex}{source.suffix.lower()}'
        shutil.copy2(source, destination)
        return destination

    @staticmethod
    def documents_menu(user_data):
        try:
            DocumentService.get_patient_id(user_data)
        except PermissionError:
            print('\nAccess denied.')
            return
        actions = {
            '1': DocumentService.view_documents,
            '2': DocumentService.add_document,
            '3': DocumentService.view_document_details,
            '4': DocumentService.view_etl_pipeline_status,
            '5': DocumentService.view_extracted_chunks,
            '6': DocumentService.reprocess_document,
            '7': DocumentService.update_document,
            '8': DocumentService.delete_document,
        }
        while True:
            print('\n' + '=' * 70)
            print('DOCUMENT MANAGEMENT')
            print('=' * 70)
            for item in ('1. View Documents', '2. Upload Document', '3. View Document Details',
                         '4. View ETL Pipeline Status', '5. View Extracted Chunks',
                         '6. Reprocess Document', '7. Update Document', '8. Delete Document', '9. Back'):
                print(item)
            print('=' * 70)
            choice = input('\nEnter your choice: ').strip()
            if choice == '9':
                return
            if choice in actions:
                actions[choice](user_data)
            else:
                print('\nInvalid choice. Select 1 to 9.')

    @staticmethod
    def get_valid_document_id():
        while True:
            value = input('\nEnter Document ID: ').strip()
            if value.isdigit() and int(value) > 0:
                return int(value)
            print('\nInvalid Document ID.')

    @staticmethod
    def choose_document_type():
        document_map = {'1': 'PRESCRIPTION', '2': 'LAB_REPORT', '3': 'DIAGNOSTIC_REPORT',
                        '4': 'DISCHARGE_SUMMARY', '5': 'INSURANCE', '6': 'OTHER'}
        while True:
            print('\nDocument Types')
            print('-' * 40)
            for key, value in document_map.items():
                print(f'{key}. {value}')
            choice = input('\nSelect Document Type: ').strip()
            if choice in document_map:
                return document_map[choice]
            print('\nInvalid document type.')

    @staticmethod
    def view_documents(user_data):
        try:
            patient_id = DocumentService.get_patient_id(user_data)
            rows = DocumentRepository.get_active_documents(patient_id)
            if not rows:
                print('\nNo active documents found.')
                return
            print('\n' + '=' * 80)
            print('MY DOCUMENTS')
            print('=' * 80)
            for row in rows:
                print(f'\nDocument ID : {row.document_id}')
                print(f'Type : {row.document_type}')
                print(f'File Name : {row.file_name}')
                print(f'Status : {row.status}')
                print(f'Uploaded At : {row.uploaded_at}')
                print('-' * 80)
        except PermissionError:
            print('\nAccess denied.')
        except SQLAlchemyError:
            logger.exception('Unable to list documents.')
            print('\nUnable to retrieve documents.')

    @staticmethod
    def view_etl_pipeline_status(user_data):
        document_id = DocumentService.get_valid_document_id()
        width = 70
        def section(title):
            print(f'\n {title}\n' + '-' * width)
        def field(label, value):
            print(f' {label:<23}: {value}')
        try:
            status = DocumentIngestionService.get_ingestion_status(user_data, document_id)
            knowledge_id = status['knowledge_doc_id']
            print('\n' + '=' * width)
            print('ETL PIPELINE STATUS'.center(width))
            print('=' * width)
            section('DOCUMENT INFORMATION')
            field('Document ID', document_id)
            field('Document Name', status['document_name'])
            field('Knowledge Document ID', knowledge_id or 'N/A')
            section('PROCESSING STATUS')
            field('Ingestion Status', status['status'])
            field('Stored Chunks', status['chunk_count'])
            if knowledge_id is None:
                field('ETL Status', 'NOT_PROCESSED')
                print('=' * width)
                return
            output_dir = config.DATA_ROOT / 'sanitized' / f'knowledge_document_{knowledge_id}'
            sanitized_path = output_dir / 'sanitized_chunks.json'
            report_path = output_dir / 'validation_report.json'
            if not sanitized_path.is_file() or not report_path.is_file():
                field('ETL Status', 'OUTPUT_MISSING')
                print('=' * width)
                return
            with sanitized_path.open('r', encoding='utf-8') as f:
                sanitized = json.load(f)
            with report_path.open('r', encoding='utf-8') as f:
                report = json.load(f)
            if (sanitized.get('knowledge_doc_id') != knowledge_id or
                    report.get('document', {}).get('knowledge_doc_id') != knowledge_id):
                field('ETL Status', 'INCONSISTENT')
                print('=' * width)
                return
            summary = report.get('summary', {})
            etl_status = report.get('processing_status', 'UNKNOWN')
            field('ETL Status', etl_status)
            section('CHUNK VALIDATION SUMMARY')
            for label, key in [('Input Chunks', 'total_input_chunks'), ('Valid Chunks', 'valid_chunks'),
                               ('Review Required', 'review_required_chunks'), ('Rejected Chunks', 'rejected_chunks'),
                               ('Duplicates Removed', 'duplicate_chunks')]:
                field(label, summary.get(key, 0))
            field('Validation Rate', f"{summary.get('valid_percentage', 0)}%")
            section('OUTPUT FILES')
            field('Sanitized JSON', sanitized_path.name)
            field('Validation Report', report_path.name)
            print('\n Output Directory:')
            print(f" {output_dir.as_posix()}/")
            print('\n' + '=' * width)
            message = ('ETL PIPELINE COMPLETED SUCCESSFULLY' if etl_status == 'COMPLETED'
                       else 'ETL COMPLETED WITH WARNINGS' if etl_status == 'COMPLETED_WITH_WARNINGS'
                       else f'ETL STATUS: {etl_status}')
            print(message.center(width))
            print('=' * width)
        except (PermissionError, ValueError) as error:
            print(f'\nUnable to retrieve ETL status: {error}')
        except (OSError, json.JSONDecodeError, TypeError):
            logger.exception('ETL status retrieval failed.')
            print('\nUnable to read ETL status files.')

    @staticmethod
    def add_document(user_data):
        stored_path = None
        document_id = None
        try:
            patient_id = DocumentService.get_patient_id(user_data)
            print('\n' + '=' * 60)
            print('UPLOAD DOCUMENT')
            print('=' * 60)
            document_type = DocumentService.choose_document_type()
            while True:
                file_path = input('\nEnter File Path: ').strip().strip("\"'")
                try:
                    source = DocumentService.validate_file(file_path)
                    break
                except (ValueError, FileNotFoundError) as ex:
                    print(f'\n{ex}')
            duplicate_id = DocumentService.find_duplicate(source, patient_id)
            if duplicate_id is not None:
                print(f'\nThis file is already uploaded as Document ID {duplicate_id}.')
                print('Use Reprocess Document to process it again.')
                return
            stored_path = DocumentService.store_document(source, patient_id)
            file_name = source.name
            mime_type = mimetypes.guess_type(source.name)[0] or 'application/octet-stream'
            file_size = stored_path.stat().st_size
            uploaded_at = datetime.now(timezone.utc).replace(tzinfo=None)
            document_id = DocumentRepository.create_document(
                patient_id, user_data['user_id'], document_type, file_name,
                stored_path, mime_type, file_size, uploaded_at)
            print('\nDocument uploaded successfully.')
            print(f'Document ID : {document_id}')
            print(f'File Name : {file_name}')
            print(f'File Size : {file_size} bytes')
        except (ValueError, FileNotFoundError, PermissionError) as ex:
            print(f'\nUpload failed: {ex}')
            return
        except (SQLAlchemyError, OSError):
            logger.exception('Document upload failed.')
            print('\nDocument upload failed.')
            return
        finally:
            if stored_path is not None and document_id is None:
                stored_path.unlink(missing_ok=True)
        print('\nStarting automated document ingestion...')
        try:
            result = DocumentIngestionService.process_document(user_data=user_data, document_id=document_id)
            DocumentIngestionService.display_processing_result(result)
            if result['output_status'] == 'SAVED':
                print('\nDocument ingestion and ETL completed successfully.')
            else:
                print('\nValidated chunks were stored, but ETL output files were not saved successfully.')
        except Exception:
            logger.exception('Automated document ingestion failed.')
            print('\nDocument uploaded, but automated processing failed.')
            print('Use Reprocess Document to retry.')
        try:
            TimelineService.add_document_event(patient_id=patient_id, document_id=document_id,
                                               uploaded_date=uploaded_at)
        except Exception:
            logger.exception('Document timeline event failed.')

    @staticmethod
    def view_document_details(user_data):
        try:
            DocumentService.view_documents(user_data)
            document_id = DocumentService.get_valid_document_id()
            document = DocumentIngestionService.get_authorized_document(user_data, document_id)
            print('\n' + '=' * 70)
            print('DOCUMENT DETAILS')
            print('=' * 70)
            for label, key in [('Document ID', 'document_id'), ('Type', 'document_type'),
                               ('File Name', 'file_name'), ('File Path', 'file_path'),
                               ('MIME Type', 'mime_type'), ('File Size', 'file_size'),
                               ('Status', 'status'), ('Uploaded At', 'uploaded_at')]:
                print(f'{label} : {document[key]}')
            versions = DocumentRepository.get_document_versions(document_id, document['patient_id'])
            print('\nDOCUMENT VERSIONS')
            print('-' * 70)
            if not versions:
                print('No versions recorded.')
            else:
                for version in versions:
                    print(f'Version {version.version_number} | {version.modified_at}')
        except (ValueError, PermissionError) as ex:
            print(f'\n{ex}')
        except SQLAlchemyError:
            logger.exception('Unable to retrieve document details.')
            print('\nUnable to retrieve document details.')

    @staticmethod
    def view_data_processing_status(user_data):
        document_id = DocumentService.get_valid_document_id()
        try:
            result = DocumentIngestionService.get_data_processing_status(user_data, document_id)
            print('\n' + '=' * 60)
            print('DOCUMENT data_processing STATUS')
            print('=' * 60)
            for label, key in [('Document ID', 'document_id'), ('Document', 'document_name'),
                               ('Status', 'status'), ('Knowledge ID', 'knowledge_doc_id'),
                               ('Chunk Count', 'chunk_count')]:
                print(f'{label} : {result[key]}')
        except (ValueError, PermissionError) as ex:
            print(f'\n{ex}')
        except SQLAlchemyError:
            logger.exception('data_processing status lookup failed.')
            print('\nUnable to retrieve data_processing status.')

    @staticmethod
    def view_extracted_chunks(user_data):
        document_id = DocumentService.get_valid_document_id()
        try:
            chunks = DocumentIngestionService.get_document_chunks(user_data, document_id)
            if not chunks:
                print('\nNo extracted chunks found.')
                return
            print('\n' + '=' * 70)
            print('EXTRACTED DOCUMENT CHUNKS')
            print('=' * 70)
            for chunk in chunks:
                print(f"\nChunk ID : {chunk['chunk_id']}")
                print(f"Index : {chunk['chunk_index']}")
                print('-' * 70)
                print(chunk['chunk_text'])
                print('-' * 70)
        except (ValueError, PermissionError) as ex:
            print(f'\n{ex}')
        except SQLAlchemyError:
            logger.exception('Chunk retrieval failed.')
            print('\nUnable to retrieve chunks.')

    @staticmethod
    def reprocess_document(user_data):
        document_id = DocumentService.get_valid_document_id()
        print('\nReprocessing document...')
        try:
            result = DocumentIngestionService.reprocess_document(user_data=user_data, document_id=document_id)
            DocumentIngestionService.display_processing_result(result)
            if result['output_status'] != 'SAVED':
                print('\nReprocessing stored the validated chunks, but output finalization failed.')
        except (ValueError, FileNotFoundError, PermissionError) as error:
            print(f'\nReprocessing failed: {error}')
        except Exception:
            logger.exception('Document reprocessing failed.')
            print('\nDocument reprocessing failed.')

    @staticmethod
    def create_document_version(document_id, file_path):
        return DocumentRepository.create_document_version(document_id, file_path)

    @staticmethod
    def update_document(user_data):
        stored_path = None
        metadata_updated = False
        try:
            document_id = DocumentService.get_valid_document_id()
            document = DocumentIngestionService.get_authorized_document(user_data, document_id)
            while True:
                file_path = input('\nNew Document File Path: ').strip().strip("\"'")
                try:
                    source = DocumentService.validate_file(file_path)
                    break
                except (ValueError, FileNotFoundError) as ex:
                    print(f'\n{ex}')
            stored_path = DocumentService.store_document(source, document['patient_id'])
            mime_type = mimetypes.guess_type(source.name)[0] or 'application/octet-stream'
            file_size = stored_path.stat().st_size
            next_version = DocumentRepository.update_document(
                document_id=document_id, patient_id=document['patient_id'],
                file_name=source.name, file_path=stored_path,
                mime_type=mime_type, file_size=file_size)
            metadata_updated = True
            print('\nDocument updated successfully.')
            print(f'Version recorded: {next_version}')
        except (ValueError, FileNotFoundError, PermissionError) as ex:
            print(f'\nUpdate failed: {ex}')
            return
        except (SQLAlchemyError, OSError):
            logger.exception('Document update failed.')
            print('\nDocument update failed.')
            return
        finally:
            if stored_path is not None and not metadata_updated:
                stored_path.unlink(missing_ok=True)
        print('\nProcessing updated document...')
        try:
            DocumentIngestionService.purge_derived_data(document['patient_id'], document_id)
            result = DocumentIngestionService.reprocess_document(user_data=user_data, document_id=document_id)
            DocumentIngestionService.display_processing_result(result)
            if result['output_status'] == 'SAVED':
                print('\nDocument updated and processed successfully.')
            else:
                print('\nDocument updated and validated chunks stored, but output files could not be finalized.')
        except Exception:
            logger.exception('Updated document processing failed.')
            print('\nDocument updated, but automated processing failed.')
            print('Use Reprocess Document to retry.')

    @staticmethod
    def delete_document(user_data):
        width = 70
        print('\n' + '=' * width)
        print('DELETE DOCUMENT'.center(width))
        print('=' * width)
        try:
            patient_id = DocumentService.get_patient_id(user_data)
            DocumentService.view_documents(user_data)
            document_id = DocumentService.get_valid_document_id()
            document = DocumentIngestionService.get_authorized_document(user_data, document_id)
            if document['status'] != 'ACTIVE':
                print('\nDocument is not active or has already been deleted.')
                return
            knowledge_doc_id = DocumentChunkRepository.get_knowledge_id_by_document_id(document_id)
            print('\n' + '-' * width)
            print('SELECTED DOCUMENT')
            print('-' * width)
            print(f' Document ID : {document_id}')
            print(f" File Name : {document['file_name']}")
            print(f" Type : {document['document_type']}")
            print(f" Status : {document['status']}")
            print(f" Knowledge ID : {knowledge_doc_id or 'N/A'}")
            while True:
                confirmation = input('\nAre you sure you want to delete this document? (YES/NO): ').strip().upper()
                if confirmation in ('YES', 'NO'):
                    break
                print('\nInvalid choice. Enter YES or NO.')
            if confirmation == 'NO':
                print('\nDocument deletion cancelled.')
                return
            DocumentRepository.soft_delete_document(document_id, patient_id, user_data['user_id'])
            print('\nDocument soft-deleted successfully.')
            print('\nStarting vector cleanup...')
            try:
                VectorStore.forget_patient_records(patient_id)
                if knowledge_doc_id is not None:
                    cleanup_result = VectorSyncService.delete_document_vectors(
                        patient_id=patient_id, document_id=document_id,
                        knowledge_doc_id=knowledge_doc_id)
                else:
                    vectors_deleted = VectorStore.delete_document_vectors(
                        document_id=document_id, patient_id=patient_id)
                    cleanup_result = {'vectors_deleted': vectors_deleted,
                                      'metadata_deleted': 0, 'success': True}
                print('\n' + '-' * width)
                print('VECTOR CLEANUP RESULT')
                print('-' * width)
                print(f" Vectors Deleted : {cleanup_result['vectors_deleted']}")
                print(f" Metadata Deleted : {cleanup_result['metadata_deleted']}")
                print(' Cleanup Status : COMPLETED')
            except Exception:
                logger.exception('Vector cleanup failed for deleted document %s', document_id)
                print('\nDocument was deleted successfully, but vector cleanup is incomplete.')
                print('The document is excluded from authorized retrieval.')
                print('Vector cleanup must be retried.')
                return
            print('\nCleaning generated document files...')
            file_cleanup = DocumentService.cleanup_generated_document_files(
                patient_id=patient_id, document_id=document_id,
                knowledge_doc_id=knowledge_doc_id)
            print('\nFILE CLEANUP RESULT')
            print('-' * 70)
            print('Directories Deleted :', len(file_cleanup['deleted_directories']))
            print('Directories Missing :', len(file_cleanup['missing_directories']))
            print('Cleanup Failures :', len(file_cleanup['failed_directories']))
            if file_cleanup['failed_directories']:
                print('\nSome generated files could not be removed. Cleanup can be retried.')
            else:
                print('\nGenerated document files cleaned successfully.')
            print('\n' + '=' * width)
            print('DOCUMENT DELETED SUCCESSFULLY'.center(width))
            print('=' * width)
            print('\nThe document has been removed from your active document list.')
            print('Its embeddings have been removed from ChromaDB.')
            print('Original document records and audit history are preserved.')
        except (PermissionError, ValueError) as error:
            print(f'\nDocument deletion failed: {error}')
        except SQLAlchemyError:
            logger.exception('Document soft deletion failed.')
            print('\nUnable to delete document.')

    @staticmethod
    def cleanup_generated_document_files(patient_id, document_id, knowledge_doc_id=None):
        for value in (patient_id, document_id):
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError('Patient and document IDs must be positive integers.')
        if knowledge_doc_id is not None:
            if isinstance(knowledge_doc_id, bool) or not isinstance(knowledge_doc_id, int) or knowledge_doc_id <= 0:
                raise ValueError('Invalid knowledge document ID.')
        processed_root = (config.DATA_ROOT / 'processed').resolve()
        sanitized_root = (config.DATA_ROOT / 'sanitized').resolve()
        cleanup_paths = [processed_root / f'patient_{patient_id}' / f'document_{document_id}']
        if knowledge_doc_id is not None:
            cleanup_paths.append(sanitized_root / f'knowledge_document_{knowledge_doc_id}')
        results = {'deleted_directories': [], 'missing_directories': [], 'failed_directories': []}
        for path in cleanup_paths:
            path = path.absolute()
            allowed_root = sanitized_root if path.parent == sanitized_root else processed_root
            if not path.is_relative_to(allowed_root):
                raise PermissionError('Cleanup path is outside managed storage.')
            if not path.exists():
                results['missing_directories'].append(str(path))
                continue
            if path.is_symlink() or not path.is_dir():
                results['failed_directories'].append(str(path))
                continue
            try:
                shutil.rmtree(path)
                results['deleted_directories'].append(str(path))
            except OSError:
                logger.exception('Generated file cleanup failed: %s', path)
                results['failed_directories'].append(str(path))
        return results
