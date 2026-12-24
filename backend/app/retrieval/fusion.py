"""
무엇: 여러 순위를 하나로 합치는 부품(RRF)
하는 일: 순위마다 1 / (60 + 순위)를 더한다. 단위가 다른 점수 대신 순위만 쓴다
근거: 노트북 셀 48
이력: 2026-12-24 처음 만듦
"""
from collections import defaultdict
from collections.abc import Iterable, Sequence


def rrf(rankings: Iterable[Sequence[int]], c: int = 60) -> list[int]:
    score: dict[int, float] = defaultdict(float)
    for ranking in rankings:
        for rank, i in enumerate(ranking, start=1):
            score[i] += 1 / (c + rank)
    return sorted(score, key=lambda i: -score[i])
