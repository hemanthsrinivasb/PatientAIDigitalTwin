"""
Embedding Service.

AI Patient Digital Twin Platform

Responsibilities:
- Generate document chunk embeddings
- Generate query embeddings
- Support batch processing

Backends (config.EMBEDDING_BACKEND):
- local:   a sentence-transformers model on this machine (default)
- hashing: word hashing, lexical only; also the fallback when the chosen
           backend cannot be used
"""

import logging

import numpy as np

from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.preprocessing import normalize

from rag import local_models
from utils import config


logger = logging.getLogger(__name__)

HASHING_MODEL_NAME = "hashing-vectorizer-v1"
LOCAL_PREFIX = "local:"


def _configured_backend():
    """(model name, dimension) for the configured backend."""
    if config.EMBEDDING_BACKEND == "local":
        return LOCAL_PREFIX + config.EMBEDDING_MODEL, 384
    return HASHING_MODEL_NAME, 1024


class EmbeddingService:

    # Vectors from different models are kept in separate collections
    # (see VectorStore.collection_name).
    MODEL_NAME, EMBEDDING_DIMENSION = _configured_backend()

    # Set when the local model could not be loaded.
    fallback_warning = None

    _vectorizer = None
    _local_model = None

    @classmethod
    def ensure_ready(cls):
        """
        Load the local model once. If it cannot be loaded, switch to word
        hashing so search keeps working, and keep a warning to show.
        """
        if not cls.MODEL_NAME.startswith(LOCAL_PREFIX) or cls._local_model:
            return
        try:
            model = local_models.load(
                "embedding", cls.MODEL_NAME[len(LOCAL_PREFIX):])
            cls.EMBEDDING_DIMENSION = len(
                model.encode("dimension", show_progress_bar=False))
            cls._local_model = model
        except Exception as error:
            logger.warning(
                "Local embedding model unavailable (%s).", type(error).__name__)
            cls.MODEL_NAME, cls.EMBEDDING_DIMENSION = HASHING_MODEL_NAME, 1024
            cls.fallback_warning = (
                "The local embedding model could not be loaded; vector search "
                "is matching words only.")

    @classmethod
    def get_vectorizer(cls):

        if cls._vectorizer is None:

            cls._vectorizer = HashingVectorizer(
                n_features=cls.EMBEDDING_DIMENSION,
                alternate_sign=False,
                norm=None,
                lowercase=True,
                ngram_range=(1, 2)
            )

        return cls._vectorizer

    @staticmethod
    def validate_text(text):

        if not isinstance(text, str):
            raise TypeError(
                "Embedding input must be a string."
            )

        if not text.strip():
            raise ValueError(
                "Embedding input cannot be empty."
            )

        return text.strip()

    @classmethod
    def generate_embeddings(cls, texts):
        """
        Generate embeddings for multiple texts.

        Returns:
            List of 1024-dimensional vectors.
        """

        if not isinstance(texts, list):
            raise TypeError(
                "Texts must be provided as a list."
            )

        if not texts:
            return []

        validated_texts = [
            cls.validate_text(text)
            for text in texts
        ]

        cls.ensure_ready()

        if cls._local_model and cls.MODEL_NAME.startswith(LOCAL_PREFIX):
            return cls._local_model.encode(
                validated_texts,
                batch_size=config.RERANK_BATCH_SIZE,
                normalize_embeddings=True,
                show_progress_bar=False
            ).astype(np.float32).tolist()

        vectorizer = cls.get_vectorizer()

        matrix = vectorizer.transform(
            validated_texts
        )

        matrix = normalize(
            matrix,
            norm="l2",
            axis=1
        )

        return matrix.toarray().astype(
            np.float32
        ).tolist()

    @classmethod
    def is_semantic(cls):
        cls.ensure_ready()
        return cls.MODEL_NAME != HASHING_MODEL_NAME

    @classmethod
    def generate_embedding(cls, text):
        """
        Generate one embedding.
        """

        cls.validate_text(text)

        return cls.generate_embeddings(
            [text]
        )[0]

    @classmethod
    def embed_chunks(cls, chunks):
        """
        Generate embeddings for validated chunks.

        Preserves original chunk metadata.
        """

        if not isinstance(chunks, list):
            raise TypeError(
                "Chunks must be a list."
            )

        if not chunks:
            return []

        for chunk in chunks:

            if not isinstance(chunk, dict):
                raise TypeError(
                    "Each chunk must be a dictionary."
                )

            if chunk.get("validation_status") != "VALID":
                raise ValueError(
                    "Only validated chunks can be embedded."
                )

        texts = [
            cls.validate_text(
                chunk.get("chunk_text")
            )
            for chunk in chunks
        ]

        embeddings = cls.generate_embeddings(
            texts
        )

        results = []

        for chunk, embedding in zip(
            chunks,
            embeddings
        ):

            results.append({
                "chunk_id": chunk.get("chunk_id"),
                "knowledge_doc_id": chunk.get(
                    "knowledge_doc_id"
                ),
                "chunk_index": chunk.get(
                    "chunk_index"
                ),
                "chunk_text": chunk["chunk_text"],
                "embedding": embedding,
                "embedding_model": cls.MODEL_NAME,
                "embedding_dimension": (
                    cls.EMBEDDING_DIMENSION
                )
            })

        return results


def main():

    print("\n" + "=" * 60)
    print("EMBEDDING SERVICE TEST")
    print("=" * 60)

    chunks = [
        {
            "chunk_id": 101,
            "knowledge_doc_id": 1,
            "chunk_index": 0,
            "chunk_text": (
                "Patient has hypertension."
            ),
            "validation_status": "VALID"
        },
        {
            "chunk_id": 102,
            "knowledge_doc_id": 1,
            "chunk_index": 1,
            "chunk_text": (
                "Blood pressure is 120/80 mmHg."
            ),
            "validation_status": "VALID"
        }
    ]

    results = EmbeddingService.embed_chunks(
        chunks
    )

    for result in results:

        print(
            "\nChunk ID:",
            result["chunk_id"]
        )

        print(
            "Embedding Dimension:",
            len(result["embedding"])
        )

        print(
            "Embedding Preview:",
            result["embedding"][:10]
        )

    print("\nEmbedding generation successful.")


if __name__ == "__main__":
    main()