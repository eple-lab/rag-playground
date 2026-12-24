"""
무엇: 청크를 근거로 쓰는 RAG들의 공통 틀
하는 일: 찾기는 방식마다 다르게, 답변과 시간 재기는 똑같이 한다
근거: docs/decisions/0008-one-change-from-naive.md, 노트북 셀 128
이력: 2026-12-24 처음 만듦
"""
from abc import ABC, abstractmethod
from time import perf_counter

from app.domain.models import ChunkEvidence, RagInfo, RagResult, Step
from app.domain.ports import ChatModel
from app.rag.answering import answer, chunk_context


def ms_since(start: float) -> int:
    return round((perf_counter() - start) * 1000)


class ChunkRag(ABC):
    info: RagInfo

    def __init__(self, chat: ChatModel):
        self._chat = chat

    @abstractmethod
    def find(self, question: str) -> tuple[list[ChunkEvidence], list[Step]]:
        """(근거 청크, 거친 단계)"""

    def run(self, question: str) -> RagResult:
        start = perf_counter()
        evidence, steps = self.find(question)
        search_ms = ms_since(start)
        context = chunk_context(evidence)
        reply = answer(self._chat, question, context)
        return RagResult(answer=reply.text, status="ok", evidence=evidence,
                         steps=[*steps, Step("synthesize", "답변 쓰기", self._chat.model)], context=context, llm_calls=1,
                         search_ms=search_ms, elapsed_ms=ms_since(start),
                         input_tokens=reply.input_tokens, output_tokens=reply.output_tokens)
