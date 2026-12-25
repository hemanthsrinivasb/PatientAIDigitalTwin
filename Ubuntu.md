# Moving the project from Windows to Ubuntu

Status: **not yet implemented, and nothing here has been run on Ubuntu.** The findings come
from reading the code on Windows and from importing the modules with `msvcrt` disabled.

## Summary

| # | Item | Type | Needed? |
|---|------|------|---------|
| 1 | `utils/helpers.py` imports `msvcrt` | Code | **Yes, the app will not start** |
| 2 | Dragged-in file paths arrive in single quotes | Code | Yes, small fix |
| 3 | Commit the work before moving | Git | **Yes, or it is lost** |
| 4 | Virtual environment and system packages | Setup | Yes |
| 5 | Database, vector store and `.env` | Data | Yes |
| 6 | Windows-only commands in the docs | Docs | Recommended |

## 1. `utils/helpers.py` (blocker)

`msvcrt` exists only on Windows. It is used by `Helpers.masked_input`, which shows `*` while
a password is typed (login and registration).

Replace `import msvcrt` with:

```python
import os
import sys

try:
    import msvcrt          # Windows
except ImportError:
    msvcrt = None          # Linux
    import termios
    import tty
```

Keep the existing Windows loop. Add this at the start of `masked_input`, after the prompt is
printed:

```python
        if msvcrt is None:
            return Helpers._masked_input_posix()
```

Add this method to `Helpers`:

```python
    @staticmethod
    def _masked_input_posix():
        if not sys.stdin.isatty():          # piped input, e.g. scripts
            return sys.stdin.readline().rstrip("\n")

        fd = sys.stdin.fileno()
        previous = termios.tcgetattr(fd)
        password = ""
        try:
            tty.setcbreak(fd)               # Ctrl+C still works
            while True:
                data = os.read(fd, 1024).decode("utf-8", errors="ignore")
                if data.startswith("\x1b"):     # arrow and function keys
                    continue
                for ch in data:
                    if ch in ("\r", "\n"):
                        print()
                        return password
                    if ch == "\x04":            # Ctrl+D
                        raise EOFError
                    if ch in ("\x7f", "\x08"):  # Backspace
                        if password:
                            password = password[:-1]
                            print("\b \b", end="", flush=True)
                    elif ch.isprintable():
                        password += ch
                        print("*", end="", flush=True)
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, previous)
```

`profile_service.py` and `settings_service.py` use `getpass`, which already works on Linux.

`utils/helpers.py` is the only place in the project's own code that uses a Windows-only
module.

## 2. `services/document_service.py`: quoted file paths

Ubuntu terminals wrap a dragged-in file in single quotes, but the code only removes double
quotes. In the two `input(...)` lines ("Enter File Path" and "New Document File Path"),
change:

```python
.strip().strip('"')
```

to:

```python
.strip().strip("\"'")
```

## 3. Before moving: commit the work

The recent changes (hybrid search, assistant, EHR, `seed_data.py`, tests, this file) are
**not committed**. A `git clone` or `git pull` on Ubuntu will not contain them until they are
committed and pushed.

`data/input/` and `data/sanitized/` are tracked by git and appear to contain a real person's
lab report. Decide whether that should be copied or pushed any further.

## 4. Setup on Ubuntu

Do not copy the Windows `venv/` folder; create a new one.

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git libglib2.0-0

cd <project folder>
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip

# No GPU is used, so install the CPU build of PyTorch first.
# The default Linux build downloads several GB of CUDA libraries.
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
```

- `requirements.txt` needs no change for Ubuntu. Its versions are not pinned, so Ubuntu may
  install newer versions than the Windows machine has.
- The Windows machine uses **Python 3.13**. Ubuntu 24.04 ships 3.12, which is untested with
  this project. If something fails, install 3.13 (for example with `uv` or `pyenv`).
- `model_ocr/english_g2.pth` is tracked by git. `model_ocr/craft_mlt_25k.pth` (83 MB) is not, because the git server rejects pushes over 50 MiB: copy it into `model_ocr/` by hand.

## 5. Data and configuration

**Database.** `healthcare.db` is ignored by git. The simplest option is a fresh one:

```bash
python seed_data.py    # creates the database and the 5 patient and 5 doctor logins
python main.py
```

Organization accounts are not seeded; register one from the menu.

If you copy the Windows `healthcare.db` instead (it must use the
30-table schema), accounts and records will carry over, but
**uploaded documents will not open**: their paths are stored as Windows absolute paths
(`D:\...`). Upload those documents again, or rewrite `healthcare_documents.file_path` (and
`document_versions.file_path`) to the new location. Back up the database first.

**Vector store.** Do not copy `vector_db/`. It is rebuilt as documents are processed.

**`.env`.** It is ignored by git. If you use OpenAI, create it from `.env.example` on Ubuntu
and type the key there; do not commit it.

## 6. Documentation

`README.md`, `IMPLEMENTATION_REPORT.md` and `commands.txt` show
`venv\Scripts\activate.bat`. Add the Linux form next to it:

```bash
source venv/bin/activate
```

## Checks after implementing

```bash
python -c "import main"      # no ModuleNotFoundError
python -m pytest -q
python seed_data.py
python main.py
```

On Windows the test command gave **407 passed, 0 failed, 4 skipped**.

Then check by hand in a real terminal:

- [ ] Login shows `*` for the password, and Backspace and Ctrl+C work
- [ ] Patient and doctor registration work
- [ ] Uploading a PDF and a scanned image works, including a dragged-in path
- [ ] The assistant and EHR screens open for a patient and a doctor
- [ ] The same code still logs in on Windows
