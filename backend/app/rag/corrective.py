"""
무엇: Self/Corrective RAG
하는 일: 찾은 글을 점검해 부족하면 한 번 다시 찾고, 답변이 근거에 있는지 점검해 아니면 한 번 다시 쓴다
근거: docs/10-rag-methods.md 8번, docs/decisions/0012-self-judging-limits.md.
      찾은 글 점검과 관계없는 글 버리기는 CRAG(arXiv 2401.15884), 답변 점검은 Self-RAG(arXiv 2310.11511)에서 가져왔다.
      두 논문은 따로 학습한 모델로 점검하지만 여기서는 같은 LLM에게 묻는다
이력: 2026-12-25 처음 만듦
"""
from collections.abc import Mapping, Sequence
from time import perf_counter

from app.config import settings
from app.domain.models import Chunk, RagInfo, RagResult, Step
from app.domain.ports import ChatModel, WebSearch
from app.rag.answering import answer, chunk_context
from app.rag.chunk_rag import ChunkRag, ms_since
from app.rag.llm_json import read_json, short_text
from app.rag.metered import MeteredChat
from app.rag.prompt_versions import CORRECTIVE
from app.rag.prompts import SAFETY_RULES, tidy, wrap_external
from app.rag.web_session import WebSession, web_text
from app.retrieval.vector import VectorSearch

REFUSAL = "근거가 부족합니다"


class CorrectiveRag(ChunkRag):
    info = RagInfo(id="corrective", name="Self/Corrective", group="스스로 판단",
                   summary="찾은 문서와 답변을 점검하고, 부족하면 다시 시도해요.",
                   min_llm_calls=2, max_llm_calls=7, needs_vectors=("chunk",),
                   prompt_versions=CORRECTIVE, default_version="v1", max_web_searches=1)

    def __init__(self, chunks: Sequence[Chunk], vector: VectorSearch, chat: ChatModel):
        super().__init__(chunks, chat)
        self._vector = vector

    def find(self, question: str, chat: ChatModel, prompts: Mapping[str, str]):
        raise NotImplementedError("찾기와 답변이 이어져 있어 run에서 함께 한다")

    def _grade(self, chat: ChatModel, prompt: str, question: str, items: list[str]) -> tuple[list[int], bool, str]:
        """(쓸 수 있는 글의 자리, 충분한지, 부족한 사실). 점검 결과를 못 읽으면 모두 쓸 수 있다고 본다."""
        listing = "\n\n".join(f"[{n}] {x}" for n, x in enumerate(items, start=1))
        raw = read_json(chat.complete(f"{prompt}\n\n{SAFETY_RULES}", f"{wrap_external(listing)}\n\n질문: {question}").text)
        if not isinstance(raw.get("enough"), bool) or not isinstance(raw.get("relevant"), list):
            return list(range(len(items))), True, ""
        good = [n for n in range(len(items)) if n + 1 in [x for x in raw["relevant"] if type(x) is int]]
        return good, raw["enough"], short_text(raw.get("missing"))

    def _items(self, ids: list[int]) -> list[str]:
        return [f"({self._chunks[i].title}) {tidy(self._chunks[i].text, self.chars_in_prompt)}" for i in ids]

    @staticmethod
    def _grade_step(good: list[int], total: int, enough: bool, missing: str) -> Step:
        verdict = "충분해요" if enough else f"부족해요. {missing}".rstrip()
        return Step("grade", "찾은 글 점검", f"{total}개 중 {len(good)}개가 쓸모 있어요. {verdict}")

    def _check(self, chat: ChatModel, prompt: str, context: str, text: str) -> tuple[bool, str, Step]:
        raw = read_json(chat.complete(f"{prompt}\n\n{SAFETY_RULES}", f"근거:\n{wrap_external(context)}\n\n답변:\n{wrap_external(text)}").text)
        supported = raw.get("supported")
        if not isinstance(supported, bool):
            return True, "", Step("check", "답변 점검", "점검 결과를 읽지 못해 그대로 뒀어요")
        problem = short_text(raw.get("problem"))
        return supported, problem, Step("check", "답변 점검", "모두 근거에 있어요" if supported else f"근거에 없는 내용이 있어요. {problem}".rstrip())

    def run(self, question: str, version: str | None = None, web: WebSearch | None = None) -> RagResult:
        start = perf_counter()
        prompts = self.info.texts(version)
        chat = MeteredChat(self._chat)
        session = WebSession(web, self.info.max_web_searches, chat)
        page = None   # 웹에서 찾은 것
        k = settings.TOP_K
        ranking, _ = self._vector.ranking(question)
        ids = ranking[:k]
        found_by = dict.fromkeys(ids, "처음 검색")
        steps = [Step("vector_search", "뜻으로 찾기", f"청크 {len(ranking)}개 중 {len(ids)}개")]

        good, enough, missing = self._grade(chat, prompts["grade"], question, self._items(ids))
        steps.append(self._grade_step(good, len(ids), enough, missing))
        if not enough:
            query = short_text(chat.complete(prompts["rewrite"], f"질문: {question}\n부족한 사실: {missing or '알 수 없음'}").text) or question
            again, _ = self._vector.ranking(query)
            fresh = [i for i in again[:k] if i not in ids]
            # 쓸모 있던 글을 먼저 두고, 남은 자리를 새 글로 채운다
            ids = ([ids[n] for n in good] + fresh)[:k] or ids
            for i in ids:
                found_by.setdefault(i, "다시 검색")
            steps.append(Step("rewrite", "검색어를 고쳐 다시 찾기", f"“{query}” → 새 청크 {sum(i in fresh for i in ids)}개"))
            items = self._items(ids)
            if web:
                result = session.search(query)
                page = result.evidence
                steps.append(Step("web_search", "웹에서 찾기", f"“{query}” → {result.shown}"))
                if page:
                    items.append(web_text(page))
            good, enough, missing = self._grade(chat, prompts["grade"], question, items)
            steps.append(self._grade_step(good, len(items), enough, missing))
        # 쓸모 있는 글만 넘긴다. 하나도 없다고 하면 근거를 비우지 않고 찾은 것을 모두 넘긴다
        used = [ids[n] for n in good if n < len(ids)] if good else ids
        if good and len(ids) not in good:
            page = None
        limit_reached = not enough
        evidence = [self._evidence(i, rank, found_by[i]) for rank, i in enumerate(used, start=1)]
        context = chunk_context(evidence, self.chars_in_prompt)
        if page:
            context = f"{context}\n\n{web_text(page)}".strip()
        search_ms = ms_since(start)

        text = answer(chat, question, context).text
        steps.append(Step("synthesize", "답변 쓰기", chat.model))
        # 근거가 부족하다는 답에는 점검할 내용이 없다
        if REFUSAL not in text:
            supported, problem, step = self._check(chat, prompts["check"], context, text)
            steps.append(step)
            if not supported:
                text = answer(chat, question, context, problem or "근거에 없는 내용이 있다").text
                steps.append(Step("synthesize", "답변 다시 쓰기", chat.model))
                if REFUSAL not in text:
                    supported, _, step = self._check(chat, prompts["check"], context, text)
                    steps.append(step)
                    limit_reached = limit_reached or not supported
        return RagResult(answer=text, status="ok", evidence=[*evidence, page] if page else evidence, steps=steps, context=context, llm_calls=chat.calls,
                         search_ms=search_ms, elapsed_ms=ms_since(start), input_tokens=chat.input_tokens,
                         output_tokens=chat.output_tokens, limit_reached=limit_reached, web_searches=session.count,
                         findings=session.findings)
