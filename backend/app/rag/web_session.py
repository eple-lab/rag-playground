"""
무엇: 질문 하나 동안의 웹 검색
하는 일: 횟수를 지키고, 비용을 함께 세고, 수상한 글이 든 결과는 버린다. 실패해도 질문은 계속하게 한다
근거: docs/decisions/0012-self-judging-limits.md, docs/07-security.md "프롬프트 인젝션 방어"
이력: 2026-12-25 처음 만듦
"""
from dataclasses import dataclass

from app.domain.models import Finding, WebEvidence
from app.domain.ports import LlmError, WebSearch
from app.rag.content_check import suspicious
from app.rag.llm_json import short_text
from app.rag.metered import MeteredChat

MAX_QUERY = 100   # 자료의 글이 검색어로 길게 새어 나가지 않게 한다


@dataclass(frozen=True)
class WebResult:
    evidence: WebEvidence | None
    shown: str   # 화면에 보여 줄 한 줄


class WebSession:
    def __init__(self, web: WebSearch | None, limit: int, meter: MeteredChat):
        self._web, self._limit, self._meter = web, limit, meter
        self.count = 0
        self.findings: list[Finding] = []

    @property
    def left(self) -> int:
        return self._limit - self.count if self._web else 0

    def search(self, query: str) -> WebResult:
        query = short_text(query, MAX_QUERY)
        if not query or self.left <= 0:
            return WebResult(None, "웹 검색을 더 할 수 없어요")
        self.count += 1
        self._meter.calls += 1
        try:
            reply = self._web.search(query)
        except LlmError:
            return WebResult(None, "웹 검색에 실패해 자료 안에서만 찾아요")
        self._meter.add_tokens(reply.input_tokens, reply.output_tokens)
        source = ", ".join(s.url for s in reply.sources) or f"웹 검색: {query}"
        found = [Finding(source[:500], kind, snippet) for part in (reply.text, *(s.title for s in reply.sources))
                 for kind, snippet in suspicious(part)]
        if found:
            self.findings += found
            return WebResult(None, "수상한 지시문이 든 결과라 버렸어요. 출처를 기록했어요")
        titles = ", ".join(s.title for s in reply.sources) or "출처 주소 없음"
        return WebResult(WebEvidence(query, reply.text, reply.sources, reply.searched_on), titles)


def web_text(e: WebEvidence) -> str:
    """LLM에 넘길 글."""
    urls = "\n".join(f"출처: {s.title} {s.url}" for s in e.sources)
    return f"[웹 검색: {e.query}] 찾은 날: {e.searched_on}\n{e.text}\n{urls}".strip()
