"""
Retrieval quality on a small synthetic, hand-labelled set.

    python -m evaluation.evaluate_retrieval

Compares BM25, vector search, RRF and RRF + cross-encoder re-ranking on the
chunks of the sample documents. A chunk is relevant to a question when it
comes from the named document and contains the named phrase. Vector search is
exact cosine similarity in memory, which is what ChromaDB approximates.
No database or vector store is written.
"""
import contextlib
import io
import json
import logging
import math
import time
from pathlib import Path

import numpy as np

from data_processing.processor import DocumentProcessor
from rag.bm25 import BM25Retriever
from rag.embedding_service import EmbeddingService
from rag.hybrid import reciprocal_rank_fusion
from rag.reranker import CrossEncoderReranker

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "evaluation" / "results.json"

DOCUMENTS = (
    "sprint2/Patient_Discharge_Summary.pdf", "sprint2/Blood_Test_Report.pdf",
    "sprint2/Consultation_Notes.docx", "sprint2/Prescription_Report.pdf",
    "sprint2/Pharmacy_Note.pdf", "sprint2/Referral_Letter.docx",
    "patient.pdf", "patient.docx")

MODELS = (
    "cross-encoder/ms-marco-MiniLM-L6-v2",
    "cross-encoder/ms-marco-MiniLM-L12-v2",
    "ncbi/MedCPT-Cross-Encoder")

DISCHARGE, BLOOD, NOTES, RX, PHARMACY, REFERRAL = (name.split("/")[1] for name in DOCUMENTS[:6])

# (question, [(document, phrase in a relevant chunk)])
QUESTIONS = (
    ("What was my primary diagnosis?",
     [(DISCHARGE, "Community-acquired pneumonia")]),
    ("Which lung infection was I admitted with?",
     [(DISCHARGE, "Community-acquired pneumonia"), (NOTES, "after discharge for pneumonia")]),
    ("What drugs was I told to take at home?",
     [(RX, "Metformin 500 mg")]),
    ("How often should I take metformin?",
     [(RX, "Metformin 500 mg"), (PHARMACY, "Metformin 1000 mg")]),
    ("What were my latest sugar test results?",
     [(BLOOD, "HbA1c 7.9")]),
    ("Is my bad cholesterol high?",
     [(BLOOD, "LDL Cholesterol"), (BLOOD, "LDL cholesterol")]),
    ("Were there signs of infection in my blood work?",
     [(BLOOD, "White Cell Count"), (BLOOD, "white cell count")]),
    ("What was my blood pressure at the follow-up visit?",
     [(NOTES, "136/86")]),
    ("Summarize the consultation after my discharge.",
     [(NOTES, "Follow-up two weeks"), (NOTES, "Pneumonia resolving"), (NOTES, "Refer to a dietitian")]),
    ("When should I come back to the clinic after leaving hospital?",
     [(DISCHARGE, "Return to the outpatient clinic")]),
    ("What warning symptoms mean I must return urgently?",
     [(DISCHARGE, "breathlessness")]),
    ("Do I have any drug allergies?",
     [(DISCHARGE, "Penicillin causes"), (PHARMACY, "No known drug allergies")]),
    ("What past illnesses and operations have I had?",
     [(DISCHARGE, "Appendix removed")]),
    ("How was I treated in hospital?",
     [(DISCHARGE, "intravenous azithromycin")]),
    ("What lifestyle advice was I given at the follow-up visit?",
     [(NOTES, "Walk thirty minutes")]),
    ("Why was I referred to a diet specialist?",
     [(REFERRAL, "advice on blood glucose"), (NOTES, "Refer to a dietitian")]),
    ("What is my haemoglobin?",
     [("patient.pdf", "Hemoglobin: 11.2")]),
    ("Are my iron stores low?",
     [("patient.pdf", "Ferritin")]),
    ("What is my thyroid result?",
     [("patient.pdf", "TSH")]),
    ("What did I complain of at the consultation?",
     [("patient.docx", "Presenting Complaints")]),
)

# Nothing in the documents answers these: used to choose a minimum score.
OUT_OF_SCOPE = (
    "What is the capital of France?",
    "Did the patient have a knee replacement surgery?",
    "What is the patient's insurance policy number?",
    "How do I reset my router?",
    "What were the results of the MRI brain scan?",
)


def load_corpus():
    records = []
    for name in DOCUMENTS:
        with contextlib.redirect_stdout(io.StringIO()):
            result = DocumentProcessor.process(ROOT / "data" / "input" / name, save_json=False)
        for chunk in result["chunks"]:
            file_name = Path(name).name
            records.append({
                "id": f"chunk:{len(records) + 1:03d}", "type": "chunk",
                "title": f"Document text ({file_name})", "document_name": file_name,
                "section": chunk["subsection"] or chunk["section"] or chunk["chapter"],
                "text": chunk["chunk_text"]})
    return records


def corpus_of(records, document):
    """The records of the patient who owns this document: the app never
    searches more than one patient's records."""
    other = not document.startswith("patient.")
    return [r for r in records
            if (not r["document_name"].startswith("patient.")) == other]


def relevant_ids(records, labels):
    found = {
        record["id"] for record in records for document, phrase in labels
        if record["document_name"] == document
        and phrase in " ".join(record["text"].split())}
    if not found:
        raise ValueError(f"No chunk matches {labels}")
    return found


