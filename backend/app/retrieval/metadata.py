"""
무엇: 문서의 종류, 개봉 연도, 분류 태그로 거르는 부품
하는 일: 문서 맨 위의 "분류:" 줄에서 정보를 뽑고, 조건에 맞는 문서를 고른다
근거: docs/05-data-model.md "메타데이터"
이력: 2026-12-24 처음 만듦
"""
import re
from collections.abc import Iterable
from dataclasses import dataclass

from app.domain.models import Document

_YEAR = re.compile(r"(?<!\d)(\d{4})년 영화")


@dataclass(frozen=True)
class DocMeta:
    kind: str
    year: int | None
    tags: str


@dataclass(frozen=True)
class Condition:
    kind: str | None = None
    year_from: int | None = None
    year_to: int | None = None
    keywords: tuple[str, ...] = ()

    @property
    def empty(self) -> bool:
        return self == Condition()

    @property
    def uses_year(self) -> bool:
        return self.year_from is not None or self.year_to is not None

    def allows(self, m: DocMeta) -> bool:
        if self.kind is not None and m.kind != self.kind:
            return False
        if self.uses_year and (m.year is None or m.year < (self.year_from or 0) or m.year > (self.year_to or 9999)):
            return False
        return all(k in m.tags for k in self.keywords)


def read_metadata(documents: Iterable[Document]) -> dict[str, DocMeta]:
    out = {}
    for d in documents:
        tags = next((x for x in d.text.splitlines() if x.startswith("분류:")), "").removeprefix("분류:")
        year = _YEAR.search(tags)
        out[d.title] = DocMeta(d.kind, int(year[1]) if year else None, tags)
    return out
