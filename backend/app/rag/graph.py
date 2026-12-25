"""
무엇: GraphRAG
하는 일: 질문 속 이름에서 시작해 관계를 따라가며 근거를 모으고, 필요한 관계가 없으면 더 넓게 찾는다
근거: docs/10-rag-methods.md 10번, 노트북 셀 114
이력: 2026-12-24 처음 만듦
"""
from time import perf_counter
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.domain.models import Candidate, FactEvidence, LlmReply, RagInfo, RagResult, Step
from app.domain.ports import ChatModel, WebSearch
from app.rag.answering import answer
from app.rag.chunk_rag import ms_since
from app.retrieval.graph_search import GraphSearch, required_relations, route
from app.retrieval.movie_schema import RELATION_LABELS

NO_EVIDENCE = "근거가 부족합니다. 이 자료만으로는 확인할 수 없습니다."
MAX_RADIUS = 3
ROUTE_TEXT = {"path": "다른 작품으로 건너가는 질문", "local": "바로 이어진 것을 묻는 질문"}


class _State(TypedDict, total=False):
    question: str
    started: float
    route: str
    seeds: list[str]
    radius: int
    facts: list[FactEvidence]
    candidates: list[Candidate]
    context: str
    search_ms: int
    reply: LlmReply | None
    steps: list[Step]


def _missing(state: _State) -> set[str]:
    """질문에 필요한데 근거에 한 줄도 없는 관계."""
    return required_relations(state["question"]) - {f.relation for f in state["facts"]}


def _labels(relations: set[str]) -> str:
    return ", ".join(RELATION_LABELS[r] for r in sorted(relations))


def _context(facts: list[FactEvidence], candidates: list[Candidate]) -> str:
    lines = []
    if facts:
        lines.append("[관계 사실]")
        for f in facts:
            props = f" {f.props}" if f.props else ""
            lines.append(f"({f.head}, {f.relation}, {f.tail}){props}  <출처:{','.join(f.sources[:2])}>")
    if candidates:
        lines.append("\n[관계로 계산한 추천 후보와 경로]")
        lines += [f"{c.title} (점수 {c.score}) ← {' | '.join(c.paths)}" for c in candidates]
    return "\n".join(lines)


class GraphRag:
    info = RagInfo(id="graph", name="GraphRAG", group="관계", summary="감독, 출연 같은 관계를 따라가며 찾아요.",
                   min_llm_calls=0, max_llm_calls=1, needs_vectors=())

    def __init__(self, search: GraphSearch, chat: ChatModel):
        self.search = search
        self._chat = chat
        self._flow = self._build()

    def _build(self):
        b = StateGraph(_State)
        for name in ("route", "find_seeds", "expand", "deepen", "build_context", "synthesize"):
            b.add_node(f"do_{name}", getattr(self, f"_{name}"))
        b.add_edge(START, "do_route")
        b.add_edge("do_route", "do_find_seeds")
        b.add_conditional_edges("do_find_seeds", lambda s: "do_expand" if s["seeds"] else "do_build_context",
                                ["do_expand", "do_build_context"])
        b.add_conditional_edges("do_expand", self._need_more, ["do_deepen", "do_build_context"])
        b.add_edge("do_deepen", "do_expand")
        b.add_edge("do_build_context", "do_synthesize")
        b.add_edge("do_synthesize", END)
        return b.compile()

    @staticmethod
    def _need_more(state: _State) -> str:
        return "do_deepen" if state["radius"] < MAX_RADIUS and _missing(state) else "do_build_context"

    def _route(self, state: _State) -> _State:
        r = route(state["question"])
        return {"route": r, "radius": 1 if r == "local" else 2, "steps": [Step("route", "질문 종류", ROUTE_TEXT[r])]}

    def _find_seeds(self, state: _State) -> _State:
        seeds = self.search.find_seeds(state["question"])
        return {"seeds": seeds, "steps": state["steps"] + [Step("find_seeds", "시작 이름 찾기", ", ".join(seeds) or "없음")]}

    def _expand(self, state: _State) -> _State:
        facts = self.search.collect(state["seeds"], state["radius"])
        candidates = []
        if state["route"] == "path":
            candidates = self.search.recommend(state["seeds"], required_relations(state["question"]))
        return {"facts": facts, "candidates": candidates,
                "steps": state["steps"] + [Step("expand", "관계 모으기", f"반경 {state['radius']}, 관계 {len(facts)}개")]}

    def _deepen(self, state: _State) -> _State:
        return {"radius": state["radius"] + 1,
                "steps": state["steps"] + [Step("deepen", "더 넓게 찾기", f"부족한 관계: {_labels(_missing(state))}")]}

    def _build_context(self, state: _State) -> _State:
        ctx = _context(state["facts"], state["candidates"])
        return {"context": ctx, "search_ms": ms_since(state["started"]),
                "steps": state["steps"] + [Step("build_context", "근거 정리", f"{len(ctx)}자")]}

    def _synthesize(self, state: _State) -> _State:
        missing = _missing(state)
        if not state["context"].strip() or missing:
            why = f"필요한 관계 없음: {_labels(missing)}" if state["context"].strip() else "근거 없음"
            return {"reply": None, "steps": state["steps"] + [Step("synthesize", "답변 멈춤", f"LLM을 부르지 않음. {why}")]}
        return {"reply": answer(self._chat, state["question"], state["context"]),
                "steps": state["steps"] + [Step("synthesize", "답변 쓰기", self._chat.model)]}

    def run(self, question: str, version: str | None = None, web: WebSearch | None = None) -> RagResult:
        start = perf_counter()
        s = self._flow.invoke({"question": question, "started": start, "facts": [], "candidates": []})
        reply = s["reply"]
        return RagResult(answer=reply.text if reply else NO_EVIDENCE, status="ok" if reply else "no_evidence",
                         evidence=s["facts"], candidates=s["candidates"], steps=s["steps"], context=s["context"],
                         llm_calls=1 if reply else 0, search_ms=s["search_ms"], elapsed_ms=ms_since(start),
                         input_tokens=reply.input_tokens if reply else None,
                         output_tokens=reply.output_tokens if reply else None)
