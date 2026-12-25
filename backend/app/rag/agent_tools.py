"""
무엇: Agentic RAG가 쓰는 도구 4개
하는 일: 자료 안에서 찾고 읽기만 한다. 파일을 고치거나 밖으로 보내는 도구는 두지 않는다
근거: docs/decisions/0012-self-judging-limits.md, docs/07-security.md
이력: 2026-12-25 처음 만듦
"""
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from app.config import settings
from app.domain.models import Chunk, ChunkEvidence, Document, FactEvidence, WebEvidence
from app.rag.prompts import tidy
from app.rag.web_session import WebSession, web_text
from app.retrieval.bm25 import Bm25Search
from app.retrieval.graph_search import GraphSearch
from app.retrieval.movie_schema import RELATION_LABELS
from app.retrieval.vector import VectorSearch

CHUNKS_PER_SEARCH = 3
# 도구를 5번 써도 답변 단계의 근거 한도(12,000자) 안에 들게 한다
MAX_OUTPUT_CHARS = 2300


@dataclass
class Found:
    """질문 하나를 푸는 동안 모은 근거. 질문마다 새로 만든다."""
    chunks: list[ChunkEvidence] = field(default_factory=list)
    facts: list[FactEvidence] = field(default_factory=list)
    web: list[WebEvidence] = field(default_factory=list)
    seen_chunks: set[int] = field(default_factory=set)

    @property
    def evidence(self) -> list:
        return [*self.chunks, *self.facts, *self.web]


@dataclass(frozen=True)
class Tool:
    title: str        # 화면에 보여 줄 이름
    description: str  # LLM에게 알려 줄 설명
    run: Callable[[str, Found], tuple[str, str]]   # (LLM이 읽을 글, 화면에 보여 줄 한 줄)


class AgentTools:
    def __init__(self, documents: Sequence[Document], chunks: Sequence[Chunk], vector: VectorSearch, bm25: Bm25Search,
                 graph: GraphSearch | None):
        self._documents = {d.title: d for d in documents}
        self._chunks, self._vector, self._bm25, self._graph = chunks, vector, bm25, graph
        self.all: dict[str, Tool] = {
            "vector_search": Tool("뜻으로 찾기", "뜻이 가까운 글을 찾는다. input: 찾을 내용을 쓴 문장", self._by_meaning),
            "word_search": Tool("단어로 찾기", "낱말이 그대로 든 글을 찾는다. 이름이나 제목에 좋다. input: 낱말들", self._by_word),
        }
        # 관계 그래프가 없는 자료에는 이 도구를 보여 주지 않는다
        if graph:
            self.all["graph_search"] = Tool("관계 찾기", "이름 하나에 이어진 감독, 출연, 장르, 배경, 수상, 제작 관계를 본다. 개봉 연도는 없다. "
                                            "input: 영화, 사람, 장르 등의 이름 하나", self._by_relation)
        self.all["read_document"] = Tool("문서 읽기", "문서 하나의 앞부분을 읽는다. input: 앞의 결과에 나온 문서 제목", self._read)

    def _add_chunks(self, ranking: Sequence[int], label: str, found: Found) -> tuple[str, str]:
        # 이미 본 글은 빼서, 다시 찾을 때마다 새 글이 나오게 한다
        ids = [i for i in ranking if i not in found.seen_chunks][:CHUNKS_PER_SEARCH]
        lines = []
        for i in ids:
            c = self._chunks[i]
            found.seen_chunks.add(i)
            found.chunks.append(ChunkEvidence(c.title, c.text, len(found.chunks) + 1, label))
            lines.append(f"[{c.title}] {tidy(c.text, settings.CHUNK_CHARS_IN_PROMPT)}")
        titles = ", ".join(dict.fromkeys(self._chunks[i].title for i in ids))
        return "\n\n".join(lines) or "새로 나온 글이 없다", titles or "새로 나온 글이 없어요"

    def _by_meaning(self, text: str, found: Found) -> tuple[str, str]:
        return self._add_chunks(self._vector.ranking(text)[0], "뜻으로 찾기", found)

    def _by_word(self, text: str, found: Found) -> tuple[str, str]:
        return self._add_chunks(self._bm25.matches(text), "단어로 찾기", found)

    def _by_relation(self, text: str, found: Found) -> tuple[str, str]:
        seeds = self._graph.find_seeds(text)[:1]
        if not seeds:
            return "그래프에 없는 이름이다", "그래프에 없는 이름이에요"
        lines, size, count = [], 0, 0
        for f in self._graph.collect(seeds, radius=1):
            props = f" {f.props}" if f.props else ""
            line = f"{f.head} -{RELATION_LABELS[f.relation]}-> {f.tail}{props} <출처:{','.join(f.sources[:2])}>"
            if size + len(line) + 1 > MAX_OUTPUT_CHARS:
                break
            lines.append(line)
            size += len(line) + 1
            count += 1
            if f not in found.facts:
                found.facts.append(f)
        return "\n".join(lines), f"{seeds[0]}에 이어진 관계 {count}개"

    def _read(self, text: str, found: Found) -> tuple[str, str]:
        # 제목 목록에서만 찾는다. 파일 경로로 쓰지 않는다
        title = text.strip().strip("[]《》\"'")
        close = [t for t in self._documents if re.sub(r"\s*\([^)]*\)$", "", t) == title]
        doc = self._documents.get(title) or (self._documents[close[0]] if len(close) == 1 else None)
        if doc is None:
            return "그런 제목의 문서가 없다", "그런 제목의 문서가 없어요"
        body = tidy(doc.text, MAX_OUTPUT_CHARS)
        found.chunks.append(ChunkEvidence(doc.title, body, len(found.chunks) + 1, "문서 읽기"))
        return f"[{doc.title}] {body}", f"{doc.title}의 앞 {len(body):,}자"


def web_tool(session: WebSession) -> Tool:
    """웹 검색을 켰을 때만 도구 목록에 더한다."""
    def run(text: str, found: Found) -> tuple[str, str]:
        result = session.search(text)
        if result.evidence is None:
            return result.shown, result.shown
        found.web.append(result.evidence)
        return web_text(result.evidence)[:MAX_OUTPUT_CHARS], result.shown

    return Tool("웹에서 찾기", f"인터넷에서 찾는다. 위의 도구로 자료 안을 먼저 찾고, 자료에 없는 사실일 때만 쓴다. 최대 {session.left}번. "
                "input: 짧은 검색어", run)
