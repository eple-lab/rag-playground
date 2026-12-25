"""
무엇: 질문 하나에 쓴 LLM 호출과 토큰을 세는 답변 모델
하는 일: 원래 모델을 감싸 부를 때마다 센다. 질문마다 새로 만들어 동시에 실행해도 섞이지 않는다
근거: docs/05-data-model.md의 llm_calls, 토큰 칸
이력: 2026-12-24 처음 만듦. LLM을 여러 번 부르는 RAG가 생겨서다
"""
from app.domain.models import LlmReply
from app.domain.ports import ChatModel


class MeteredChat:
    def __init__(self, chat: ChatModel):
        self._chat = chat
        self.model = chat.model
        self.calls = 0
        self.input_tokens: int | None = None
        self.output_tokens: int | None = None

    def complete(self, system: str, user: str) -> LlmReply:
        self.calls += 1
        reply = self._chat.complete(system, user)
        self.add_tokens(reply.input_tokens, reply.output_tokens)
        return reply

    def add_tokens(self, read: int | None, written: int | None) -> None:
        if read is not None:
            self.input_tokens = (self.input_tokens or 0) + read
        if written is not None:
            self.output_tokens = (self.output_tokens or 0) + written
