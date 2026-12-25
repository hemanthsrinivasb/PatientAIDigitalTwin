"""Healthcare copilot: grounded answers with citations, streamed as server-sent events."""
import json
import logging
import queue
import re
import threading
from datetime import date

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import delete, select

from app.agents.symptoms import red_flags
from app.api.common import Input, Text, found, utc
from app.core.deps import CurrentUser, Db, audit, authorize_patient
from app.core.ratelimit import check
from app.core.security import utcnow
from app.models.web import AiJob, Conversation, Message
from app.services import models
from app.workers.jobs import allows_external_ai
from database import SessionLocal
from rag.llm_client import LLMClient, external_ai_allowed

router = APIRouter(prefix="/copilot", tags=["Healthcare copilot"])
logger = logging.getLogger(__name__)
URGENT = ("This may describe an emergency. If it is happening now, call your local emergency number "
          "or go to the nearest emergency department. Do not wait for an answer here.")


class NewConversation(Input):
    patient_id: int


class Question(Input):
    question: Text(1000, 2)


def _conversation(db, user, conversation_id):
    conversation = db.get(Conversation, conversation_id)
    if conversation is None or conversation.user_id != user.user_id:
        raise HTTPException(404, "Conversation not found.")
    # Checked every time: consent may have been withdrawn since it began.
    return conversation, authorize_patient(db, user, conversation.patient_id, "copilot.use")


def _message(m):
    return {"message_id": m.message_id, "role": m.role, "content": m.content, **m.meta,
            "created_at": utc(m.created_at)}


@router.get("/status")
def status(patient_id: int, user: CurrentUser, db: Db):
    authorize_patient(db, user, patient_id, "copilot.use")
    return {"model_configured": LLMClient.is_configured(),
            "patient_allows_ai": allows_external_ai(patient_id)}


@router.get("/conversations")
def conversations(patient_id: int, user: CurrentUser, db: Db):
    authorize_patient(db, user, patient_id, "copilot.use")
    return [{"conversation_id": c.conversation_id, "title": c.title,
             "updated_at": utc(c.updated_at)}
            for c in db.scalars(select(Conversation).where(
                Conversation.user_id == user.user_id, Conversation.patient_id == patient_id)
                .order_by(Conversation.updated_at.desc()).limit(50))]


@router.post("/conversations", status_code=201)
def new_conversation(form: NewConversation, user: CurrentUser, db: Db):
    authorize_patient(db, user, form.patient_id, "copilot.use")
    conversation = Conversation(user_id=user.user_id, patient_id=form.patient_id,
                                title="New conversation")
    db.add(conversation)
    db.flush()
    return {"conversation_id": conversation.conversation_id, "title": conversation.title}


@router.get("/conversations/{conversation_id}")
def read_conversation(conversation_id: int, user: CurrentUser, db: Db):
    conversation, _ = _conversation(db, user, conversation_id)
    return {"conversation_id": conversation_id, "title": conversation.title,
            "messages": [_message(m) for m in db.scalars(
                select(Message).where(Message.conversation_id == conversation_id)
                .order_by(Message.message_id))]}


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: int, user: CurrentUser, db: Db):
    conversation = found(db.get(Conversation, conversation_id), "Conversation")
    if conversation.user_id != user.user_id:
        raise HTTPException(404, "Conversation not found.")
    db.execute(delete(Message).where(Message.conversation_id == conversation_id))
    db.delete(conversation)


def _event(name, data):
    return f"event: {name}\ndata: {json.dumps(data, default=str)}\n\n"


def _run(access, question, allowed, events):
    """Answer in a worker thread, reporting each stage as it starts."""
    token = external_ai_allowed.set(allowed)
    try:
        events.put(("stage", "starting"))
        models.prepare()
        from rag.assistant import HealthcareAssistant
        events.put(("result", HealthcareAssistant.answer(
            access, question, on_stage=lambda stage: events.put(("stage", stage)))))
    except Exception as error:
        logger.exception("Copilot request failed.")
        events.put(("failed", type(error).__name__))
    finally:
        external_ai_allowed.reset(token)


@router.post("/conversations/{conversation_id}/messages")
def ask(conversation_id: int, form: Question, user: CurrentUser, db: Db):
    """
    Events: stage, delta, done, error. The text is sent only after its citations
    and numbers have been checked, so an unchecked claim is never shown.
    """
    check(("copilot", user.user_id), 30, 300)
    conversation, access = _conversation(db, user, conversation_id)
    flags = red_flags(form.question)
    if conversation.title == "New conversation":
        conversation.title = form.question[:70]
    conversation.updated_at = utcnow()
    db.add(Message(conversation_id=conversation_id, role="user", content=form.question, meta={}))
    job = AiJob(kind="COPILOT", status="RUNNING", patient_id=access.patient_id, attempts=1,
                requested_by=user.user_id, started_at=utcnow())
    db.add(job)
    audit(db, user, "ASK_ASSISTANT", access.patient_id, "conversations", conversation_id)
    db.commit()
    job_id, allowed = job.job_id, allows_external_ai(access.patient_id)

    def stream():
        if flags:
            yield _event("urgent", {"message": URGENT, "signs": flags})
        events = queue.Queue()
        threading.Thread(target=_run, args=(access, form.question, allowed, events),
                         daemon=True).start()
        while True:
            try:
                kind, value = events.get(timeout=15)
            except queue.Empty:
                yield ": waiting\n\n"
                continue
            if kind != "stage":
                break
            yield _event("stage", {"stage": value})
        if kind != "result":
            with SessionLocal() as session, session.begin():
                row = session.get(AiJob, job_id)
                row.status, row.finished_at = "FAILED", utcnow()
                row.error = value
            yield _event("error", {"message": "The copilot could not answer. Try again."})
            return
        cited = set(value["cited"])
        sources = [{**{k: s[k] for k in ("ref", "title", "type", "date", "document_name",
                                         "document_id", "pages", "section", "found_by")},
                    "excerpt": s["text"][:400]}
                   for s in value["sources"] if not value["generated_by"] or s["ref"] in cited]
        meta = {"status": value["answer_status"], "generated_by": value["generated_by"],
                "warnings": value["warnings"], "sources": sources,
                "urgent": URGENT if flags else None, "as_of": date.today().isoformat()}
        with SessionLocal() as session, session.begin():
            message = Message(conversation_id=conversation_id, role="assistant",
                              content=value["answer"], meta=meta)
            session.add(message)
            session.flush()
            message_id = message.message_id
            row = session.get(AiJob, job_id)
            row.status, row.finished_at = "SUCCEEDED", utcnow()
            row.result = {"answer_status": value["answer_status"], "sources": len(sources),
                          "model": value["generated_by"] or "none"}
        for piece in re.findall(r"\S+\s*|\s+", value["answer"]):
            yield _event("delta", {"text": piece})
        yield _event("done", {"message_id": message_id, **meta})

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
