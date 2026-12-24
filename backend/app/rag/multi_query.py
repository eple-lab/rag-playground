"""
무엇: 쿼리 확장 RAG (Multi-Query)
하는 일: 역할이 다른 검색어 3개(다른 낱말, 먼저 알아야 할 사실, 핵심어)를 만들어 원래 질문과 함께 찾고, 네 순위를 합친다
근거: docs/10-rag-methods.md 3번. RAG-Fusion(arXiv 2402.03367)의 질문 만들기 + RRF.
      논문은 질문 수와 원래 질문 포함 여부를 정해 두지 않아, 3개 + 원래 질문으로 정했다
이력: 2026-12-24 처음 만듦 / 2026-12-25 표현만 바꾸던 지시문을 역할을 나누는 것으로 바꿈(평가 기록)
"""
import re
from collections.abc import Sequence

from app.config import settings
from app.domain.models import Chunk, ChunkEvidence, RagInfo, Step
from app.domain.ports import ChatModel
from app.rag.chunk_rag import ChunkRag
from app.retrieval.fusion import rrf
from app.retrieval.vector import VectorSearch

COUNT = 3
MAX_CHARS = 200

PROMPT = """너는 한국 영화 문서를 찾는 검색어를 만든다. 문서는 영화, 인물, 회사, 시상식을 다룬 위키백과 글이다.
사용자의 질문으로 서로 다른 역할의 검색어를 3개 써라.
첫째 줄: 같은 뜻을 질문에 없는 낱말로 바꿔 묻는 질문. 어미나 조사만 바꾸지 마라.
둘째 줄: 답하기 전에 먼저 알아야 할 사실을 묻는 질문. 예를 들어 "소설 A를 쓴 작가의 다른 책"이라면 "소설 A의 작가는 누구인가"이다. 먼저 알아야 할 것이 없으면 찾는 대상의 특징을 묻는다.
셋째 줄: 답이 적힌 문서에 나올 법한 핵심어를 늘어놓은 짧은 구.
- 묻는 대상과 조건(연도, 장르 등)을 바꾸지 마라. 질문에 없는 작품이나 사람 이름을 새로 넣지 마라.
- 질문에 답하지 마라.
- 한 줄에 하나씩, 번호나 설명 없이 검색어만 써라."""

_BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])?\s*")


def parse_queries(text: str, question: str) -> list[str]:
    out: list[str] = []
    for line in text.splitlines():
        q = _BULLET.sub("", line).strip().strip("\"'").strip()
        if 1 < len(q) <= MAX_CHARS and q != question and q not in out:
            out.append(q)
    return out[:COUNT]


class MultiQueryRag(ChunkRag):
    info = RagInfo(id="multi_query", name="쿼리 확장", group="검색 품질", summary="질문을 여러 표현으로 바꿔 함께 찾아요.",
                   min_llm_calls=2, max_llm_calls=2, needs_vectors=("chunk",))

    def __init__(self, chunks: Sequence[Chunk], vector: VectorSearch, chat: ChatModel):
        super().__init__(chunks, chat)
        self._vector = vector

    def find(self, question: str, chat: ChatModel) -> tuple[list[ChunkEvidence], list[Step]]:
        queries = parse_queries(chat.complete(PROMPT, question).text, question)
        k = settings.TOP_K
        rankings = [r for r, _ in self._vector.rankings([question, *queries])]
        top = rrf(rankings)[:k]
        names = ["원래 질문", *(f"바꾼 질문 {n}" for n in range(1, len(queries) + 1))]
        evidence = []
        for rank, i in enumerate(top, start=1):
            found_by = [name for name, r in zip(names, rankings) if i in r[:k]]
            evidence.append(self._evidence(i, rank, "찾은 질문: " + ", ".join(found_by) if found_by else "여러 질문에서 고르게 가까움",
                                           ranks=[r.index(i) + 1 for r in rankings]))
        new = sum(i not in rankings[0][:k] for i in top)
        rewritten = "\n".join(f"{n}. {q}" for n, q in enumerate(queries, start=1))
        return evidence, [
            Step("rewrite", "질문 바꾸기", rewritten or "쓸 만한 질문을 만들지 못해 원래 질문만 썼어요"),
            Step("vector_search", f"질문 {len(rankings)}개로 찾기", f"원래 질문만으로는 {k}위 안에 없던 청크 {new}개가 들어왔어요"),
            Step("fusion", "순위 합치기", f"{len(rankings)}개 순위를 합쳐 {len(evidence)}개")]
