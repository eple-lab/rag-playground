"""
무엇: OpenAI 연결 코드의 오류 처리 테스트. 실제로 부르지는 않는다
하는 일: 실패했을 때 키가 담긴 원문 메시지가 새지 않는지 본다
근거: docs/07-security.md "지킬 것"
이력: 2026-12-24 처음 만듦
"""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from time import sleep
from types import SimpleNamespace

import pytest

from app.adapters.openai_client import OpenAIChat, OpenAIEmbedder
from app.api.routes import MESSAGES
from app.config import settings
from app.domain.ports import LlmError


def _fail(*_):
    raise RuntimeError("Incorrect API key provided: sk-secret")


def test_error_keeps_only_its_kind():
    chat, emb = OpenAIChat("test-only"), OpenAIEmbedder("test-only")
    chat._llm = SimpleNamespace(invoke=_fail)
    emb._emb = SimpleNamespace(embed_documents=_fail, embed_query=_fail)
    for call in (lambda: chat.complete("s", "u"), lambda: emb.embed_documents(["a"]), lambda: emb.embed_query("a")):
        with pytest.raises(LlmError) as e:
            call()
        assert str(e.value) == "RuntimeError" and e.value.__cause__ is None


def test_reply_and_empty_reply():
    chat = OpenAIChat("test-only")
    chat._llm = SimpleNamespace(invoke=lambda _: SimpleNamespace(text="답", usage_metadata={"input_tokens": 3, "output_tokens": 2}))
    r = chat.complete("s", "u")
    assert (r.text, r.input_tokens, r.output_tokens) == ("답", 3, 2)
    chat._llm = SimpleNamespace(invoke=lambda _: SimpleNamespace(text=" ", usage_metadata=None))
    with pytest.raises(LlmError):
        chat.complete("s", "u")


@pytest.fixture
def fake_openai(monkeypatch):
    """OpenAI 대신 이 PC의 가짜 주소로 보낸다. 진짜 라이브러리가 만드는 오류를 그대로 받기 위해서다."""
    reply = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            sleep(reply.get("wait", 0))
            body = json.dumps({"error": {"message": "secret detail", "type": "x", "code": reply["code"]}}).encode()
            try:
                self.send_response(reply["status"])
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except OSError:
                pass   # 시간 초과로 먼저 끊은 경우

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    Thread(target=server.serve_forever, daemon=True).start()
    for name in ("OPENAI_API_BASE", "OPENAI_BASE_URL"):
        monkeypatch.setenv(name, f"http://127.0.0.1:{server.server_port}/v1")
    monkeypatch.setattr(settings, "LLM_MAX_RETRIES", 0)
    yield reply
    server.shutdown()
    server.server_close()


def _codes():
    out = []
    for call in (lambda: OpenAIChat("test-only").complete("s", "u"), lambda: OpenAIEmbedder("test-only").embed_query("a")):
        with pytest.raises(LlmError) as e:
            call()
        assert "secret" not in str(e.value)
        out.append(e.value.code)
    assert all(c in MESSAGES for c in out)
    return out


@pytest.mark.parametrize("status, code, want", [
    (401, "invalid_api_key", "llm_key_rejected"), (429, "insufficient_quota", "llm_quota"),
    (429, "rate_limit_exceeded", "llm_rate_limited"), (404, "model_not_found", "llm_model_unavailable"),
    (403, "forbidden", "llm_model_unavailable"), (500, None, "llm_failed"), (400, "bad", "llm_failed")])
def test_reason_comes_from_the_real_library(fake_openai, status, code, want):
    fake_openai.update(status=status, code=code)
    assert _codes() == [want, want]


def test_timeout_and_offline(fake_openai, monkeypatch):
    fake_openai.update(status=500, code=None, wait=1.0)
    monkeypatch.setattr(settings, "LLM_TIMEOUT_SECONDS", 0.2)
    assert _codes() == ["llm_timeout"] * 2
    for name in ("OPENAI_API_BASE", "OPENAI_BASE_URL"):
        monkeypatch.setenv(name, "http://127.0.0.1:9/v1")   # 아무도 듣지 않는 포트
    monkeypatch.setattr(settings, "LLM_TIMEOUT_SECONDS", 10)
    assert _codes() == ["llm_offline"] * 2
