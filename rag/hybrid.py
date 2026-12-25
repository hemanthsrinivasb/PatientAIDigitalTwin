"""
Hybrid search: BM25 + ChromaDB cosine similarity, fused with
Reciprocal Rank Fusion, then re-ranked by a cross-encoder.

Both retrievers search the same authorized record set. Vector hits outside
that set are discarded, and document chunk hits are additionally verified
against SQLite.
"""
import hashlib
import logging

from database import get_session
from rag.bm25 import STOPWORDS, BM25Retriever, tokenize
from rag.embedding_service import EmbeddingService
from rag.reranker import CrossEncoderReranker
from rag.retriever import RAGRetriever
from rag.vector_store import VectorStore
from utils import config

logger = logging.getLogger(__name__)

RRF_K = 60
CANDIDATES = 20
RECORD_COLLECTION = VectorStore.RECORD_COLLECTION_NAME


def reciprocal_rank_fusion(rankings, k=RRF_K):
    """rankings: ordered ID lists. Returns [(id, score)] best first."""
    scores = {}
    for ranking in rankings:
        seen = set()
        for rank, record_id in enumerate(ranking, start=1):
            if record_id in seen:
                continue
            seen.add(record_id)
            scores[record_id] = scores.get(record_id, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))


def _scope(context):
    if context.role == "ORGANIZATION":
        return f"org:{context.organization_id}"
    return f"patient:{context.patient_id}"


class VectorRetriever:

    @staticmethod
    def sync_records(records, scope):
        """
        Bring the structured-record collection in line with SQLite for one
        scope: embed new or changed records and delete removed ones.
        """
        collection = VectorStore.open_collection(RECORD_COLLECTION)
        stored = collection.get(where={"scope": scope}, include=["metadatas"])
        stored_hashes = {
            vector_id: metadata.get("hash")
            for vector_id, metadata in zip(stored["ids"], stored["metadatas"])}

        current = {}
        for record in records:
            if record["type"] == "chunk":
                continue  # chunks are maintained by VectorSyncService
            digest = hashlib.sha256(record["text"].encode("utf-8")).hexdigest()
            current[f"{scope}|{record['id']}"] = (record, digest)

        stale = sorted(set(stored_hashes) - set(current))
        if stale:
            collection.delete(ids=stale)

        changed = [(vector_id, record, digest)
                   for vector_id, (record, digest) in current.items()
                   if stored_hashes.get(vector_id) != digest]
        if changed:
            collection.upsert(
                ids=[vector_id for vector_id, _, _ in changed],
                embeddings=EmbeddingService.generate_embeddings(
                    [record["text"] for _, record, _ in changed]),
                documents=[record["text"] for _, record, _ in changed],
                metadatas=[{"scope": scope, "record_id": record["id"], "hash": digest}
                           for _, record, digest in changed])
        return {"upserted": len(changed), "deleted": len(stale)}

    @classmethod
    def search(cls, context, query, records, limit=CANDIDATES, distances=None):
        """Return authorized record IDs ordered by cosine distance.
        distances, if given, is filled with record ID -> cosine distance."""
        scope = _scope(context)
        allowed = {record["id"] for record in records}
        # Runs even when nothing will match, so deletions are propagated.
        cls.sync_records(records, scope)
        if not records:
            return []

        if not EmbeddingService.is_semantic():
            # Word overlap on "what is my" is noise for a lexical vector.
            query = " ".join(w for w in query.split()
                             if w.lower().strip("?.,!") not in STOPWORDS)
            if not query:
                return []

        embedding = EmbeddingService.generate_embedding(query)
        if not any(embedding):
            return []

        hits = []  # (distance, record_id)
        collection = VectorStore.open_collection(RECORD_COLLECTION)
        result = collection.query(
            query_embeddings=[embedding], n_results=limit,
            where={"scope": scope}, include=["metadatas", "distances"])
        for metadata, distance in zip(result["metadatas"][0], result["distances"][0]):
            hits.append((distance, metadata["record_id"]))

        if context.patient_id is not None:
            with get_session() as session:
                for match in VectorStore.search_vectors(
                        query_embedding=embedding,
                        patient_id=context.patient_id, limit=limit):
                    verified = RAGRetriever.verify_result(
                        session=session, match=match, patient_id=context.patient_id)
                    if verified:
                        hits.append((verified["distance"], f"chunk:{verified['chunk_id']}"))

        if not EmbeddingService.is_semantic():
            # Hash-bucket collisions give unrelated text a small similarity,
            # so a lexical hit must really share a word with the query.
            terms = set(tokenize(query))
            allowed = {
                r["id"] for r in records
                if terms.intersection(tokenize(f"{r['title']} {r['text']}"))}

        hits.sort()
        ordered = [(d, record_id) for d, record_id in hits if record_id in allowed][:limit]
        if distances is not None:
            for d, record_id in ordered:
                distances.setdefault(record_id, d)
        return [record_id for _, record_id in ordered]


class HybridSearch:

    @staticmethod
    def search(context, query, records, limit=None):
        """
        Returns {"results": [record + score, bm25_rank, vector_rank,
                             rrf_rank, rerank_score],
                 "stages": {...what each step returned, as record IDs},
                 "warnings": [...]}.
        context must come from AccessControl and records from
        KnowledgeRepository.records_for(context).
        """
        query = RAGRetriever.validate_query(query)
        limit = limit or config.RERANK_TOP_K
        warnings = []

        keyword = BM25Retriever.search(query, records, CANDIDATES)
        distances = {}
        try:
            vector = VectorRetriever.search(context, query, records, CANDIDATES, distances)
        except Exception as error:
            logger.exception("Vector search failed.")
            warnings.append(
                f"Vector search unavailable ({type(error).__name__}); "
                "keyword results only.")
            vector = []
        if EmbeddingService.fallback_warning:
            warnings.append(EmbeddingService.fallback_warning)

        by_id = {record["id"]: record for record in records}
        fused = reciprocal_rank_fusion([keyword, vector])
        candidates = [
            {
                **by_id[record_id],
                "score": score,
                "rrf_rank": rank,
                "bm25_rank": keyword.index(record_id) + 1 if record_id in keyword else None,
                "vector_rank": vector.index(record_id) + 1 if record_id in vector else None,
                "vector_distance": distances.get(record_id),
                "rerank_score": None,
            }
            for rank, (record_id, score) in enumerate(
                fused[:config.RERANK_CANDIDATES], start=1)
        ]

        results, reranked, status = candidates[:limit], [], "DISABLED"
        if config.RERANK_ENABLED and candidates:
            try:
                ranked = CrossEncoderReranker.rerank(query, candidates)
            except Exception as error:
                logger.warning("Re-ranking failed (%s).", type(error).__name__)
                warnings.append(
                    f"Re-ranking unavailable ({type(error).__name__}); "
                    "showing the fused order.")
                status = "FAILED"
            else:
                status = "APPLIED"
                reranked = [(item["id"], item["rerank_score"]) for item in ranked]
                scores = dict(reranked)
                for item in candidates:
                    item["rerank_score"] = scores.get(item["id"])
                results = [
                    item for item in ranked
                    if item["rerank_score"] >= config.RERANK_MIN_SCORE][:limit]

        return {
            "results": results,
            # Every fused candidate in fused order, with its ranks, distance and re-rank score.
            "candidates": candidates,
            "warnings": warnings,
            "stages": {
                "bm25": keyword, "vector": vector, "rrf": fused,
                "reranked": reranked, "rerank_status": status},
        }
