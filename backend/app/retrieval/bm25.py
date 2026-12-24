"""
무엇: 단어 검색(BM25) 부품
하는 일: 질문과 겹치는 단어로 모든 청크의 순위를 매긴다
근거: 노트북 셀 42. 탭으로는 쓰지 않고 하이브리드의 부품으로 쓴다(D-0007)
이력: 2026-12-24 처음 만듦
"""
import re
from collections.abc import Sequence

from rank_bm25 import BM25Okapi

from app.domain.models import Chunk

_WORD = re.compile(r"[0-9A-Za-z가-힣]+")


class Bm25Search:
    def __init__(self, chunks: Sequence[Chunk]):
        self._index = BM25Okapi([_WORD.findall(c.text) for c in chunks])

    def ranking(self, question: str) -> list[int]:
        """청크 번호를 점수가 높은 순서로. 점수가 같으면 앞 번호가 먼저다."""
        scores = self._index.get_scores(_WORD.findall(question))
        return sorted(range(len(scores)), key=lambda i: -scores[i])
