"""
무엇: 테스트가 함께 쓰는 준비물
하는 일: 원본 노트북과 옮긴 RAG를 같은 가짜 임베딩으로 한 번씩만 만든다
근거: docs/08-test-plan.md
이력: 2026-12-24 처음 만듦
"""
import pytest

from app.adapters.movie_files import load_documents, load_questions, load_triples
from app.assembly import build_rags
from app.config import settings
from app.retrieval.corpus import Corpus
from tests.fakes import FakeChat, FakeEmbedder
from tests.original_notebook import expected_results, notebook_path


@pytest.fixture(scope="session")
def documents():
    if not settings.source_dir("movies").exists():
        pytest.skip("data/가 없음")
    return load_documents(settings.source_dir("movies"))


@pytest.fixture(scope="session")
def questions(documents):
    return [q for q in load_questions(settings.source_dir("movies")) if q.kind != "전역"]


@pytest.fixture(scope="session")
def original(documents):
    if not notebook_path().exists():
        pytest.skip("원본 노트북이 없음. ORIGINAL_NOTEBOOK으로 위치를 알려 준다")
    return expected_results()


@pytest.fixture
def chat():
    return FakeChat()


@pytest.fixture(scope="session")
def corpus(documents):
    return Corpus.build(documents, load_triples(settings.triples_path("movies")))


@pytest.fixture(scope="session")
def chunks(corpus):
    return corpus.chunks


@pytest.fixture(scope="session")
def vectors(corpus):
    return {n: FakeEmbedder().embed_documents([c.text for c in corpus.pieces(n)]) for n in ("chunk", "child")}


@pytest.fixture
def rags(corpus, vectors, chat):
    return build_rags(corpus, vectors, FakeEmbedder(), chat)
