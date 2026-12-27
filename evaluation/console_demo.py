"""
End-to-end demonstration through the real console menus.

    python -m evaluation.console_demo

Uses a temporary database, vector store and data folder, so your own data is
not touched. A synthetic patient logs in, uploads the sample documents and
asks questions. With ANTHROPIC_API_KEY in .env the answers come from the real
model; without it the LLM step is reported as not called. Only the keyboard
input is scripted.
"""
import builtins
import os
import shutil
import tempfile
from pathlib import Path

WORK = Path(tempfile.mkdtemp(prefix="healthcare_demo_"))
os.environ["HEALTHCARE_DB_PATH"] = str(WORK / "healthcare.db")
os.environ["HEALTHCARE_VECTOR_PATH"] = str(WORK / "vector_db")
os.environ["HEALTHCARE_DATA_ROOT"] = str(WORK / "data")

from database import engine, initialize_system  # noqa: E402  (paths set first)
from menus.login_menu import login_menu  # noqa: E402
from repository.auth_repository import AuthRepository  # noqa: E402
from services.auth_service import AuthService  # noqa: E402
from utils.helpers import Helpers  # noqa: E402

SAMPLES = Path(__file__).resolve().parent.parent / "data" / "input" / "sprint2"
EMAIL, PASSWORD = "ravi.demo@example.test", "Demo@12345"

# Upload menu document types: 1 prescription, 2 lab report, 4 discharge, 6 other.
UPLOADS = (
    ("4", "Patient_Discharge_Summary.pdf"), ("2", "Blood_Test_Report.pdf"),
    ("6", "Consultation_Notes.docx"), ("1", "Prescription_Report.pdf"),
    ("6", "Pharmacy_Note.pdf"), ("6", "Referral_Letter.docx"))

QUESTIONS = (
    "What was my primary diagnosis?",
    "What medications were prescribed?",
    "What were my latest blood test results?",
    "Summarize the previous consultation.",
    "What follow-up instructions were provided?",
    "Which document mentions my medical history?",
    "What were the results of my MRI brain scan?",
)


def script():
    yield EMAIL
    yield "5"                                   # My Documents
    for document_type, name in UPLOADS:
        yield "2"
        yield document_type
        yield str(SAMPLES / name)
    yield "1"                                   # View Documents
    yield "9"                                   # back
    yield "9"                                   # AI Assistant
    yield QUESTIONS[0]
    yield "details off"
    yield from QUESTIONS[1:]
    yield ""
    yield "14"                                  # logout


def main():
    answers = script()

    def typed(prompt=""):
        value = next(answers)
        shown = Path(value).name if value.startswith(str(SAMPLES)) else value
        print(f"{prompt}{shown}")
        return value

    builtins.input = typed
    Helpers.masked_input = staticmethod(lambda *_: PASSWORD)
    try:
        initialize_system()
        AuthRepository.register_patient(
            "ravi_demo", EMAIL, AuthService.create_password_hash(PASSWORD), None,
            "Ravi", "Sample", "9000000001", None, None, None, "Demo Contact",
            "9000000002", "OTHER", "B+")
        login_menu()
    finally:
        engine.dispose()
        shutil.rmtree(WORK, ignore_errors=True)


if __name__ == "__main__":
    main()
