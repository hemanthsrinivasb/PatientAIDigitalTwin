"""Meridian API. Run from backend/: python -m uvicorn app.main:app"""
import logging
import time
import uuid
from contextlib import asynccontextmanager

from app.core import config  # first: sets the paths the shared modules use
from fastapi import APIRouter, FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.agents import voice
from app.api.v1 import (
    admin, appointments, auth, consultations, coordination, copilot, documents, governance,
    nearby, patients, pharmacy, users)
from app.core.logging import configure, request_id
from app.models.web import ErrorEvent
from app.workers import jobs
from database import SessionLocal

configure()
logger = logging.getLogger("api")


@asynccontextmanager
async def lifespan(app):
    jobs.start()
    yield
    jobs.stop()
    voice.close()


app = FastAPI(
    title="Meridian API", version="1.0.0", lifespan=lifespan,
    description="Patient digital twin and care coordination. Clinical suggestions support, and "
                "never replace, a clinician's decision.",
    docs_url=None if config.PRODUCTION else "/docs", redoc_url=None,
    openapi_url=None if config.PRODUCTION else "/openapi.json")


@app.middleware("http")
async def protect_and_log(request: Request, call_next):
    identifier = uuid.uuid4().hex[:12]
    request_id.set(identifier)
    started = time.perf_counter()
    length = request.headers.get("content-length", "")
    if length.isdigit() and int(length) > config.MAX_UPLOAD_BYTES + 1024 * 1024:
        response = JSONResponse({"detail": "The upload is too large."}, 413)
    else:
        try:
            response = await call_next(request)
        except Exception as error:
            response = _record_error(request, identifier, error)
    headers = response.headers
    headers["X-Request-ID"] = identifier
    headers["X-Content-Type-Options"] = "nosniff"
    headers["X-Frame-Options"] = "DENY"
    headers["Referrer-Policy"] = "no-referrer"
    if request.url.path not in ("/docs", "/openapi.json"):
        headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        headers.setdefault("Cache-Control", "no-store")
    if config.PRODUCTION:
        headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    logger.info("%s %s %s %.0fms", request.method, request.url.path, response.status_code,
                (time.perf_counter() - started) * 1000)
    return response


def _record_error(request, identifier, error):
    logger.exception("Unhandled error.")
    route = request.scope.get("route")
    try:
        with SessionLocal() as db, db.begin():
            db.add(ErrorEvent(request_id=identifier, method=request.method,
                              route=getattr(route, "path", "unknown"),
                              error_type=type(error).__name__))
    except Exception:
        logger.exception("The error could not be stored.")
    return JSONResponse({"detail": "Something went wrong on our side. Quote reference "
                                   f"{identifier} if you report it."}, 500)


# Added last, so it also covers error responses.
app.add_middleware(
    CORSMiddleware, allow_origins=[config.FRONTEND_ORIGIN], allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["X-Request-ID", "Content-Disposition", "Retry-After"])


@app.exception_handler(RequestValidationError)
async def invalid(request, error):
    """Field and reason only: the default would repeat the submitted values."""
    problems = [{"field": ".".join(str(p) for p in e["loc"][1:]),
                 "message": e["msg"].removeprefix("Value error, ")} for e in error.errors()]
    first = problems[0]
    return JSONResponse(jsonable_encoder({
        "detail": f"{first['field']}: {first['message']}" if first["field"] else first["message"],
        "problems": problems}), 422)


api = APIRouter(prefix="/api/v1")
for module in (auth, users, patients, documents, appointments, consultations, coordination,
               pharmacy, nearby, copilot, governance, admin):
    api.include_router(module.router)
app.include_router(api)


@app.get("/health", tags=["System"])
def health():
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
    return {"status": "ok"}
