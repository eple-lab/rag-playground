"""
무엇: 순위 합치기(RRF)의 계산식을 지키는 테스트
하는 일: 1 / (60 + 순위)에서 60이나 시작 순위가 1만 달라져도 순서가 뒤집히는 경우를 본다
근거: 일부러 망가뜨리기 검사(2026-12-24)에서 "순위를 0부터 세기"를 원본 비교 테스트가 놓쳤다
이력: 2026-12-24 처음 만듦
"""
from app.retrieval.fusion import rrf


def _ranking(size: int, placed: dict[int, int]) -> list[int]:
    """placed = {번호: 순위(1부터)}. 나머지 자리는 다른 번호로 채운다."""
    filler = iter(range(100, 100 + size))
    at = {rank: i for i, rank in placed.items()}
    return [at.get(rank) or next(filler) for rank in range(1, size + 1)]


def test_order_depends_on_exact_formula():
    a, b = 1, 2
    # 1/62 + 1/74 < 1/66 + 1/69 이지만, 분모가 1씩 작으면 부등호가 뒤집힌다
    merged = rrf([_ranking(14, {a: 2, b: 6}), _ranking(14, {a: 14, b: 9})])
    assert merged.index(b) < merged.index(a)
