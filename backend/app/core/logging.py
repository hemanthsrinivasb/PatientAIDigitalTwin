"""One JSON object per line. Messages must not contain patient text, tokens or passwords."""
import json
import logging
import sys
from contextvars import ContextVar

request_id = ContextVar("request_id", default="-")


class JsonFormatter(logging.Formatter):
    def format(self, record):
        entry = {"time": self.formatTime(record), "level": record.levelname,
                 "logger": record.name, "request_id": request_id.get(),
                 "message": record.getMessage()}
        if record.exc_info:
            # Where it failed, not the exception text: that can quote record content.
            frames = []
            trace = record.exc_info[2]
            while trace:
                code = trace.tb_frame.f_code
                frames.append(f"{code.co_filename}:{trace.tb_lineno} {code.co_name}")
                trace = trace.tb_next
            entry["error_type"] = record.exc_info[0].__name__
            entry["trace"] = frames[-8:]
        return json.dumps(entry, ensure_ascii=False)


def _worth_logging(record):
    # Windows reports every browser that closes a connection early this way.
    return not (record.exc_info and record.exc_info[0] is ConnectionResetError)


def configure():
    for stream in (sys.stdout, sys.stderr):
        # The shared pipeline prints symbols a Windows code page cannot encode.
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(logging.INFO)
    logging.getLogger("asyncio").addFilter(_worth_logging)
    for name in ("uvicorn", "uvicorn.error"):
        logging.getLogger(name).handlers.clear()
        logging.getLogger(name).propagate = True
    # Replaced by the request log in main.py, which leaves out query strings.
    logging.getLogger("uvicorn.access").disabled = True
    for name in ("httpx", "httpx2", "chromadb", "sentence_transformers", "PIL"):
        logging.getLogger(name).setLevel(logging.WARNING)
