"""RRF, BM25, extraction rules and the LLM client (against a local stub).

The stub server checks request construction and error handling only. It is not
evidence that a real model works.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from data_processing.clinical_extractor import ClinicalExtractor, normalize_date
from rag.bm25 import BM25Retriever, tokenize
from rag.hybrid import reciprocal_rank_fusion
from rag.llm_client import LLMClient
from utils import config, llm_api
from utils.llm_api import LLMError


def test_rrf_formula_and_deduplication():
    fused = dict(reciprocal_rank_fusion([["a", "b", "a"], ["b", "c"]]))
    assert fused["a"] == pytest.approx(1 / 61)          # BM25 only
    assert fused["c"] == pytest.approx(1 / 62)          # vector only
    assert fused["b"] == pytest.approx(1 / 62 + 1 / 61)  # both
    assert [i for i, _ in reciprocal_rank_fusion([["a", "b"], ["b", "c"]])] == ["b", "a", "c"]
    assert reciprocal_rank_fusion([[], []]) == []


def test_tokenizer_keeps_medical_terms():
    assert tokenize("What is my HbA1c and BP 120/80, B12?") == ["hba1c", "bp", "120/80", "b12"]


def test_bm25_matches_even_when_idf_is_zero():
    records = [{"id": "1", "title": "Lab", "text": "HbA1c 8.2"},
               {"id": "2", "title": "Lab", "text": "Sodium 140"}]
    assert BM25Retriever.search("hba1c", records) == ["1"]
    assert BM25Retriever.search("hba1c", records[:1]) == ["1"]
    assert BM25Retriever.search("quasar", records) == []
    assert BM25Retriever.search("the of and", records) == []


@pytest.mark.parametrize("printed, iso", [
    ("05/12/2026", "2026-12-05"), ("5-Dec-2026", "2026-12-05"),
    ("2026-12-05", "2026-12-05"), ("31/02/2026", None), ("soon", None), (None, None)])
def test_date_normalisation(printed, iso):
    assert normalize_date(printed) == iso


def extract(text):
    return ClinicalExtractor.extract([{"chunk_id": 1, "chunk_text": text}])


def test_rules_read_split_table_cells():
    result = extract("Test\nHaemoglobin\n13.5\ng/dL\n13.0 - 17.0\n")
    assert result["labs"][0]["name"] == "Haemoglobin"
    assert result["labs"][0]["reference_range"] == "13.0 - 17.0"


def test_rules_tolerate_ocr_misreads():
    result = extract("Bilirubin Total\n0.6\nmgldL\n0.1 . 1.2\nAlbumin\n4.7\ngldL\n3.5 - 5.2")
    assert [(x["name"], x["value"], x["unit"], x["reference_range"]) for x in result["labs"]] == [
        ("Bilirubin Total", "0.6", "mg/dL", "0.1 . 1.2"),
        ("Albumin", "4.7", "g/dL", "3.5 - 5.2")]


def test_rules_do_not_invent():
    result = extract("The patient was counselled about diet and exercise.")
    assert all(result[key] == [] for key in
               ("diagnoses", "medications", "labs", "vitals", "allergies"))
    assert extract("Calcium 500 mg")["medications"] == []


# ---------------------------------------------------------------- LLM stub

class Stub(BaseHTTPRequestHandler):
    replies = []
    seen = []

    def do_POST(self):
        length = int(self.headers["Content-Length"])
        Stub.seen.append((self.path, self.headers["Authorization"],
                          json.loads(self.rfile.read(length))))
        status, body = Stub.replies.pop(0)
        payload = body.encode()
        self.send_response(status)
        self.send_header("Content-Type",
                         "text/event-stream" if status == 200 else "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("retry-after-ms", "1")
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):
        pass


@pytest.fixture
def stub(monkeypatch):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Stub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    Stub.replies, Stub.seen = [], []
    monkeypatch.setattr(config, "ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(config, "ANTHROPIC_MODEL", "stub-model")
    monkeypatch.setattr(llm_api, "API_URL", f"http://127.0.0.1:{server.server_port}")
    yield Stub
    server.shutdown()
    server.server_close()


def chat_reply(content, stop="end_turn"):
    """One streamed Messages API response."""
    events = [
        {"type": "message_start", "message": {
            "id": "msg_stub", "type": "message", "role": "assistant", "model": "stub-model",
            "content": [], "stop_reason": None, "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1}}},
        {"type": "content_block_start", "index": 0,
         "content_block": {"type": "text", "text": ""}},
        {"type": "content_block_delta", "index": 0,
         "delta": {"type": "text_delta", "text": content}},
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None},
         "usage": {"output_tokens": 1}},
        {"type": "message_stop"}]
    return 200, "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events)


def failure(status):
    return status, json.dumps({"type": "error", "error": {"type": "api_error", "message": "no"}})


def test_chat_request_retry_and_errors(stub):
    stub.replies = [failure(500), chat_reply("answer")]
    assert LLMClient.chat("system", "user") == ("answer", "stub-model")
    path, key, payload = stub.seen[-1]
    assert path.startswith("/v1/messages") and key == "Bearer test-key" and len(stub.seen) == 2
    assert payload["system"] == "system" and payload["max_tokens"] > 0
    assert payload["messages"] == [{"role": "user", "content": "user"}]
    assert "format" not in payload["output_config"]

    stub.replies, stub.seen = [chat_reply("{}")], []
    LLMClient.chat("s", "u", schema={"type": "object"})
    assert stub.seen[0][2]["output_config"]["format"]["type"] == "json_schema"

    stub.replies, stub.seen = [failure(401)], []
    with pytest.raises(LLMError, match="401"):
        LLMClient.chat("s", "u")
    assert len(stub.seen) == 1, "authentication errors are not retried"

    stub.replies = [chat_reply("partial", "max_tokens")]
    with pytest.raises(LLMError, match="cut off"):
        LLMClient.chat("s", "u")

    stub.replies = [chat_reply("", "refusal")]
    with pytest.raises(LLMError, match="refused"):
        LLMClient.chat("s", "u")


def test_llm_extraction_rejects_ungrounded_items(stub):
    stub.replies = [chat_reply(json.dumps({"labs": [
        {"name": "HbA1c", "value": "8.2", "unit": "%", "quote": "HbA1c: 8.2 %"},
        {"name": "Sodium", "value": "140", "quote": "Sodium: 140"},       # not in text
        {"name": "HbA1c", "value": "9.9", "quote": "HbA1c: 8.2 %"},      # altered value
    ]}))]
    result = extract("HbA1c: 8.2 %")
    assert result["method"] == "llm:stub-model"
    assert [item["value"] for item in result["labs"]] == ["8.2"]


def test_llm_extraction_failure_falls_back_to_rules(stub):
    stub.replies = [(400, {})]
    result = extract("HbA1c: 8.2 %")
    assert result["method"] == "rules (LLM extraction failed)"
    assert result["labs"][0]["value"] == "8.2"
