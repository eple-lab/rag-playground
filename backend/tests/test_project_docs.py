"""
무엇: 프로젝트 문서 자료 테스트
하는 일: 고른 문서만 읽는지, 개인정보가 든 문서를 빼는지, 영화 이야기가 지시문에 남지 않는지 본다
근거: docs/decisions/0020-project-docs.md, docs/08-test-plan.md T-33~T-36
이력: 2026-12-25 처음 만듦
"""
import re
import subprocess

import pytest
from fastapi.testclient import TestClient

from app.adapters.log_store import LogStore
from app.adapters.project_docs import QUESTIONS, load_project_docs, private_kinds
from app.assembly import RAG_INFOS
from app.config import settings
from app.main import create_app
from app.rag.profile import MOVIES, PROJECT_DOCS
from app.services.library import Library
from tests.fakes import FakeChat, FakeEmbedder
from tests.test_third_round import use
from tests.test_web import FakeWeb

MOVIE_WORDS = re.compile("영화|위키|감독|배우|작품|출연|장르|시상식|수상|개봉|graph_search")


@pytest.fixture(scope="module")
def loaded():
    return load_project_docs(settings.REPO_DIR)


@pytest.fixture
def server(tmp_path, loaded):
    class Pair:
        chat = FakeChat()
        library = Library(PROJECT_DOCS, loaded[0], QUESTIONS, [], tmp_path / "docs", chat, FakeEmbedder())
        movies = Library(MOVIES, loaded[0][:1], [], [], tmp_path / "movies", chat, FakeEmbedder(), FakeWeb())
        http = TestClient(create_app([movies, library], LogStore(tmp_path / "log.db")), base_url="http://127.0.0.1")
    Pair.library.build_index(["chunk", "child"])
    return Pair


# T-33 읽기

def test_t33_reads_this_repository(loaded):
    documents, skipped = loaded
    titles = [d.title for d in documents]
    assert skipped == [] and len(documents) >= 34
    assert "D-0003. 로그는 SQLite 파일에 저장한다 (decisions/0003-sqlite-log.md)" in titles
    kinds = {d.title.rsplit("(", 1)[1]: d.kind for d in documents}
    assert (kinds["decisions/0003-sqlite-log.md)"], kinds["worklog.md)"], kinds["01-prd.md)"], kinds["decisions/README.md)"]) == (
        "Decision", "Record", "Plan", "Plan")


@pytest.fixture
def repo(tmp_path):
    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t", *args], cwd=tmp_path, check=True, capture_output=True)
    (tmp_path / "docs" / "sub").mkdir(parents=True)
    for name, text in {"docs/a.md": "# 가\n글", "docs/sub/제목 없음.md": "글", "docs/key.md": "# 키\nsk-abcdefghijklmnop1234", "docs/note.txt": "x", "docs/me@site.com.md": "# 이름만",
                       "other.md": "# 밖", "docs/gone.md": "# 지움", ".env": "A=1"}.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    git("init", "-q")
    git("add", "-A", "-f")
    (tmp_path / "docs/new.md").write_text("# 아직 git에 없음", encoding="utf-8")
    (tmp_path / "docs/gone.md").unlink()
    return tmp_path


def test_t33_only_tracked_markdown_in_the_folder(repo):
    documents, skipped = load_project_docs(repo)
    assert [d.title for d in documents] == ["가 (a.md)", "제목 없음 (sub/제목 없음.md)"]
    assert skipped == [("docs/key.md", ["키"]), ("docs/me@site.com.md", ["이메일"])]   # 이름도 제목으로 나가므로 본다


# T-34 개인정보

@pytest.mark.parametrize("text, kind", [("me@site.com", "이메일"), ("C:\\Users\\x", "PC 경로"), ("(D:/work/a)", "PC 경로"), ("/home/me", "PC 경로"),
                                        ("/c/Users/me", "PC 경로"), ("ghp_abcdefghij1234", "키"), ("-----BEGIN RSA PRIVATE KEY", "키"),
                                        ("010-1234-5678", "전화번호")])
def test_t34_private_things_are_found(text, kind):
    assert private_kinds(f"앞 {text} 뒤") == [kind]


@pytest.mark.parametrize("text", ["https://ar5iv.labs.arxiv.org/html/2212.10496", "http://127.0.0.1:5173", "D-0003", "task-sk-1", "@pytest.mark", "비율 3:/x"])
def test_t34_ordinary_text_is_not(text):
    assert private_kinds(text) == []


