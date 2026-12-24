"""
무엇: 옮긴 코드가 원본 노트북과 같은 결과를 내는지 보는 테스트
하는 일: 골든셋 13문항마다 찾은 청크, 그래프, 근거, 경로를 비교한다
근거: docs/08-test-plan.md T-01~T-05
이력: 2026-12-24 처음 만듦
"""
import re
from collections import Counter

import pytest

from app.domain.models import ChunkEvidence, FactEvidence
from app.rag.graph import ROUTE_TEXT


def _one_line(text):
    return re.sub(r"\s+", " ", text)


def test_questions_and_chunks_match(original, questions, chunks):
    assert len(questions) == 13
    assert [q.text for q in questions] == original["questions"]
    assert [[c.title, c.text] for c in chunks] == original["chunks"]


def test_t01_bm25(original, rags):
    for text, want in original["bm25"].items():
        assert rags["hybrid"].bm25.ranking(text) == want, text


@pytest.mark.parametrize("rag_id", ["naive", "hybrid"])
def test_t02_t03_chunk_rags(original, rags, chat, rag_id):
    assert len(original[rag_id]) == 13
    for text, want in original[rag_id].items():
        result = rags[rag_id].run(text)
        assert all(isinstance(e, ChunkEvidence) for e in result.evidence)
        assert [[e.title, e.text] for e in result.evidence] == want["hits"], text
        assert [e.rank for e in result.evidence] == [1, 2, 3, 4, 5, 6]
        # 원본은 줄바꿈을 없애고 넘긴다. 우리는 살리므로(D-0017) 공백과 줄바꿈의 차이만 빼고 비교한다
        assert _one_line(result.context) == _one_line(want["context"]), text
        assert (result.status, result.llm_calls) == ("ok", 1)
    assert len(chat.calls) == 13


def test_t04_graph(original, rags):
    g = rags["graph"].search.graph
    assert [[n, d] for n, d in g.nodes(data=True)] == original["nodes"]
    assert [[u, v, d] for u, v, d in g.edges(data=True)] == original["edges"]
    assert g.number_of_nodes() > 500 and g.number_of_edges() > 1000
    assert Counter(d["relation"] for *_, d in g.edges(data=True)) == Counter(d["relation"] for *_, d in original["edges"])


def _step_names(trace):
    """원본의 단계 기록에서 이름만 뽑는다. 예: 'expand(r=1) 삼중항 9' → 'expand'"""
    names = [t.split("=")[0].split("(")[0].split("→")[0].split(" ")[0] for t in trace]
    return [{"seeds": "find_seeds", "context": "build_context"}.get(n, n) for n in names]


def test_t05_graph_rag(original, rags, chat):
    for text, want in original["ask"].items():
        before = len(chat.calls)
        result = rags["graph"].run(text)
        assert all(isinstance(e, FactEvidence) for e in result.evidence)
        assert [[e.head, e.relation, e.tail] for e in result.evidence] == want["facts"], text
        assert [[c.title, c.score, list(c.paths)] for c in result.candidates] == want["candidates"], text
        assert result.context == want["context"], text
        steps = {s.name: s.detail for s in result.steps}
        assert steps["route"] == ROUTE_TEXT[want["route"]]
        assert steps["find_seeds"] == (", ".join(want["seeds"]) or "없음")
        assert [s.name for s in result.steps] == _step_names(want["trace"]), text
        called = "LLM 호출 안 함" not in want["trace"][-1]
        assert result.llm_calls == len(chat.calls) - before == int(called), text
        assert result.status == ("ok" if called else "no_evidence"), text


def test_t05_covers_every_path(original):
    """비교가 한 갈래만 지나고 통과하는 일이 없도록, 질문들이 모든 길을 지나는지 본다."""
    traces = [" ".join(w["trace"]) for w in original["ask"].values()]
    for word in ("route=local", "route=path", "deepen", "seeds=[]", "LLM 호출 안 함"):
        assert any(word in t for t in traces), word
