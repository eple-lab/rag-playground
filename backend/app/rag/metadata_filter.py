"""
무엇: 메타데이터 필터링 RAG
하는 일: LLM이 질문에서 조건을 뽑고, 조건에 맞는 문서 안에서만 찾는다
근거: docs/10-rag-methods.md 5번
이력: 2026-12-24 처음 만듦
"""
import json
import re
from collections.abc import Mapping, Sequence

from app.config import settings
from app.domain.models import Chunk, ChunkEvidence, RagInfo, Step
from app.domain.ports import ChatModel
from app.rag.chunk_rag import ChunkRag
from app.retrieval.metadata import Condition, DocMeta
from app.retrieval.movie_schema import TYPE_LABELS
from app.retrieval.vector import VectorSearch

PROMPT = """한국 영화 위키백과 문서를 찾기 전에, 질문에서 문서를 거를 조건을 뽑아라.
문서 종류: Film(영화 작품), Person(감독, 배우), Organization(회사), Award(시상식, 영화제)

JSON 하나로만 답하라:
{"kind": 종류 또는 null, "year_from": 개봉 연도 시작 또는 null, "year_to": 개봉 연도 끝 또는 null, "keywords": [장르나 시대 배경 낱말, 최대 2개]}

- kind는 답이 적혀 있을 문서의 종류다. 여러 종류를 함께 읽어야 하면 null로 둔다.
- 연도는 질문에 개봉 시기가 있을 때만 쓴다. "2010년대"는 2010과 2019다.
- keywords는 질문에 나온 장르(미스터리, 스릴러)나 시대 배경(조선)만 쓴다. 영화 제목과 사람 이름은 넣지 않는다.
- 확실하지 않은 조건은 null이나 빈 목록으로 둔다. 잘못 거르면 정답이 사라진다."""


def parse_condition(text: str) -> Condition:
    """LLM의 답은 믿지 않고 하나씩 검사한다. 이상한 값은 그 조건만 버린다."""
    found = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        raw = json.loads(found[0]) if found else {}
    except ValueError:
        return Condition()

    def year(name: str) -> int | None:
        v = raw.get(name)
        return v if isinstance(v, int) and 1900 <= v <= 2100 else None

    kind = raw.get("kind")
    start, end = year("year_from"), year("year_to")
    if start and end and start > end:
        start = end = None
    words = raw.get("keywords")
    keywords = [w.strip() for w in words if isinstance(w, str) and 1 < len(w.strip()) <= 20] if isinstance(words, list) else []
    return Condition(kind if isinstance(kind, str) and kind in TYPE_LABELS else None, start, end, tuple(dict.fromkeys(keywords))[:2])


def describe(c: Condition) -> str:
    parts = []
    if c.kind:
        parts.append(f"종류: {TYPE_LABELS[c.kind]}")
    if c.uses_year:
        parts.append(f"개봉: {c.year_from or ''}~{c.year_to or ''}년")
    if c.keywords:
        parts.append(f"분류 태그: {', '.join(c.keywords)}")
    return " / ".join(parts) or "뽑은 조건이 없어요. 전체에서 찾아요"


class MetadataRag(ChunkRag):
    info = RagInfo(id="metadata", name="메타데이터", group="검색 품질", summary="문서 종류나 개봉 연도로 먼저 거르고 찾아요.",
                   min_llm_calls=2, max_llm_calls=2, needs_vectors=("chunk",))

    def __init__(self, chunks: Sequence[Chunk], metadata: Mapping[str, DocMeta], vector: VectorSearch, chat: ChatModel):
        super().__init__(chunks, chat)
        self._metadata, self._vector = metadata, vector

    def find(self, question: str, chat: ChatModel) -> tuple[list[ChunkEvidence], list[Step]]:
        condition = parse_condition(chat.complete(PROMPT, question).text)
        steps = [Step("condition", "조건 뽑기", describe(condition))]
        kept = {t for t, m in self._metadata.items() if condition.allows(m)}
        if not condition.empty:
            detail = f"문서 {len(self._metadata)}건 중 {len(kept)}건이 남았어요"
            unknown = sum(m.year is None for m in self._metadata.values() if condition.kind in (None, m.kind) and m.kind == "Film")
            if condition.uses_year and unknown:
                detail += f". 개봉 연도를 모르는 영화 {unknown}건은 빠졌어요"
            if not kept:
                detail = "조건에 맞는 문서가 없어서, 조건 없이 다시 찾았어요"
                kept = set(self._metadata)
            steps.append(Step("filter", "문서 거르기", detail))
        ranking, sims = self._vector.ranking(question)
        before = {i: r for r, i in enumerate(ranking, start=1)}
        top = [i for i in ranking if self._chunks[i].title in kept][:settings.TOP_K]
        evidence = [self._evidence(i, rank, f"유사도 {sims[i]:.2f} · 거르기 전 {before[i]}위", unfiltered_rank=before[i])
                    for rank, i in enumerate(top, start=1)]
        return evidence, [*steps, Step("vector_search", "남은 문서에서 찾기", f"청크 {len(evidence)}개")]
