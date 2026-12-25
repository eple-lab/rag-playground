"""
무엇: 프로그램 전체가 함께 쓰는 자료의 모양
하는 일: 문서, 청크, 근거, 단계, 결과를 정의한다. 외부 라이브러리를 모른다
근거: docs/02-architecture.md "설계 원칙", docs/06-api.md
이력: 2026-12-24 처음 만듦
"""
from dataclasses import dataclass, field
from typing import Any, Literal

Status = Literal["ok", "no_evidence"]


@dataclass(frozen=True)
class Document:
    title: str
    kind: str
    text: str


@dataclass(frozen=True)
class Question:
    id: str
    kind: str
    text: str


@dataclass(frozen=True)
class Chunk:
    title: str
    text: str


@dataclass(frozen=True)
class Triple:
    head: str
    head_type: str
    relation: str
    tail: str
    tail_type: str
    props: dict[str, Any]
    source: str


@dataclass(frozen=True)
class ChunkEvidence:
    title: str
    text: str
    rank: int
    note: str = ""   # 화면에 그대로 보여 줄 짧은 설명. 예: 유사도 0.48
    highlight: str = ""   # 청크 안에서 실제로 맞은 부분. 없으면 빈 글
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class FactEvidence:
    head: str
    relation: str
    tail: str
    props: dict[str, Any]
    sources: tuple[str, ...]


@dataclass(frozen=True)
class WebSource:
    title: str
    url: str


@dataclass(frozen=True)
class WebReply:
    text: str
    sources: tuple[WebSource, ...]
    input_tokens: int | None
    output_tokens: int | None
    searched_on: str   # 찾은 날. 예: 2026-12-25


@dataclass(frozen=True)
class WebEvidence:
    query: str
    text: str
    sources: tuple[WebSource, ...]
    searched_on: str


@dataclass(frozen=True)
class Finding:
    """숨은 지시문으로 보이는 글. source는 문서 제목이나 웹 주소."""
    source: str
    kind: str
    snippet: str


@dataclass(frozen=True)
class Candidate:
    title: str
    score: float
    paths: tuple[str, ...]


@dataclass(frozen=True)
class Step:
    name: str
    title: str       # 화면에 그대로 보여 줄 이름
    detail: str


@dataclass(frozen=True)
class LlmReply:
    text: str
    input_tokens: int | None
    output_tokens: int | None


@dataclass(frozen=True)
class PromptVersion:
    """지시문의 한 판. texts는 {역할: 지시문}이고 안전 규칙은 들어 있지 않다."""
    id: str
    name: str
    note: str
    texts: dict[str, str]
    based_on: str | None = None   # 어느 판을 고친 것인지. 화면에서 바뀐 줄을 찾는 데 쓴다


@dataclass(frozen=True)
class RagInfo:
    id: str
    name: str
    group: str
    summary: str
    min_llm_calls: int
    max_llm_calls: int
    needs_vectors: tuple[str, ...]   # 필요한 벡터 묶음. chunk, child
    prompt_versions: tuple[PromptVersion, ...] = ()   # 고를 수 있는 판이 없으면 비운다
    default_version: str | None = None
    max_web_searches: int = 0   # 0이면 웹 검색을 쓰지 않는 RAG다

    def version(self, version_id: str | None) -> PromptVersion | None:
        """고른 판. 고르지 않았으면 기본 판. 없는 판이면 KeyError."""
        wanted = version_id or self.default_version
        if wanted is None:
            return None
        return {v.id: v for v in self.prompt_versions}[wanted]

    def texts(self, version_id: str | None) -> dict[str, str]:
        found = self.version(version_id)
        return found.texts if found else {}


@dataclass(frozen=True)
class RagResult:
    answer: str
    status: Status
    evidence: list[ChunkEvidence | FactEvidence | WebEvidence]
    steps: list[Step]
    context: str
    llm_calls: int
    search_ms: int
    elapsed_ms: int
    input_tokens: int | None = None
    output_tokens: int | None = None
    candidates: list[Candidate] = field(default_factory=list)
    limit_reached: bool = False
    web_searches: int = 0
    findings: list[Finding] = field(default_factory=list)   # 웹 결과에서 찾은 숨은 지시문
