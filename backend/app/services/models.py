"""
Loads the OCR, embedding and re-ranking libraries once. They take a while and
must not be imported by two threads at the same time.
"""
import logging
import threading
import time

logger = logging.getLogger(__name__)
_lock = threading.Lock()
_ready = False


def prepare():
    global _ready
    if _ready:
        return
    with _lock:
        if _ready:
            return
        started = time.perf_counter()
        import rag.assistant  # noqa: F401
        import services.document_ingestion_service  # noqa: F401
        import services.document_service  # noqa: F401
        from rag.embedding_service import EmbeddingService
        from rag.reranker import CrossEncoderReranker
        from utils import config
        EmbeddingService.ensure_ready()
        if config.RERANK_ENABLED:
            try:
                CrossEncoderReranker.rerank("warm up", [
                    {"id": "0", "type": "patient", "title": "Warm up", "text": "warm up"}])
            except Exception as error:  # search works without it and says so
                logger.warning("Re-ranking model unavailable (%s).", type(error).__name__)
        _ready = True
        logger.info("Models ready in %.0f s.", time.perf_counter() - started)


def ready():
    return _ready
