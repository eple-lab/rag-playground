"""
무엇: 모든 RAG가 함께 쓰는 답변 단계
하는 일: 찾은 근거를 구분 표시로 감싸 LLM에 넘기고 답을 받는다
근거: 노트북 셀 114의 규칙 + docs/07-security.md "프롬프트 인젝션 방어"
이력: 2026-12-24 처음 만듦. 방어 지시문을 넣어 원본 프롬프트와 조금 다르다
"""
from collections.abc import Sequence
from dataclasses import replace

from app.config import settings
from app.domain.models import ChunkEvidence, LlmReply
from app.domain.ports import ChatModel
from app.rag.prompts import SAFETY_RULES, hide_marker, tidy, wrap_external

SYSTEM_PROMPT = """너는 한국 영화 위키 에이전트다. 주어진 '근거'만 사용해 한국어로 답하라.

[답변 규칙]
1. 근거로 확정할 수 없으면 반드시 '근거가 부족합니다' 라고만 답하라. 추측하지 마라.
2. 근거에 없는 작품, 인물, 시상식 이름을 쓰지 마라.
3. 추천 질문이면 근거가 뒷받침하는 작품만 고르고, 왜 추천하는지 근거를 들어 한 줄씩 설명하라. 개수를 채우려고 근거가 약한 작품을 넣지 마라.
4. 답 끝에 사용한 근거를 괄호로 표시하라.
5. 목록은 5줄 이내로 간결하게.

""" + SAFETY_RULES


def chunk_context(evidence: Sequence[ChunkEvidence], limit: int) -> str:
    return "\n\n".join(f"[{e.title}] {tidy(e.text, limit)}" for e in evidence)


def answer(chat: ChatModel, question: str, context: str, problem: str = "") -> LlmReply:
    """problem은 앞의 답에서 지적된 점. 자료를 읽은 LLM이 쓴 글이라 자료처럼 감싼다."""
    evidence = wrap_external(context[:settings.MAX_CONTEXT_CHARS])
    again = f"앞의 답에서 근거에 없다고 지적된 점이다. 이 내용을 빼고 다시 써라:\n{wrap_external(problem)}\n\n" if problem else ""
    reply = chat.complete(SYSTEM_PROMPT, f"근거:\n{evidence}\n\n{again}질문: {question}\n답변:")
    return replace(reply, text=hide_marker(reply.text))
