"""
Cross-encoder re-ranking.

The model reads the question and one candidate together and scores how well
the candidate answers it. It is slower than comparing embeddings, so it is
applied only to the few candidates that survive rank fusion.
"""
import logging

from rag import local_models
from utils import config

logger = logging.getLogger(__name__)


class CrossEncoderReranker:

    # One model per name, loaded on first use.
    _models = {}
    # Names that failed to load, so loading is not retried on every question.
    _failed = set()

    @classmethod
    def load(cls, name):
        if name in cls._failed:
            raise RuntimeError("The re-ranking model is not available.")
        if name not in cls._models:
            try:
                cls._models[name] = local_models.load("cross-encoder", name)
            except Exception:
                cls._failed.add(name)
                raise
        return cls._models[name]

    @staticmethod
    def passage(record):
        """The text scored for a candidate: what it is, then its content."""
        heading = " - ".join(
            part for part in (record.get("title"), record.get("section")) if part)
        text = record.get("text") or ""
        return f"{heading}\n{text}" if record["type"] == "chunk" else text

    @classmethod
    def rerank(cls, query, records, top_k=None, model_name=None, batch_size=None):
        """
        Return copies of the records, best first, each with "rerank_score".
        The input is not changed. Errors are raised to the caller.
        """
        if not isinstance(query, str) or not query.strip():
            raise ValueError("A query is required.")
        if not records:
            return []

        model = cls.load(model_name or config.RERANK_MODEL)
        scores = model.predict(
            [(query.strip(), cls.passage(record)) for record in records],
            batch_size=batch_size or config.RERANK_BATCH_SIZE,
            show_progress_bar=False)

        if len(scores) != len(records):
            raise RuntimeError("The model returned an unexpected number of scores.")

        ranked = sorted(
            ({**record, "rerank_score": float(score)}
             for record, score in zip(records, scores)),
            key=lambda item: -item["rerank_score"])
        return ranked[:top_k] if top_k else ranked