def scores(ranking, relevant):
    hits = [1 if record_id in relevant else 0 for record_id in ranking]
    ideal = sum(1 / math.log2(i + 2) for i in range(min(len(relevant), 5)))
    first = next((i for i, hit in enumerate(hits) if hit), None)
    return {
        "P@1": sum(hits[:1]),
        "P@5": sum(hits[:5]) / 5,
        "R@5": sum(hits[:5]) / len(relevant),
        "MRR": 0.0 if first is None else 1 / (first + 1),
        "NDCG@5": sum(hit / math.log2(i + 2) for i, hit in enumerate(hits[:5])) / ideal,
    }


def mean(rows):
    return {key: round(sum(row[key] for row in rows) / len(rows), 3) for key in rows[0]}


def main():
    logging.disable(logging.WARNING)
    records = load_corpus()
    by_id = {record["id"]: record for record in records}
    ids = [record["id"] for record in records]

    matrix = np.array(EmbeddingService.generate_embeddings([r["text"] for r in records]))
    embedding_model = EmbeddingService.MODEL_NAME

    def vector_search(question, allowed):
        query = np.array(EmbeddingService.generate_embedding(question))
        order = np.argsort(-(matrix @ query))
        return [ids[i] for i in order if ids[i] in allowed][:20]

    hashing = EmbeddingService.get_vectorizer()
    lexical = hashing.transform([r["text"] for r in records]).toarray()
    lexical /= np.maximum(np.linalg.norm(lexical, axis=1, keepdims=True), 1e-9)

    def hashing_search(question, allowed):
        query = hashing.transform([question]).toarray()[0]
        similarity = lexical @ query
        return [ids[i] for i in np.argsort(-similarity)
                if similarity[i] > 0 and ids[i] in allowed][:20]

    rows, timings = {}, {}

    def measure(label, function, *args):
        start = time.perf_counter()
        output = function(*args)
        timings.setdefault(label, []).append((time.perf_counter() - start) * 1000)
        return output

    for model in MODELS:  # load before timing
        CrossEncoderReranker.load(model)

    examples, relevant_scores = [], {}
    for question, labels in QUESTIONS:
        relevant = relevant_ids(records, labels)
        own = corpus_of(records, labels[0][0])
        allowed = {r["id"] for r in own}
        bm25 = measure("BM25", BM25Retriever.search, question, own, 20)
        vector = measure("Vector (MiniLM)", vector_search, question, allowed)
        fused = [i for i, _ in reciprocal_rank_fusion([bm25, vector])][:20]
        rows.setdefault("BM25", []).append(scores(bm25, relevant))
        rows.setdefault("Vector (word hashing, old)", []).append(
            scores(hashing_search(question, allowed), relevant))
        rows.setdefault("Vector (MiniLM)", []).append(scores(vector, relevant))
        rows.setdefault("RRF", []).append(scores(fused, relevant))

        for model in MODELS:
            label = f"RRF + {model.split('/')[1]}"
            ranked = measure(
                label, CrossEncoderReranker.rerank, question,
                [by_id[i] for i in fused], None, model)
            order = [item["id"] for item in ranked]
            rows.setdefault(label, []).append(scores(order, relevant))
            found = [i["rerank_score"] for i in ranked if i["id"] in relevant]
            if found:
                relevant_scores.setdefault(model, []).append(max(found))
            if model == MODELS[0]:
                # None: the fused candidates held no relevant chunk.
                before = next((r for r, i in enumerate(fused, 1) if i in relevant), None)
                after = next((r for r, i in enumerate(order, 1) if i in relevant), None)
                examples.append({
                    "question": question, "first_relevant_rank_before": before,
                    "first_relevant_rank_after": after})

    out_of_scope = {}
    own = corpus_of(records, DISCHARGE)
    for question in OUT_OF_SCOPE:
        fused = [i for i, _ in reciprocal_rank_fusion(
            [BM25Retriever.search(question, own, 20),
             vector_search(question, {r["id"] for r in own})])][:20]
        for model in MODELS:
            ranked = CrossEncoderReranker.rerank(
                question, [by_id[i] for i in fused], 1, model)
            out_of_scope.setdefault(model, []).append(ranked[0]["rerank_score"])

    report = {
        "corpus_chunks": len(records), "questions": len(QUESTIONS),
        "embedding_model": embedding_model,
        "metrics": {name: mean(values) for name, values in rows.items()},
        "latency_ms_per_question": {
            name: round(sum(v) / len(v), 1) for name, v in timings.items()},
        "score_ranges": {
            model: {
                "lowest_best_relevant": round(min(relevant_scores[model]), 3),
                "median_best_relevant": round(float(np.median(relevant_scores[model])), 3),
                "highest_out_of_scope": round(max(out_of_scope[model]), 3),
                "out_of_scope": [round(s, 2) for s in out_of_scope[model]],
            } for model in MODELS},
        "ranking_changes": examples,
    }
    RESULTS.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"Corpus: {len(records)} chunks, {len(QUESTIONS)} labelled questions\n")
    columns = ("P@1", "P@5", "R@5", "MRR", "NDCG@5")
    print(f"{'Method':<36}" + "".join(f"{c:>8}" for c in columns) + f"{'ms':>9}")
    for name, values in report["metrics"].items():
        latency = report["latency_ms_per_question"].get(name, "")
        print(f"{name:<36}" + "".join(f"{values[c]:>8}" for c in columns) + f"{latency!s:>9}")
    print("\nScore ranges:", json.dumps(report["score_ranges"], indent=1))
    print("\nFirst relevant chunk, RRF -> MiniLM-L6 re-ranked (changed only):")
    for item in examples:
        if item["first_relevant_rank_before"] != item["first_relevant_rank_after"]:
            print(f"  {item['first_relevant_rank_before']:>2} -> "
                  f"{item['first_relevant_rank_after']:<2} {item['question']}")


if __name__ == "__main__":
    main()
