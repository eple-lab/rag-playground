"""
무엇: OpenAI 대신 쓰는 가짜 임베딩과 가짜 답변 모델
하는 일: 같은 글에는 늘 같은 값을 돌려줘, 비용 없이 검색 결과를 비교하게 한다
근거: docs/08-test-plan.md "원칙"
이력: 2026-12-24 처음 만듦
"""
import zlib

import numpy as np

from app.domain.models import LlmReply

DIM = 256


def fake_vector(text: str) -> list[float]:
    """두 글자씩 잘라 칸에 세어 넣는다. 겹치는 글자가 많을수록 벡터가 가까워진다."""
    v = np.full(DIM, 0.01)
    for a, b in zip(text, text[1:]):
        v[zlib.crc32((a + b).encode()) % DIM] += 1.0
    return v.tolist()


class FakeEmbedder:
    model = "fake"

    def embed_documents(self, texts):
        return [fake_vector(t) for t in texts]

    def embed_query(self, text):
        return fake_vector(text)


class FakeChat:
    model = "fake"

    def __init__(self, text="가짜 답변"):
        self.text = text
        self.calls: list[tuple[str, str]] = []
        self.replies: list[str] = []   # 먼저 돌려줄 답. 다 쓰면 text를 돌려준다

    def complete(self, system, user):
        self.calls.append((system, user))
        return LlmReply(text=self.replies.pop(0) if self.replies else self.text, input_tokens=10, output_tokens=5)
