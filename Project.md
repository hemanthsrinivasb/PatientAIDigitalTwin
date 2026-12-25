# AI Patient Digital Twin and Care Coordination Platform

A web application that brings a patient's records, appointments, consents and care team together in
one place, with AI help that a clinician always reviews. The website carries the name "Meridian".

It runs directly on Windows. The original console application is still in the repository and still
works, but the website does not need it (see [The console application](#the-console-application)).

- [How to run the project](#how-to-run-the-project)
- [What was built](#what-was-built)
- [How it fits together](#how-it-fits-together)
- [Current status](#current-status)

## How to run the project

Run every command in PowerShell from the project folder.

### Before the first run

| You need | Notes |
|---|---|
| Windows 11 | Windows 10 has not been tried |
| Python 3 | Tested with 3.13 |
| Node.js 20 or newer | Tested with 22 |
| Internet access | For the packages and, on first use, the local search models |
| `model_ocr\craft_mlt_25k.pth` (83 MB) | Only to read scanned documents. It is too large for the git server, so copy it in by hand after cloning |

PostgreSQL does not have to be installed: setup can download a private copy into `var\`.

### 1. Set up (once per computer)

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1 -DownloadPostgres -Demo
```

This creates the Python environment, `backend\.env` with random secrets, the database, fictional demo
data and the website packages. It can be run again safely: an existing `backend\.env` and database are kept.

| Option | What it does |
|---|---|
| `-Demo` | Adds the fictional demo accounts and records |
| `-DownloadPostgres` | Downloads PostgreSQL (330 MB) if no complete installation is found |
| `-PgBin D:\pg\bin` | Uses the PostgreSQL programs in that folder |
| `-DatabaseUrl postgresql+psycopg://user:password@host:5432/db` | Uses your own database |
| `-ImportLegacy` | Copies the console app's `healthcare.db`, which is only read. Works only while the new database has no users |
| `-SkipFrontend` | Skips the website packages |

`-PgBin`, `-DatabaseUrl` and `-DownloadPostgres` apply only while `backend\.env` does not exist yet.

Without `-Demo`, create the first administrator yourself, with the database running:

```powershell
.venv\Scripts\python backend\scripts\create_admin.py
```

### 2. Start

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start.ps1
```

| Open | Address |
|---|---|
| Website | http://localhost:3000 |
| API documentation | http://localhost:8000/docs |

The copilot and document reading need about 30 seconds after a start to load their models.
Add `-Dev` to reload on code changes, or `-ApiPort` and `-WebPort` to use other ports.

### 3. Sign in

Every demo account uses the password `Meridian-Demo-1`. All of these people are fictional.

| Account | Role |
|---|---|
| `patient@demo.local` | Patient |
| `doctor@demo.local`, `cardiologist@demo.local` | Doctors |
| `newdoctor@demo.local` | Doctor waiting for licence verification |
| `nurse@demo.local` | Nurse |
| `coordinator@demo.local` | Care coordinator |
| `caregiver@demo.local` | Caregiver of the demo patient |
| `admin@demo.local` | Administrator |

### 4. Stop

```powershell
powershell -ExecutionPolicy Bypass -File scripts\stop.ps1
```

Add `-KeepDatabase` to leave PostgreSQL running.

### Run the tests

```powershell
powershell -ExecutionPolicy Bypass -File scripts\test.ps1
```

Add `-E2E` for the browser tests, which need Microsoft Edge and the app running with demo data.
Add `-SkipLegacy` to leave out the original test suite.

### Settings

| File | Holds |
|---|---|
| `backend\.env` | Database address, secrets, speech-to-text (`STT_*`) and email (`SMTP_*`) |
| `.env` | Language model (`LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL`) |

`backend\.env.example` and `.env.example` list the settings. Restart the app after a change.
Never commit either `.env` file.

**Back up `backend\.env`.** It holds the encryption keys, and uploaded documents cannot be opened without them.

### If something goes wrong

| Problem | What to do |
|---|---|
| "Port 3000/8000 is already in use" | Run `scripts\stop.ps1`, or start with `-WebPort` / `-ApiPort` |
| "No complete PostgreSQL was found" | Run setup with `-DownloadPostgres` |
| "Run scripts\setup.ps1 first" | `backend\.env` is missing; run setup |
| Anything else | Read the logs in `var\logs\` |

### Docker (not tested)

`docker-compose.yml` and the Dockerfiles are written but have never been run.
Copy `backend\.env.example` to `backend\.env.docker`, fill in the keys, then:

```powershell
docker compose --env-file backend/.env.docker up --build
```

## What was built

### Portals

| Portal | Used by | Main screens |
|---|---|---|
| Patient | Patients and caregivers | Digital twin, timeline, records, copilot, symptom check, appointments, consent and access log |
| Provider | Doctors, nurses and care coordinators | Patient list, consultation, document review, prescriptions, referrals, follow-ups |
| Administrator | Administrators | Users and doctor verification, roles, audit log, consents, monitoring, laboratories and specialties |

People see only the screens their role allows.

### Features

- **Digital twin:** current conditions, medicines, allergies and results, each with its source.
  Conflicting information is flagged for a doctor to resolve.
- **Timeline:** the patient's history in date order.
- **Documents:** PDF, Word and image upload with text recognition, versions and encrypted storage.
- **Document review:** values read from a document stay unverified until a doctor approves them.
- **Copilot:** answers questions from the patient's own records, with citations.
- **Symptom check:** suggests which specialist to see and stops with an urgent message for emergency
  signs. It uses fixed rules and never names a diagnosis.
- **Appointments:** booking, rescheduling, waitlist, doctor availability and follow-ups.
- **Consultations:** pre-visit brief, clinical notes and voice notes, which count only once the doctor signs.
- **Prescriptions:** drafts are checked for allergies and duplicate medicines.
- **Referrals:** created by a doctor and tracked to completion.
- **Notifications:** shown in the app; also by email once an email server is configured.

### Safety and security

- A doctor needs the patient's consent to open their record. The patient can withdraw it at any time.
- Only a doctor can approve a prescription or a value read from a document.
- Administrators cannot open patient records.
- Patient text goes to an external language model only if that patient allows it. This is off by default.
- Short-lived sign-ins, optional two-step verification, account lockout and rate limits.
- Uploaded files are encrypted, and audit log entries cannot be edited.

## How it fits together

```text
Browser -> Website (Next.js, port 3000) -> API (FastAPI, port 8000) -> PostgreSQL (port 5433)
                                              |
                                              +-> Background jobs (inside the API process)
                                              +-> Document reading and search (on this computer)
                                              +-> Language model, speech-to-text, email (optional)
```

| Folder | Contents |
|---|---|
| `backend\app\` | API routes, permissions, AI workflows (`agents\`), background jobs |
| `backend\alembic\` | Database migrations |
| `backend\scripts\` | Demo data, import from the console app, first administrator |
| `frontend\src\` | Website pages and components |
| `scripts\` | Set up, start, stop and test |
| `models\`, `repository\`, `services\`, `utils\`, `database.py` | Data model and business rules, shared with the console app |
| `data_processing\`, `rag\` | Document reading, search and answers, shared with the console app |
| `tests\`, `backend\tests\`, `frontend\e2e\` | Original, API and browser tests |
| `var\` | Local database, uploads, search index and logs. Never committed |

**Main technology:** Python, FastAPI, SQLAlchemy, Alembic, PostgreSQL, LangGraph, ChromaDB, Next.js,
React, TypeScript, Tailwind CSS and Playwright.

### The console application

The website replaces the console app for everyday use. The old interface is `main.py` and `menus\`, and
it keeps its own data in `healthcare.db`. **The two do not share data:** a change in one does not appear
in the other. The Organization role exists only in the console app; the website's administrator takes over
managing users, doctors and laboratories.

To open it, once setup has been run (the website does not have to be running):

```powershell
.venv\Scripts\python main.py
```

Do not delete `models\`, `repository\`, `services\`, `utils\`, `rag\`, `data_processing\` or
`database.py`: the website uses them.

## Current status

Results from December 2026:

| Tests | Result |
|---|---|
| API | 53 of 53 passed |
| Browser | 21 of 21 passed. One failed in the last full run; it was fixed and only the affected tests were run again |
| Original suite | 407 of 411 passed. The other 4 need a working language model |

**Not working yet**

- **AI-written answers:** the language model server rejects the configured key (HTTP 403). The copilot
  lists the matching records instead.
- **Speech-to-text:** no service is configured. Doctors can type or paste a dictation.
- **Email:** no server is configured. Notifications appear in the app only.

**Before using real patient data**

- Serve the site over HTTPS and set `APP_ENV=production` in `backend\.env`.
- Encrypt the disk or database. Only uploaded files and two-step verification secrets are encrypted now;
  database text and the search index are not.
- Check the licences of doctors imported from the console app. The import marks them as verified.
- Get a privacy and legal review. HIPAA and GDPR compliance has not been assessed.
