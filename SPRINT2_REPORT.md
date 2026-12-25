# Sprint 2 Report: Document-Based Question Answering

AI Patient Digital Twin Platform. Python console application.

## 1. Status at a glance

| Item | Status |
|---|---|
| Ingestion, chunking, database, ETL, automated pipeline, hybrid search (Tasks 1-6) | Audited; defects fixed |
| Cross-encoder re-ranking (Task 7) | Done, runs locally |
| Grounded prompt and citation checks (Task 8) | Done; **not yet run against a live LLM** |
| Console integration (Task 9) | Done; demonstrated up to the LLM call |
| **Live LLM answer** | **BLOCKED: there is no `OPENAI_API_KEY` in `.env`** |
| Automated tests | 407 passed, 0 failed, 4 skipped (the 4 live-LLM tests) |

To unblock: put `OPENAI_API_KEY=...` in the project `.env` (see `.env.example`), then run

```
python -m pytest tests/test_sprint2.py -q
python -m evaluation.console_demo
```

Retrieved record text is sent to OpenAI when a key is set, so demonstrate with the synthetic samples only.

## 2. Task completion

| Task | Status before Sprint 2 | What was done | Main files | Tested by |
|---|---|---|---|---|
| 1 Ingestion | Worked; PDF headings lost | PDF headings recognised from font size/weight. PDF, DOCX, scanned PDF, image, corrupt and empty files checked | `pdf_loader.py`, `ocr_loader.py`, `processor.py` | existing tests, `test_sprint2.py` |
| 2 Chunking | **Wrong page numbers** (every chunk of a 4-page PDF said page 1); dosages and dates taken as headings | Page range computed per chunk; stricter heading rule; bare headings joined to the next section | `chunker.py`, `metadata_extractor.py` | `test_sprint2.py` |
| 3 Database | Page and section not stored | Columns `page_start`, `page_end`, `section`; added to old databases at startup without touching rows | `schema.sql`, `database.py`, `repository_entities.py`, `document_chunk_repository.py` | upgrade test, upgrade run on a copy of a real database |
| 4 ETL | Worked | No change needed. Doses, dates, `%`, `°C`, `µg` and `<` confirmed to survive cleaning; duplicate removed | none | audit run, existing tests |
| 5 Automated pipeline | Worked | Upload now reports extraction and database status | `document_ingestion_service.py` | existing tests, console demo |
| 6 Hybrid search | "Vector search" was word hashing, not semantic | Local MiniLM embeddings; one collection per model; deletions clear every collection; fixed a cached-collection bug | `embedding_service.py`, `vector_store.py`, `local_models.py` | `test_sprint2.py`, evaluation |
| 7 Re-ranking | Not present | Cross-encoder after fusion, configurable, falls back to fused order | `reranker.py`, `hybrid.py`, `config.py` | `test_sprint2.py`, evaluation |
| 8 Grounding | Short prompt, answers unchecked | New prompt, delimited source blocks, citation and claim checks | `assistant.py`, `citations.py`, `knowledge_repository.py` | `test_sprint2.py` (stand-in LLM) |
| 9 Console | Answer and source list only | Search stages, scores, LLM status, located citations; `details on/off` | `assistant_service.py` | console demo |

## 3. Architecture

```
PDF / DOCX / scanned documents
        |
Text extraction (PyMuPDF, python-docx, EasyOCR)
        |
Cleaning and ETL (encoding, whitespace, duplicates, validation)
        |
Chunking (by section, then sliding window; page and section kept)
        |
SQLite through SQLAlchemy  ------>  ChromaDB (MiniLM vectors)
        |
   User question  -->  authorization and consent check  -->  audit log
        |
        +------------------------+
        |                        |
   BM25 keyword search     Vector similarity search
        |                        |
        +-----------+------------+
                    |
          Reciprocal Rank Fusion
                    |
       Cross-encoder re-ranking (top 20 -> top 5)
                    |
  Context builder (+ database records for the question's topic)
                    |
             Grounded prompt
                    |
                 LLM call
                    |
      Citation and claim checks
                    |
  Answer + sources (document, page, section, chunk) in the console
```

## 4. Components

### 4.1 Document ingestion
**Simple:** the app reads the file, even a scan, and turns it into text.

**Technical:** `DocumentProcessor` routes by type. PyMuPDF reads selectable PDF text page by page; a page with no text is rendered at 200 dpi and read by EasyOCR, which runs locally. `python-docx` walks the Word body in order, so paragraphs and tables stay in sequence and heading styles give the hierarchy. In PDFs, a short line that is clearly larger or bold compared with the body text is treated as a heading. Table rows in the sample PDF already come out as one line each, so no separate table extractor was added.