def test_t34_skipped_file_never_reaches_openai(repo, tmp_path):
    documents, skipped = load_project_docs(repo)
    sent = []

    class Spy(FakeEmbedder):
        def embed_documents(self, texts):
            sent.extend(texts)
            return super().embed_documents(texts)

    library = Library(PROJECT_DOCS, documents, [], [], tmp_path / "i", FakeChat(), Spy(), skipped=skipped)
    library.build_index(["chunk", "child"])
    assert sent and not any("sk-" in t for t in sent)
    http = TestClient(create_app([library], LogStore(tmp_path / "log.db")), base_url="http://127.0.0.1")
    assert http.get("/api/status?dataset_id=docs").json()["skipped"][0] == {"file": "docs/key.md", "kinds": ["키"]}


# T-35 지시문

def test_t35_no_movie_words_in_any_instruction(server):
    seen = 0
    for info in server.library.infos:
        for version in [v.id for v in info.prompt_versions] or [None]:
            server.chat.calls.clear()
            server.chat.replies = {"agentic": [use("word_search", "SQLite"), use("finish"), "답"],
                                   "corrective": ['{"relevant": [], "enough": false, "missing": "x"}', "검색어", '{"relevant": [1], "enough": true}', "답",
                                                  '{"supported": true}']}.get(info.id, []).copy()
            server.library.rag(info.id).run("로그를 왜 SQLite에 저장해?", version)
            for system, _ in server.chat.calls:
                assert not MOVIE_WORDS.search(system), (info.id, version, MOVIE_WORDS.search(system)[0])
                assert "프로젝트" in system or info.id in ("rerank", "corrective", "hyde")
                seen += 1
        assert not any(MOVIE_WORDS.search(t) for v in info.prompt_versions for t in v.texts.values())
    assert seen > 15


def test_t35_every_replacement_is_used():
    """영화용 지시문이 바뀌어 바꿀 말이 어긋나면 알아챈다."""
    from app.rag import answering, hyde
    texts = [answering.SYSTEM_PROMPT, hyde.PROMPT, *(t for i in RAG_INFOS for v in i.prompt_versions for t in v.texts.values())]
    assert [old for old, _ in PROJECT_DOCS.words if not any(old in t for t in texts)] == []
    assert MOVIES.words == ()


# T-36 서버

def test_t36_datasets_do_not_mix(server):
    http = server.http
    assert [(d["id"], d["web_allowed"]) for d in http.get("/api/datasets").json()] == [("movies", True), ("docs", False)]
    ids = [r["id"] for r in http.get("/api/rags?dataset_id=docs").json()]
    assert ids == ["naive", "hybrid", "multi_query", "hyde", "parent_child", "rerank", "corrective", "agentic"]
    body = http.post("/api/ask", json={"dataset_id": "docs", "rag_id": "naive", "question": "로그를 왜 SQLite에?"}).json()
    assert body["dataset_id"] == "docs" and body["evidence"][0]["title"].endswith(".md)")
    assert http.get("/api/logs?dataset_id=docs").json()["total"] == 1 and http.get("/api/logs?dataset_id=movies").json()["total"] == 0
    assert http.get("/api/status?dataset_id=movies").json()["vectors"][0]["ready"] is False
    assert len(http.get("/api/samples?dataset_id=docs").json()) == len(QUESTIONS)
    assert {d["type"] for d in http.get("/api/documents?dataset_id=docs&type=Decision").json()} == {"Decision"}


@pytest.mark.parametrize("body", [{"rag_id": "graph"}, {"rag_id": "metadata"}, {"rag_id": "agentic", "web": True}])
def test_t36_what_docs_cannot_do_is_rejected(server, body):
    server.chat.calls.clear()
    r = server.http.post("/api/ask", json={"dataset_id": "docs", "question": "질문", **body})
    assert r.status_code == 422 and server.chat.calls == []
    assert server.http.get("/api/documents?dataset_id=docs&type=Film").status_code == 422


def test_t36_agent_has_no_graph_tool(server):
    server.chat.calls.clear()
    server.chat.replies = [use("graph_search", "SQLite"), use("finish"), "답"]
    result = server.library.rag("agentic").run("질문")
    assert result.steps[0].name == "tool_error" and "graph_search" not in server.chat.calls[0][0]


def test_server_starts_without_git(monkeypatch, documents):
    from app import main as entry
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setattr(entry, "load_project_docs", lambda *_: (_ for _ in ()).throw(FileNotFoundError("git")))
    assert [x.dataset_id for x in entry.load_libraries()] == ["movies"]


def test_real_server_never_gives_docs_the_web(monkeypatch, documents):
    from app import main as entry
    monkeypatch.setenv("OPENAI_API_KEY", "test-only")   # 만들기만 하고 부르지는 않는다
    assert {x.dataset_id: x.web is not None for x in entry.load_libraries()} == {"movies": True, "docs": False}
