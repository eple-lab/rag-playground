"""
무엇: 뜻 검색(벡터) 부품
하는 일: 질문과 청크의 코사인 유사도로 모든 청크의 순위를 매긴다
근거: 노트북 셀 45
이력: 2026-12-24 처음 만듦
"""
from collections.abc import Sequence

import numpy as np

from app.domain.ports import Embedder


class VectorSearch:
    def __init__(self, vectors, embedder: Embedder):
        arr = np.asarray(vectors, dtype=float)
        # 길이를 1로 맞추면 내적이 곧 코사인 유사도다
        self._vectors = arr / np.linalg.norm(arr, axis=1, keepdims=True)
        self._embedder = embedder

    def ranking(self, question: str) -> tuple[list[int], np.ndarray]:
        """(청크 번호를 가까운 순서로, 청크 번호별 유사도)"""
        return self._rank(self._embedder.embed_query(question))

    def rankings(self, texts: Sequence[str]) -> list[tuple[list[int], np.ndarray]]:
        """글 여러 개를 임베딩 호출 한 번으로 찾는다."""
        return [self._rank(v) for v in self._embedder.embed_documents(texts)]

    def _rank(self, vector: Sequence[float]) -> tuple[list[int], np.ndarray]:
        q = np.asarray(vector, dtype=float)
        sims = self._vectors @ (q / np.linalg.norm(q))
        return [int(i) for i in np.argsort(-sims)], sims