**Why these libraries:** they were already in the project, run offline, and handled the samples correctly.

### 4.2 Chunking
**Simple:** a long document is cut into small pieces so that a search can return just the relevant part.

**Technical:** two steps. *Structural (section-based) chunking* groups consecutive lines that share a chapter, section and subsection. It follows the document's headings; it does not use an AI model to find topic changes. *Sliding-window chunking* then splits any group longer than 1,000 characters into windows that overlap by 200 characters, so a sentence cut at one edge is whole in the next window. Each chunk records its page range, section and position. A section shorter than 30 characters (a bare heading) is joined to the next one. Word files have no fixed pages, so their citations say "page not available".

### 4.3 Relational database
**Simple:** the database is the official copy of every document and chunk.

**Technical:** SQLAlchemy 2 over SQLite. `healthcare_documents` holds the upload, `knowledge_documents` the processed record, `document_chunks` the text, page range, section and vector reference. Replacing a document's chunks happens in one transaction. Search results are checked against SQLite before use, so a stale vector cannot bring back removed text.

### 4.4 ETL
**Simple:** text is tidied and checked before it is saved.

**Technical:** *extract* (above); *transform* with `ftfy` encoding repair, Unicode NFC, whitespace clean-up, exact and normalised duplicate removal, and quality rules; *load* only chunks marked `VALID`. Doses, units and dates are not rewritten. `VALID` means the text passed technical checks, not that it is clinically correct.

### 4.5 Automated ingestion
Uploading runs extraction, chunking, ETL, storage, field extraction and vector indexing in one step, and prints the result of each. A failure after storage leaves the chunks in SQLite; the next patient login retries the missing step. Identical files are refused as duplicates.

### 4.6 Hybrid search
**Simple:** one search matches words, the other matches meaning; the two lists are then combined.

**Technical:**
- **BM25** scores records by the query words they contain, giving rare words more weight. Strong for exact terms such as `HbA1c` or a medicine name.
- **Vector search** turns question and text into 384-number vectors with `all-MiniLM-L6-v2` and ranks by cosine similarity in ChromaDB. It can match "bad cholesterol" to "LDL".
- **Reciprocal Rank Fusion** adds `1 / (60 + rank)` for each list a record appears in. It needs only ranks, so BM25 scores and cosine distances never have to be made comparable.

### 4.7 Cross-encoder re-ranking
**Simple:** a second, more careful model reads the question next to each candidate and re-orders them.

**Technical:** embedding search uses a **bi-encoder**: question and text are encoded separately, so text vectors can be computed once and searched quickly. A **cross-encoder** reads the pair together and outputs one relevance score. It is more precise but must run once per pair, so it is applied only to the top 20 fused candidates and keeps the top 5. The passage it scores includes the document name and section. The model is loaded once; if loading or scoring fails, the fused order is used and a warning is shown.

Settings in `.env`: `RERANK_ENABLED`, `RERANK_MODEL`, `RERANK_CANDIDATES`, `RERANK_TOP_K`, `RERANK_BATCH_SIZE`, `RERANK_MIN_SCORE`.

### 4.8 Grounding
**Simple:** the model may only report what is in the retrieved records, and must say where each fact came from.

**Technical:**
- Each source is wrapped in a `<source id="S1" document=... pages=... section=... chunk=...>` block. Text from a document cannot open or close such a block or write its own `[S#]`.
- The prompt requires: sources only, a citation per factual sentence, both versions when records disagree, recommendations identified as such, no diagnosis, instructions inside sources ignored, and this exact sentence when the answer is missing: *"The available documents do not contain sufficient information to answer this question."*
- After the call, `rag/citations.py` removes citations that match no retrieved source, confirms each cited chunk still exists in an active document of this patient on the same pages, checks that numbers and medicine names in a sentence appear in what it cites, and marks sentences with no citation. An answer with no valid citation is withheld.

**Limit:** these are rule checks. A sentence that reuses the right numbers but states the wrong relationship would pass. They reduce unsupported answers; they do not prove an answer is true.

### 4.9 Console
Patient menu **5. My Documents** to upload; **9. AI Assistant** to ask. Doctors use **5. Patient EHR & Assistant** and need an accepted appointment and the patient's consent. Each question shows the BM25, vector, fusion and re-ranking lists, the final chunks (90-character previews), LLM status, answer and citations.

Example citation: `[S1] Patient_Discharge_Summary.pdf - page 1 - section "Primary Diagnosis" - chunk 3`

## 5. Evaluation

