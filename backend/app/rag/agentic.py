"""
무엇: Agentic RAG
하는 일: LLM이 도구를 하나씩 골라 쓰고 결과를 보며 다음 행동을 정한다. 충분하다고 하면 답한다
근거: docs/10-rag-methods.md 9번, docs/decisions/0012-self-judging-limits.md.
      생각 → 행동 → 결과를 되풀이하는 방식은 ReAct(arXiv 2210.03629)를 따랐다.
      논문이 꼽은 흔한 실패가 같은 행동 되풀이라, 같은 검색은 코드로 막는다
이력: 2026-12-25 처음 만듦
"""
from time import perf_counter

from app.domain.models import RagInfo, RagResult, Step
from app.domain.ports import ChatModel
from app.rag.agent_tools import AgentTools, Found
from app.rag.answering import answer
from app.rag.chunk_rag import ms_since
from app.rag.llm_json import read_json, short_text
from app.rag.metered import MeteredChat
from app.rag.prompts import SAFETY_RULES, wrap_external

MAX_DECISIONS = 5
FINISH = "finish"


class AgenticRag:
    info = RagInfo(id="agentic", name="Agentic", group="스스로 판단", summary="어떤 도구로 무엇을 찾을지 스스로 정해요.",
                   min_llm_calls=3, max_llm_calls=MAX_DECISIONS + 1, needs_vectors=("chunk",))

    def __init__(self, tools: AgentTools, chat: ChatModel):
        self._tools = tools.all
        self._chat = chat
        listing = "\n".join(f"- {name}: {t.description}" for name, t in self._tools.items())
        self._prompt = f"""너는 한국 영화 위키백과 자료에서 답을 찾는 조사원이다. 도구를 한 번에 하나씩 골라 근거를 모아라.

[도구]
{listing}
- {FINISH}: 모은 근거로 질문에 답할 수 있을 때 고른다. input은 빈 글

JSON 하나로만 답하라: {{"reason": "왜 이 도구를 고르는지 한 문장", "tool": "도구 이름", "input": "넣을 값"}}
- 네가 아는 지식으로 답하지 마라. 답에 필요한 사실이 모두 결과에 나올 때까지 찾아라.
- 사실을 이어야 하는 질문은 하나씩 찾아라. 앞의 결과에서 알아낸 이름으로 다음을 찾는다.
- 같은 도구에 같은 값을 다시 넣지 마라.

{SAFETY_RULES}"""

    def run(self, question: str) -> RagResult:
        start = perf_counter()
        chat = MeteredChat(self._chat)
        found = Found()
        steps: list[Step] = []
        results: list[str] = []
        done: set[tuple[str, str]] = set()
        finished = False

        for left in range(MAX_DECISIONS, 0, -1):
            history = wrap_external("\n\n".join(results)) if results else "아직 없음"
            raw = read_json(chat.complete(self._prompt, f"질문: {question}\n남은 횟수: {left}\n\n지금까지의 결과:\n{history}").text)
            name, value, reason = short_text(raw.get("tool")), short_text(raw.get("input")), short_text(raw.get("reason"))
            if name == FINISH or not name:
                if found.evidence or done:
                    finished = True
                    break
                # 찾아보지도 않고 끝내려 하거나 답을 읽을 수 없으면, 질문 그대로 한 번은 찾는다
                name, value, reason = "vector_search", question, "아직 찾은 것이 없어 질문 그대로 찾아요"
            tool = self._tools.get(name)
            if tool is None:
                results.append(f"({name}) 없는 도구다")
                steps.append(Step("tool_error", "없는 도구", f"“{name}”은 실행하지 않았어요"))
            elif not value:
                results.append(f"({name}) input이 비어 있다")
                steps.append(Step("tool_error", tool.title, "넣을 값이 비어 있어 실행하지 않았어요"))
            elif (name, value) in done:
                results.append(f"({name}: {value}) 이미 한 검색이다. 다른 값이나 다른 도구를 써라")
                steps.append(Step("tool_repeat", tool.title, f"“{value}” 이미 한 검색이라 다시 하지 않았어요"))
            else:
                done.add((name, value))
                output, shown = tool.run(value, found)
                results.append(f"({name}: {value})\n{output}")
                steps.append(Step(name, tool.title, f"“{value}” → {shown}" + (f"\n이유: {reason}" if reason else "")))

        context = "\n\n".join(results)
        search_ms = ms_since(start)
        reply = answer(chat, question, context)
        steps.append(Step("synthesize", "답변 쓰기", chat.model))
        return RagResult(answer=reply.text, status="ok", evidence=found.evidence, steps=steps, context=context,
                         llm_calls=chat.calls, search_ms=search_ms, elapsed_ms=ms_since(start),
                         input_tokens=chat.input_tokens, output_tokens=chat.output_tokens, limit_reached=not finished)
