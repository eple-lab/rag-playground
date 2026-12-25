"""
무엇: 프로젝트 문서에 맞춘 단어 검색과, 바뀐 글만 다시 색인하는 기능의 테스트
근거: docs/decisions/0021-docs-search.md, docs/08-test-plan.md T-37~T-38
이력: 2026-12-25 처음 만듦
"""
import json

import numpy as np
import pytest

from app.adapters.vector_files import load_vectors, reusable_vectors, save_vectors
from app.config import settings
from app.domain.models import Chunk, Document
from app.rag.profile import MOVIES, PROJECT_DOCS
from app.retrieval.bm25 import Bm25Search, split_pieces, split_words
from app.services.library import Library
from tests.fakes import FakeChat, FakeEmbedder, fake_vector


# T-37 단어 검색

def test_t37_pieces():
    assert split_pieces("SQLite에 저장하기로 D-0003 왜?") == ["sqlite", "에", "저장", "장하", "하기", "기로", "d", "0003", "왜"]
    assert split_pieces("!? ㅋㅋ") == []
    assert set(split_pieces("저장한다")) & set(split_pieces("저장하기로")) == {"저장"}


def test_t37_particles_no_longer_hide_the_answer():
    chunks = [Chunk("가", "로그는 SQLite 파일에 저장한다"), Chunk("나", "화면은 부품으로 나눈다"), Chunk("다", "팝업은 비용이 클 때 띄운다")]
    q = "sqlite에 로그를 저장하기로 했어?"
    assert Bm25Search(chunks).matches(q) == []
    assert Bm25Search(chunks, split_pieces).matches(q)[0] == 0


def test_t37_only_docs_use_it():
    """영화는 원본 노트북과 비교하므로 바꾸지 않는다."""
    assert MOVIES.split is split_words and PROJECT_DOCS.split is split_pieces


def test_t37_reaches_hybrid_and_agentic(tmp_path):
    from tests.test_third_round import use
    lib = library(tmp_path, ["로그는 SQLite 파일에 저장한다", "화면은 부품으로 나눈다", "팝업은 비용이 클 때 띄운다"], FakeEmbedder())
    lib.build_index(["chunk"])
    assert lib.rag("hybrid").bm25.matches("sqlite에")[0] == 0
    lib._chat.replies = [use("word_search", "sqlite에"), use("finish"), "답"]
    assert lib.rag("agentic").run("질문").evidence[0].title == "문서0"


# T-38 바뀐 글만 색인

class Counting(FakeEmbedder):
    def __init__(self):
        self.sent = []

    def embed_documents(self, texts):
        self.sent.append(list(texts))
        return super().embed_documents(texts)


def library(folder, texts, embedder):
    docs = [Document(f"문서{n}", "Plan", t) for n, t in enumerate(texts)]
    return Library(PROJECT_DOCS, docs, [], [], folder, FakeChat(), embedder)


def to_send(lib):
    return {v["name"]: (v["ready"], v["to_send"]) for v in lib.vectors}["chunk"]


def test_t38_only_changed_text_is_sent(tmp_path):
    first = Counting()
    lib = library(tmp_path, ["하나", "둘", "셋"], first)
    assert to_send(lib) == (False, 3)
    lib.build_index(["chunk"])
    assert first.sent == [["하나", "둘", "셋"]] and to_send(lib) == (True, 0)
    # 가운데를 고치고, 순서를 바꾸고, 하나를 더한다
    again = Counting()
    lib = library(tmp_path, ["셋", "둘 고침", "하나", "넷", "넷"], again)
    assert to_send(lib) == (False, 2)
    lib.build_index(["chunk"])
    assert again.sent == [["둘 고침", "넷"]]
    pieces = [Chunk(f"문서{n}", t) for n, t in enumerate(["셋", "둘 고침", "하나", "넷", "넷"])]
    saved = load_vectors(tmp_path, "chunk_vectors", pieces, settings.EMBED_MODEL)
    assert np.allclose(saved, [fake_vector(c.text) for c in pieces])   # 자리가 섞이지 않는다


def test_t38_nothing_is_sent_when_text_only_disappears(tmp_path):
    library(tmp_path, ["하나", "둘"], Counting()).build_index(["chunk"])
    again = Counting()
    lib = library(tmp_path, ["둘"], again)
    assert to_send(lib) == (False, 0)
    assert lib.build_index(["chunk"]) == ["chunk"] and again.sent == []
    assert lib.rag("naive").run("둘").evidence[0].text == "둘"


CHUNKS = [Chunk("가", "첫째"), Chunk("나", "둘째")]


def test_t38_other_model_or_broken_pair_is_not_reused(tmp_path):
    save_vectors(tmp_path, "v", CHUNKS, "m", [[1, 2], [3, 4]])
    assert len(reusable_vectors(tmp_path, "v", "m")) == 2 and reusable_vectors(tmp_path, "v", "다른 모델") == {}
    # 벡터만 새로 쓰고 멈춘 상황. 수가 같아도 짝이 아니므로 쓰지 않는다
    np.save(tmp_path / "v.npy", np.array([[9.0, 9.0], [8.0, 8.0]]))
    assert reusable_vectors(tmp_path, "v", "m") == {} and load_vectors(tmp_path, "v", CHUNKS, "m") is None


def test_t38_files_made_before_are_still_used(tmp_path):
    """지문이 없던 때의 파일. 글이 그대로면 쓰고, 바뀌면 모두 다시 만든다."""
    save_vectors(tmp_path, "v", CHUNKS, "m", [[1, 2], [3, 4]])
    meta = tmp_path / "v.meta.json"
    old = {k: v for k, v in json.loads(meta.read_text(encoding="utf-8")).items() if k in ("model", "count", "chunks_sha256")}
    meta.write_text(json.dumps(old), encoding="utf-8")
    assert np.array_equal(load_vectors(tmp_path, "v", CHUNKS, "m"), [[1, 2], [3, 4]])
    assert reusable_vectors(tmp_path, "v", "m") == {}


@pytest.mark.parametrize("text", ["", "[]", "{", '{"count": 2, "pieces": 3}', '{"count": 2, "model": "m", "pieces": ["a"]}'])
def test_t38_strange_condition_file(tmp_path, text):
    save_vectors(tmp_path, "v", CHUNKS, "m", [[1, 2], [3, 4]])
    (tmp_path / "v.meta.json").write_text(text, encoding="utf-8")
    assert load_vectors(tmp_path, "v", CHUNKS, "m") is None and reusable_vectors(tmp_path, "v", "m") == {}