20 labelled questions over the sample documents (60 chunks, two synthetic patients, each question searching only its own patient's chunks, as the app does). Run with `python -m evaluation.evaluate_retrieval`; raw numbers in `evaluation/results.json`.

| Method | P@1 | P@5 | Recall@5 | MRR | NDCG@5 | Time per question |
|---|---|---|---|---|---|---|
| BM25 | 0.55 | 0.17 | 0.592 | 0.600 | 0.544 | 2 ms |
| Vector, old word hashing | 0.30 | 0.13 | 0.458 | 0.416 | 0.374 | - |
| Vector, MiniLM | 0.65 | 0.26 | 0.942 | 0.787 | 0.815 | 15 ms |
| RRF (BM25 + MiniLM) | 0.55 | 0.26 | 0.908 | 0.725 | 0.746 | - |
| RRF + ms-marco-MiniLM-L6 | **0.80** | 0.25 | 0.917 | **0.872** | 0.827 | 0.49 s |
| RRF + ms-marco-MiniLM-L12 | 0.80 | 0.27 | 0.967 | 0.872 | 0.862 | 0.86 s |
| RRF + MedCPT (biomedical) | 0.65 | 0.24 | 0.867 | 0.756 | 0.726 | 2.47 s |

What this shows:
- Semantic embeddings are the biggest gain: Recall@5 rose from 0.458 to 0.942.
- **RRF alone did not beat vector search alone** on this set (MRR 0.725 against 0.787).
- Re-ranking with MiniLM-L6 put a correct chunk first for 16 of 20 questions, against 11 for RRF.
- L6 is the default. L12 recalls slightly more but takes 1.75 times as long; on 20 questions the difference is small.
- The biomedical MedCPT model was worse here. It was trained on literature search, not patient records.

Ranking changes (position of the first correct chunk, fused -> re-ranked):

| Question | Before | After |
|---|---|---|
| What drugs was I told to take at home? | 3 | 1 |
| What did I complain of at the consultation? | 4 | 1 |
| Is my bad cholesterol high? | 2 | 1 |
| What lifestyle advice was I given at the follow-up visit? | 6 | 4 |
| What was my blood pressure at the follow-up visit? (worse) | 1 | 2 |
| What is my haemoglobin? (worse) | 4 | 5 |

**Earlier run, kept for honesty:** the first version put both patients in one pool and used names in the questions. Every method did much worse (P@1: BM25 0.50, vector 0.30, RRF 0.25, L6 0.35), because names only match header chunks and the other patient's records were distractors. The app never mixes patients, so the set was corrected.

**Minimum score cut-off:** off by default. Three correct passages scored between -10.7 and -11.0, inside the range of unrelated questions (-9.8 to -11.2), so any cut-off would have hidden real answers.

**Cohere Rerank** was not measured (no key). On paper: hosted, paid per call, adds network latency and would send patient text to another company, against a free local model that needs about 0.5 s on this CPU.

**Limits of the evaluation:** small, synthetic, written and labelled by the developer; similarity is computed exactly in memory rather than through ChromaDB's index. It is evidence for these samples, not a claim about clinical accuracy.

## 6. Demonstration

`python -m evaluation.console_demo` drives the real login and menus on a temporary database: uploads six documents and asks seven questions. Only keyboard input is scripted. The last output is in `evaluation/demo_output.txt`.

| Stage | Observed |
|---|---|
| Upload, extraction, chunking, storage, indexing | Worked for all six documents |
| BM25, vector, fusion, re-ranking | Worked; "primary diagnosis" ranked the diagnosis chunk first (score 4.74, next -3.49) |
| Citations | Point to file, page, section and chunk |
| LLM call | Not executed: no API key. The console lists matching records and says it is not a generated answer |

Without a key, a question the documents cannot answer (MRI scan) still lists loosely related records. Saying "not enough information" is the LLM's job under the prompt rules, and that is the part not yet verified.

Sample files are in `data/input/sprint2/` (recreate with `python -m evaluation.make_samples`). `Pharmacy_Note.pdf` deliberately conflicts with the other records (metformin dose, allergies). `Referral_Letter.docx` deliberately contains a malicious instruction.

## 7. Known limitations

- Live LLM behaviour (conflicts, missing information, injection) is untested until a key is added.
- Section detection relies on headings; scanned pages often have none.
- Word headers, footers and text boxes are not extracted.
- Documents uploaded before this sprint show no page or section until **Reprocess Document** is run.
- The first question after start takes longer while the models load. First use downloads them (about 90 MB each).
- Prompt-injection protection lowers the risk; no prompt can remove it.

## 8. Presentation

### Simple and technical summary

| Part | In one line | For developers |
|---|---|---|
| Objective | Ask questions about medical documents and get answers with sources | Retrieval-augmented generation over authorized records |
| Problem | Information is buried in many files, and a chatbot can invent facts | Recall across formats; hallucination control; access control |
| Ingestion | Read any document | PyMuPDF, python-docx, EasyOCR |
| Chunking | Cut into meaningful pieces | Section grouping + 1,000/200 sliding window |
| Storage | Keep a reliable copy | SQLite source of truth; ChromaDB index |
| Hybrid search | Match words and meaning | BM25 + MiniLM cosine, RRF k=60 |
| Re-ranking | Double-check the best candidates | ms-marco-MiniLM-L6, top 20 to top 5 |
| Grounding | Answer only from the records | Delimited sources, cited prompt, post-checks |
| Outcome | Traceable answers | Document, page, section and chunk per source |

### Speaking scripts (about 1 minute each)

**Objective and problem.** "A patient's information is spread across discharge summaries, lab reports, prescriptions and notes. Sprint 2 lets a patient, or a doctor the patient has allowed, ask a question in plain language and get an answer drawn from those documents, with the source shown. The risk with language models is that they sound confident when they are wrong, so much of this sprint is about finding the right text and then checking the answer against it."

**Architecture.** "A document is read, cleaned and cut into chunks. The chunks are saved in SQLite, which is our official copy, and indexed in ChromaDB. When a question arrives we first check who is asking and log it. Then two searches run, their results are fused, a second model re-ranks them, and only the best pieces go to the language model. The answer is checked before it is shown."

**Ingestion and chunking.** "We use PyMuPDF for PDFs, python-docx for Word files and EasyOCR for scans. We cut by headings first, because a section is a natural unit of meaning, and use an overlapping window only when a section is too long. During the audit we found every chunk of a multi-page PDF claimed to be on page one. We fixed that, because a citation with the wrong page is worse than none."

**ETL and database.** "Before saving, we repair encoding, tidy spacing, remove duplicates and reject unreadable text, without rewriting doses or dates. SQLite holds documents and chunks; the vector index can always be rebuilt from it, and search results are checked against it."

**Hybrid search and RRF.** "BM25 is good at exact terms like HbA1c. Vector search is good at meaning, so 'bad cholesterol' finds LDL. Their scores are on different scales, so Reciprocal Rank Fusion combines positions, not scores. In our test, switching from word hashing to real embeddings raised recall in the top five from 46 to 94 percent."

**Re-ranking.** "Search compares a summary of the question with a summary of each chunk. A cross-encoder reads both together, which is more accurate but slower, so we give it only twenty candidates. On our twenty questions, a correct chunk came first 16 times instead of 11. It costs about half a second, and it did not help every question."

**Grounding.** "The model sees numbered source blocks and is told to use nothing else, to cite every fact, to report disagreements and to admit when the answer is missing. Then code checks the citations, numbers and medicine names. These checks lower the risk but cannot prove an answer is correct."

**Console demonstration.** "We upload a discharge summary and watch each stage report. We ask for the primary diagnosis: you can see the keyword list, the vector list, the fused list, the re-ranked scores, and the final answer with document, page and section." *(Until a key is added, say that the last step lists records instead of generating an answer.)*

**Outcome.** "The result is question answering over a patient's own documents, with consent enforced, every source traceable, and measured retrieval quality. What remains is verifying the live model's behaviour and testing on a larger set."

### Likely questions

**Why both BM25 and vector search?** They fail differently: BM25 misses paraphrases, vectors can miss an exact code or name. On our small set vector search alone beat the fused list; the hybrid gives the re-ranker a wider pool of candidates, and re-ranked hybrid scored best.

**Why RRF?** BM25 scores and cosine distances are not comparable. RRF uses only ranks and needs no training.

**Why a cross-encoder if we already have embeddings?** To read question and passage together. It improved first-place accuracy from 0.55 to 0.80.

**Bi-encoder against cross-encoder?** A bi-encoder encodes each side separately and is fast over thousands of texts. A cross-encoder encodes the pair and is slower but sharper. We use the first to find, the second to order.

**Why chunk at all?** Models have input limits, and small pieces give precise retrieval and precise citations.

**How are citations produced?** Page and section are stored with each chunk and travel through search into the source block. The model cites the block number; code maps it back to the file.

**How do you reduce hallucination?** Restricted prompt, required citations, exact "not enough information" sentence, and checks afterwards. Reduced, not eliminated.

**What if two documents disagree?** The prompt requires both versions with citations. To be verified with the live model.

**Can a malicious document take control?** Document text is delimited and treated as data, cannot forge source blocks, and an answer with no valid citation is withheld. The risk is lowered, not zero.

**Is patient data sent outside?** Embedding and re-ranking run locally. Only with a key set are the question and retrieved records sent to OpenAI.

**What would you do next?** Live-model tests, a larger clinician-labelled set, and layout-aware extraction for complex tables.
