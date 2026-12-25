# Implementation Report

**AI Patient Digital Twin Platform** · Python console application · 19 December 2026

SQLAlchemy 2 on SQLite (31 tables), ChromaDB, document ETL with OCR, and role-based menus for patients,
doctors and organizations.

## Features

### Accounts and access

| # | Feature | What has been implemented |
|---|---|---|
| 1 | Registration | A way for patients, doctors and organizations to create their own accounts |
| 2 | Login | Role-based portals; "Account not found" for an unknown email; at most 3 password attempts |
| 3 | Profile and settings | Viewing and editing the profile, changing the password, and account and security information |
| 4 | Access control | Patients see only their own records; a doctor needs an accepted appointment **and** the patient's consent; organizations see no patient records |
| 5 | Consent management | A consent per doctor, given when booking, that the patient can view, revoke or expire |
| 6 | Access history | Every record view and denied attempt is logged, and patients can see who accessed their records |

### Patient portal

| # | Feature | What has been implemented |
|---|---|---|
| 7 | Dashboard | A summary of the patient's information, including the count of unread notifications |
| 8 | Appointments | Booking within the doctor's working hours, viewing, cancelling and rescheduling; no two appointments at the same time |
| 9 | Waitlist | Joining a full day, and being notified when a slot opens; the first to book gets it |
| 10 | Timeline | A dated history of appointments, consultations and document uploads |
| 11 | Unified EHR | One view of demographics, appointments, medications, documents and values read from documents |
| 12 | Notifications | Updates on appointments, consultations, prescriptions, follow-ups and consent changes |
| 13 | Health summary export | A PDF of the patient's own record, saved in `data/exports/` |
| 14 | Medications and follow-ups | A screen of current and finished medicines, and upcoming and past follow-ups |

### Documents and data pipeline

| # | Feature | What has been implemented |
|---|---|---|
| 15 | Document management | Uploading, viewing, updating, reprocessing and deleting PDF, Word and image files (up to 25 MB) |
| 16 | Duplicate check | A file identical to an active document is detected at upload |
| 17 | Text extraction | Reading text from PDF and Word files, and OCR for scanned pages and images |
| 18 | ETL pipeline | Cleaning, chunking, validation and duplicate removal, with a status and chunk view for each document |
| 19 | Clinical field extraction | Diagnoses, medications, lab results, vitals, allergies, follow-ups and referrals, each kept with its source text and marked unverified |
| 20 | Automatic recovery | Unfinished document processing is retried when the patient logs in |

### Search and assistant

| # | Feature | What has been implemented |
|---|---|---|
| 21 | Vector storage | Document chunks stored in ChromaDB and kept in step with uploads, updates and deletions |
| 22 | Hybrid search | Keyword (BM25) and meaning-based (local MiniLM) results combined with Reciprocal Rank Fusion, then re-ranked by a cross-encoder, limited to records the user may see |
| 23 | AI assistant | Questions answered from authorized records, for patients, doctors and organizations, with search steps, checked citations and page and section for document sources ([Sprint 2 report](SPRINT2_REPORT.md)) |
| 24 | OpenAI option | Language model answers and extraction when a key is set in `.env`; without one, matching records are listed. Embeddings are local unless `EMBEDDING_BACKEND=openai` |

### Doctor portal

| # | Feature | What has been implemented |
|---|---|---|
| 25 | Appointment handling | Viewing pending requests, and accepting or rejecting them; a request whose time has passed can only be rejected |
| 26 | Consultations | A queue and workbench to record symptoms, medications, follow-ups, diagnosis and notes; a consultation can be left or resumed; if consent is revoked, only the patient's password restores it |
| 27 | Prescriptions | Viewing and updating prescriptions (changes reach the patient's medication history), and viewing history |
| 28 | Prescription safety check | A warning when a medicine matches an allergy (including related medicines) or one already taken; adding it anyway is logged |
| 29 | Pre-visit brief | One screen of reason for visit, allergies, current medicines, latest lab results with changes, last diagnosis and what is new |
| 30 | Patient EHR and assistant | Opening an assigned patient's record and asking the assistant about it |
| 31 | Doctor notifications | Alerts for new, cancelled and rescheduled appointments |
| 32 | Availability | Setting working days, hours and leave, which booking follows; patients with an affected visit are asked to rebook |

### Organization portal

| # | Feature | What has been implemented |
|---|---|---|
| 33 | Doctor management | Adding, viewing, updating and removing associated doctors |
| 34 | Laboratory management | Adding, viewing and updating laboratories |
| 35 | Organization management | Viewing and updating the profile, with a summary, associated doctors and laboratories |

## Running

```cmd
venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python seed_data.py
python main.py
python -m pytest -q
```

- `seed_data.py` adds 5 patient and 5 doctor logins (`patient1@gmail.com`, `doctor1@gmail.com` and so on).
- Sample upload files are in `data/input/`: `patient.pdf` and `patient.docx`, plus the Sprint 2 set in `data/input/sprint2/`.
- The first use of search downloads two small models from Hugging Face; later runs are offline.
- To use OpenAI, copy `.env.example` to `.env` and set `OPENAI_API_KEY`. Questions, matching records and
  document text are then sent to OpenAI.
- A database created before the move to 30 tables is refused at startup. Rename it and run again; its data
  is not carried over.

## Testing

The last full run gave **407 passed, 0 failed, 4 skipped** (the live OpenAI tests, for lack of a key). Tests use a temporary database, vector store and data folder, so the real data is not touched.

## Known limitations

- Real OpenAI calls have not been tested, because no key was available.
- Without a key, the assistant lists matching records without summarising them, including loosely related ones.
- Citation checks are rule checks; they do not prove that an answer is true.
- Extraction without a key relies on labelled lines and recognised units. On scanned reports it can miss
  values or ranges, so check them against the source document.
- Unsaved consultation entries are not kept when a consultation is left or interrupted.
- Changing availability does not cancel appointments already booked.
- The safety check knows a few medicine families and matches names. It does not check drug interactions,
  so no warning does not mean a medicine is safe.
- A waitlist notification is seen when the patient next logs in; there is no email or SMS.
- Uploaded files are no longer tracked by git, but earlier ones remain in git history.
- The pending list and consultation queue are filtered by consent but not logged in the access history.
- "Account not found" reveals whether an email is registered.
