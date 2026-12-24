"""
무엇: OpenAI 연결 코드의 오류 처리 테스트. 실제로 부르지는 않는다
하는 일: 실패했을 때 키가 담긴 원문 메시지가 새지 않는지 본다
근거: docs/07-security.md "지킬 것"
이력: 2026-12-24 처음 만듦
"""
from types import SimpleNamespace

import pytest

from app.adapters.openai_client import OpenAIChat, OpenAIEmbedder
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
