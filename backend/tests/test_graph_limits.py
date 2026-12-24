"""
무엇: 원본 질문으로는 지나지 않는 길을 작은 그래프로 보는 테스트
하는 일: 끝까지 관계가 없을 때 멈추는지, 벡터가 없을 때 GraphRAG만 남는지 본다
근거: docs/08-test-plan.md T-11
이력: 2026-12-24 처음 만듦
"""
from app.assembly import build_rags
from app.domain.models import Triple
from app.rag.graph import NO_EVIDENCE
from app.retrieval.corpus import Corpus
from tests.fakes import FakeChat, FakeEmbedder

TRIPLES = [Triple("작은영화", "Film", "HAS_GENRE", "스릴러", "Genre", {}, "문서")]


def test_t11_stops_without_llm_when_relation_never_appears():
    chat = FakeChat()
    result = build_rags(Corpus.build([], TRIPLES), {}, FakeEmbedder(), chat)["graph"].run("작은영화의 감독은 누구야?")
    assert [s.name for s in result.steps] == ["route", "find_seeds", "expand", "deepen", "expand", "deepen", "expand",
                                              "build_context", "synthesize"]
    assert result.evidence and result.context
    assert (result.answer, result.status, result.llm_calls) == (NO_EVIDENCE, "no_evidence", 0)
    assert "연출" in result.steps[-1].detail
    assert chat.calls == []


def test_only_graph_is_available_without_vectors():
    assert list(build_rags(Corpus.build([], TRIPLES), {}, FakeEmbedder(), FakeChat())) == ["graph"]
