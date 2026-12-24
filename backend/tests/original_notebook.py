"""
무엇: 원본 노트북의 함수를 고치지 않고 불러오는 도구
하는 일: 필요한 셀만 순서대로 실행하고(OpenAI 부분만 가짜), 비교할 결과를 파일에 저장해 다시 쓴다
근거: docs/08-test-plan.md T-01~T-05. 원본 코드는 저장소에 복사하지 않는다(Q-03)
이력: 2026-12-24 처음 만듦
"""
import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import types
from pathlib import Path

from app.config import settings
from tests.fakes import fake_vector

DEFAULT = (settings.REPO_DIR.parent / "assignment" / "에이전트 팀 꾸리기"
           / "영화 추천 에이전트 만들기" / "영화 추천 에이전트 만들기 - GraphRAG.ipynb")
CELLS_SEARCH = [34, 37, 42, 45, 48, 62]
CELLS_GRAPH = [84, 87, 103, 106, 110, 114, 128]


EXTRA_QUESTIONS = ["송강호 감독의 영화는?", "2035년에 나온 신작을 추천해줘.", "영화를 만든 회사는 어디야?", "ㅁㄴㅇㄹ"]


def notebook_path() -> Path:
    return Path(os.environ.get("ORIGINAL_NOTEBOOK", DEFAULT))


def _stub_openai() -> types.ModuleType:
    class ChatOpenAI:
        def __init__(self, **kw): pass
        def invoke(self, messages): return types.SimpleNamespace(content="가짜 답변")

    class OpenAIEmbeddings:
        def __init__(self, **kw): pass
        def embed_documents(self, texts): return [fake_vector(t) for t in texts]
        def embed_query(self, text): return fake_vector(text)

    m = types.ModuleType("langchain_openai")
    m.ChatOpenAI, m.OpenAIEmbeddings = ChatOpenAI, OpenAIEmbeddings
    return m


def _load_original(out_dir: Path) -> dict:
    """원본 함수가 든 이름 공간을 돌려준다."""
    cells = json.loads(notebook_path().read_text(encoding="utf-8"))["cells"]
    import networkx as nx
    from langchain_core.documents import Document

    ns = {"__name__": "original", "nx": nx, "Document": Document,
          "DATA_DIR": str(settings.source_dir("movies")), "OUT_DIR": str(out_dir),
          "DOC_DIR": str(settings.source_dir("movies") / "cinephile_kb_80" / "docs")}

    def run(i):
        exec(compile("".join(cells[i]["source"]), f"cell{i}", "exec"), ns)

    saved_mod, saved_key = sys.modules.get("langchain_openai"), os.environ.get("OPENAI_API_KEY")
    sys.modules["langchain_openai"] = _stub_openai()
    os.environ["OPENAI_API_KEY"] = "test-only"
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            run(8)
            for i in CELLS_SEARCH:
                run(i)
            # 셀 74 대신 미리 뽑은 삼중항을 바로 넣는다 (D-0004)
            ns["RAW_TRIPLES"] = json.loads(settings.triples_path("movies").read_text(encoding="utf-8"))
            for i in CELLS_GRAPH:
                run(i)
    finally:
        if saved_mod is None:
            sys.modules.pop("langchain_openai", None)
        else:
            sys.modules["langchain_openai"] = saved_mod
        if saved_key is None:
            os.environ.pop("OPENAI_API_KEY", None)
        else:
            os.environ["OPENAI_API_KEY"] = saved_key
    return ns


def _compute(ns: dict) -> dict:
    texts = [q["user_input"] for q in ns["QUESTIONS"]]
    searches = {"naive": ns["vector_search"], "hybrid": ns["hybrid_search"]}

    def chunk_case(search, text):
        return {"hits": [[c.metadata["title"], c.page_content] for c in search(text, 6)],
                "context": ns["ask_basic"](text, search=search)["context"]}

    def ask(text):
        r = ns["ask"](text, verbose=False)
        return {k: r[k] for k in ("route", "seeds", "candidates", "context", "trace")} | {
            "facts": [t[:3] for t in r["triples"]]}

    g = ns["G"]
    return {
        "questions": texts,
        "chunks": [[c.metadata["title"], c.page_content] for c in ns["chunks"]],
        "bm25": {t: ns["bm25_ranking"](t) for t in texts},
        **{name: {t: chunk_case(s, t) for t in texts} for name, s in searches.items()},
        "nodes": list(g.nodes(data=True)),
        "edges": list(g.edges(data=True)),
        "ask": {t: ask(t) for t in texts + EXTRA_QUESTIONS},
    }


def _key() -> str:
    """원본 결과에 영향을 주는 것: 노트북, 데이터, 가짜 모델, 이 파일, 라이브러리 버전."""
    here = Path(__file__).parent
    source = settings.source_dir("movies")
    files = [notebook_path(), settings.triples_path("movies"), here / "fakes.py", here / "original_notebook.py",
             here.parent / "uv.lock", *sorted(source.rglob("*.md")), *sorted(source.rglob("*.json"))]
    h = hashlib.sha256()
    for f in files:
        h.update(f.name.encode() + b"\0" + f.read_bytes())
    return h.hexdigest()[:20]


def expected_results() -> dict:
    """원본 노트북의 결과. 조건이 같으면 저장해 둔 것을 쓴다."""
    cache = settings.DATA_DIR / "cache" / f"original_{_key()}.json"
    if not cache.exists():
        with tempfile.TemporaryDirectory() as tmp:
            result = _compute(_load_original(Path(tmp)))
        cache.parent.mkdir(parents=True, exist_ok=True)
        part = cache.with_suffix(f".{os.getpid()}.part")
        part.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        part.replace(cache)
    # 처음 계산했을 때도 파일에서 읽어, 두 경우의 모양이 늘 같게 한다
    return json.loads(cache.read_text(encoding="utf-8"))
