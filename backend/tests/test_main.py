"""
무엇: 서버를 켤 때의 안전 설정 테스트
하는 일: 이 PC에서만 열리는지, 질문을 외부 추적 서비스로 보내지 않는지 본다
근거: docs/07-security.md "지킬 것"
이력: 2026-12-24 처음 만듦
"""
import os

from app import main as entry
from app.config import settings


def test_server_is_local_and_tracing_is_off(monkeypatch, tmp_path):
    started = {}
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGCHAIN_TRACING_V2", "true")
    monkeypatch.setattr(entry, "load_dotenv", lambda *a, **k: None)
    monkeypatch.setattr(entry, "load_libraries", lambda: [])
    monkeypatch.setattr(entry, "create_app", lambda libraries, logs: "app")
    monkeypatch.setattr(settings, "log_db_path", lambda: tmp_path / "log.db")
    monkeypatch.setattr(entry.uvicorn, "run", lambda app, **kw: started.update(kw))
    entry.main()
    assert started["host"] == "127.0.0.1"
    assert os.environ["LANGSMITH_TRACING"] == os.environ["LANGCHAIN_TRACING_V2"] == "false"


def test_blank_key_means_no_key(monkeypatch, documents):
    monkeypatch.setenv("OPENAI_API_KEY", "   ")
    assert [x.api_key_ready for x in entry.load_libraries()] == [False, False]
