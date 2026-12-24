"""
무엇: OpenAI를 부르는 유일한 곳
하는 일: 답변 모델과 임베딩을 domain의 약속에 맞춘다
근거: docs/02-architecture.md "비기능 요구", 노트북 셀 8·45
이력: 2026-12-24 처음 만듦
"""
from collections.abc import Sequence

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from app.config import settings
from app.domain.models import LlmReply
from app.domain.ports import LlmError


def _call(fn, *args):
    """OpenAI의 오류를 종류 이름만 남긴 LlmError로 바꾼다."""
    try:
        return fn(*args)
    except Exception as e:
        raise LlmError(type(e).__name__) from None


class OpenAIChat:
    def __init__(self, api_key: str, model: str = settings.CHAT_MODEL):
        self.model = model
        self._llm = ChatOpenAI(model=model, api_key=api_key, temperature=0, timeout=settings.LLM_TIMEOUT_SECONDS,
                               max_retries=settings.LLM_MAX_RETRIES)

    def complete(self, system: str, user: str) -> LlmReply:
        msg = _call(self._llm.invoke, [SystemMessage(system), HumanMessage(user)])
        if not msg.text.strip():
            raise LlmError("EmptyReply")
        usage = msg.usage_metadata or {}
        return LlmReply(text=msg.text, input_tokens=usage.get("input_tokens"),
                        output_tokens=usage.get("output_tokens"))


class OpenAIEmbedder:
    def __init__(self, api_key: str, model: str = settings.EMBED_MODEL):
        self.model = model
        self._emb = OpenAIEmbeddings(model=model, api_key=api_key, timeout=settings.LLM_TIMEOUT_SECONDS,
                                     max_retries=settings.LLM_MAX_RETRIES)

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return _call(self._emb.embed_documents, list(texts))

    def embed_query(self, text: str) -> list[float]:
        return _call(self._emb.embed_query, text)
