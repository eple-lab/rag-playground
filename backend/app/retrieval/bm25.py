"""
무엇: 단어 검색(BM25) 부품
하는 일: 질문과 겹치는 단어로 모든 청크의 순위를 매긴다
근거: 노트북 셀 42. 탭으로는 쓰지 않고 하이브리드의 부품으로 쓴다(D-0007)
이력: 2026-12-24 처음 만듦 / 2026-12-25 자료마다 낱말 나누는 방법을 고를 수 있게 함(D-0021)
"""
import re
from collections.abc import Callable, Sequence

from rank_bm25 import BM25Okapi

from app.domain.models import Chunk

_WORD = re.compile(r"[0-9A-Za-z가-힣]+")
_RUN = re.compile(r"[0-9A-Za-z]+|[가-힣]+")


def split_words(text: str) -> list[str]:
    """원본 노트북의 방법. 조사가 붙은 채로 한 낱말이 된다."""
    return _WORD.findall(text)


def split_pieces(text: str) -> list[str]:
    """영문·숫자는 소문자 낱말로, 한글은 두 글자씩 겹쳐 자른다.

    "SQLite에"에서 "sqlite"를 찾고, "저장하기로"와 "저장한다"가 "저장"에서 만난다.
    """
    out = []
    for run in _RUN.findall(text):
        if run[0] < "가" or len(run) == 1:
            out.append(run.lower())
        else:
            out += [run[i:i + 2] for i in range(len(run) - 1)]
    return out


class Bm25Search:
    def __init__(self, chunks: Sequence[Chunk], split: Callable[[str], list[str]] = split_words):
        self._split = split
        words = [split(c.text) for c in chunks]
        self._index = BM25Okapi(words)
        self._words = [set(w) for w in words]

    def ranking(self, question: str) -> list[int]:
        """청크 번호를 점수가 높은 순서로. 점수가 같으면 앞 번호가 먼저다."""
        scores = self._index.get_scores(self._split(question))
        return sorted(range(len(scores)), key=lambda i: -scores[i])

    def matches(self, question: str) -> list[int]:
        """겹치는 낱말이 있는 청크만, 점수가 높은 순서로."""
        # 점수로 거르지 않는다. 자료가 적으면 낱말이 겹쳐도 점수가 0 이하일 수 있다
        asked = set(self._split(question))
        return [i for i in self.ranking(question) if asked & self._words[i]]
