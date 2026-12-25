"""
무엇: 화면을 눌러 볼 때 쓰는 가짜 서버
하는 일: 진짜 문서 80건에 가짜 임베딩과 가짜 답변을 끼운다. OpenAI를 부르지 않고, 로그와 색인은 따로 둔다
실행: backend 폴더에서 uv run python -m tests.fake_server [저장 폴더]
근거: docs/08-test-plan.md T-13~T-18
이력: 2026-12-24 처음 만듦
"""
import json
import sys
import tempfile
import time
from pathlib import Path

import uvicorn

from app.adapters.log_store import LogStore
from app.adapters.movie_files import load_documents, load_questions, load_triples
from app.adapters.project_docs import QUESTIONS, load_project_docs
from app.config import settings
from app.domain.models import WebReply, WebSource
from app.domain.ports import LlmError
from app.main import create_app
from app.rag.profile import MOVIES, PROJECT_DOCS
from app.services.library import Library
from tests.fakes import FakeChat, FakeEmbedder


def _next_tool(user: str) -> str:
    plan = {5: ("graph_search", "기생충"), 4: ("graph_search", "송강호"), 3: ("read_document", "송강호"), 2: ("finish", "")}
    left = next(n for n in (5, 4, 3, 2, 1) if f"남은 횟수: {n}" in user)
    tool, value = plan.get(left, ("finish", ""))
    if left == 2 and "웹시험" in user:
        tool, value = "web_search", "기생충 배우 최근 작품"
    return json.dumps({"reason": "시험용 이유", "tool": tool, "input": value}, ensure_ascii=False)


# 답변 전 단계의 가짜 답. 시스템 프롬프트에 든 말로 어느 단계인지 안다
SCRIPT = {
    "서로 다른 역할의 검색어": "송강호가 나온 영화는?\n기생충 배우들의 출연작\n기생충 출연진의 대표작",
    "위키백과 문단을 하나": "송강호는 《기생충》, 《택시운전사》, 《변호인》에 출연한 대한민국의 배우이다.",
    "조건을 뽑아라": '{"kind": "Person", "year_from": null, "year_to": null, "keywords": []}',
    "검색 결과를 점검한다": '{"relevant": [2, 4], "enough": false, "missing": "다른 배우의 출연작이 없다"}',
    "부족한 사실을 찾을 검색어": "기생충에 출연한 배우 이름",
    "답변을 점검한다": '{"supported": false, "problem": "시험용 지적이다"}',
    "답을 찾는 조사원": _next_tool,
    "순서를 다시 매긴다": " > ".join(f"[{n}]" for n in (14, 3, 9, 1, 2, 17)),
}


class ScreenChat(FakeChat):
    """질문에 '실패시험'이 있으면 실패하고, 나머지는 잠깐 뒤에 답한다. 답에는 일부러 태그를 넣는다."""

    def complete(self, system, user):
        time.sleep(0.6)
        if "실패시험" in user:
            raise LlmError("Timeout", "llm_timeout")
        for word, reply in SCRIPT.items():
            if word in system:
                self.text = reply(user) if callable(reply) else reply
                return super().complete(system, user)
        self.text = "[가짜 답변] 화면 시험용이에요.\n<script>window.hacked = 1</script><img src=x onerror='window.hacked = 1'>"
        return super().complete(system, user)


class ScreenWeb:
    """웹에 나가지 않는 가짜 웹 검색."""

    def search(self, query):
        time.sleep(0.6)
        return WebReply(f"[가짜 웹 결과] {query}에 대한 시험용 글이에요. <script>window.hacked = 1</script>".replace("<script>", "‹script›"),
                        (WebSource("시험용 출처", "https://example.com/movie"),), 100, 20, "2026-12-25")


def main() -> None:
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="rag-fake-"))
    source = settings.source_dir("movies")
    library = Library(MOVIES, load_documents(source), load_questions(source),
                      load_triples(settings.triples_path("movies")), folder / "index", ScreenChat(), FakeEmbedder(), ScreenWeb())
    documents, skipped = load_project_docs(settings.REPO_DIR)
    docs = Library(PROJECT_DOCS, documents, QUESTIONS, [], folder / "index-docs", ScreenChat(), FakeEmbedder(), skipped=skipped)
    uvicorn.run(create_app([library, docs], LogStore(folder / "log.db")), host=settings.HOST, port=settings.PORT)


if __name__ == "__main__":
    main()
