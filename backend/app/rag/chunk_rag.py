"""
무엇: 청크를 근거로 쓰는 RAG들의 공통 틀
하는 일: 찾기는 방식마다 다르게, 답변과 시간·호출 수 재기는 똑같이 한다
근거: docs/decisions/0008-one-change-from-naive.md, 노트북 셀 128
이력: 2026-12-24 처음 만듦 / 2026-12-24 찾는 중에도 LLM을 쓸 수 있게 함
"""
from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from time import perf_counter

from app.config import settings
from app.domain.models import Chunk, ChunkEvidence, RagInfo, RagResult, Step
from app.domain.ports import ChatModel, WebSearch
from app.rag.answering import answer, chunk_context
from app.rag.metered import MeteredChat


def ms_since(start: float) -> int:
    return round((perf_counter() - start) * 1000)


class ChunkRag(ABC):
    info: RagInfo
    chars_in_prompt = settings.CHUNK_CHARS_IN_PROMPT

    def __init__(self, chunks: Sequence[Chunk], chat: ChatModel):
        self._chunks = chunks
        self._chat = chat

    @abstractmethod
    def find(self, question: str, chat: ChatModel, prompts: Mapping[str, str]) -> tuple[list[ChunkEvidence], list[Step]]:
        """(근거 청크, 거친 단계). 찾는 중에 LLM이 필요하면 받은 chat을 쓴다. prompts는 고른 판의 지시문이다."""

    def _evidence(self, i: int, rank: int, note: str = "", highlight: str = "", **extra) -> ChunkEvidence:
        c = self._chunks[i]
        return ChunkEvidence(c.title, c.text, rank, note, highlight, extra)

    def run(self, question: str, version: str | None = None, web: WebSearch | None = None) -> RagResult:
        start = perf_counter()
        chat = MeteredChat(self._chat)
        evidence, steps = self.find(question, chat, self.info.texts(version))
        search_ms = ms_since(start)
        context = chunk_context(evidence, self.chars_in_prompt)
        reply = answer(chat, question, context)
        return RagResult(answer=reply.text, status="ok", evidence=evidence,
                         steps=[*steps, Step("synthesize", "답변 쓰기", chat.model)], context=context,
                         llm_calls=chat.calls, search_ms=search_ms, elapsed_ms=ms_since(start),
                         input_tokens=chat.input_tokens, output_tokens=chat.output_tokens)
