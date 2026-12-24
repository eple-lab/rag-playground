"""
무엇: 부품을 이어 RAG 목록을 만드는 곳
하는 일: 새 RAG는 여기에 한 줄 더한다. 필요한 벡터가 없는 RAG는 빠진다
근거: docs/02-architecture.md "새 RAG를 더하는 방법"
이력: 2026-12-24 처음 만듦 / 2026-12-24 2차 RAG 5가지를 더함
"""
from collections.abc import Mapping

from app.domain.models import RagInfo
from app.domain.ports import ChatModel, Embedder, Rag
from app.rag.graph import GraphRag
from app.rag.hybrid import HybridRag
from app.rag.hyde import HydeRag
from app.rag.metadata_filter import MetadataRag
from app.rag.multi_query import MultiQueryRag
from app.rag.naive import NaiveRag
from app.rag.parent_child import ParentChildRag
from app.rag.rerank import RerankRag
from app.retrieval.bm25 import Bm25Search
from app.retrieval.corpus import Corpus
from app.retrieval.graph_build import build_graph, normalize
from app.retrieval.graph_search import GraphSearch
from app.retrieval.metadata import read_metadata
from app.retrieval.vector import VectorSearch

# 화면의 탭 순서. 아직 쓸 수 없는 RAG도 목록에는 나온다
RAG_INFOS: list[RagInfo] = [r.info for r in (NaiveRag, HybridRag, MultiQueryRag, HydeRag, MetadataRag, ParentChildRag,
                                             RerankRag, GraphRag)]


def build_rags(corpus: Corpus, vectors: Mapping[str, object], embedder: Embedder, chat: ChatModel) -> dict[str, Rag]:
    chunks = corpus.chunks
    rags: list[Rag] = []
    if "chunk" in vectors:
        v = VectorSearch(vectors["chunk"], embedder)
        rags += [NaiveRag(chunks, v, chat), HybridRag(chunks, Bm25Search(chunks), v, chat), MultiQueryRag(chunks, v, chat),
                 HydeRag(chunks, v, chat), MetadataRag(chunks, read_metadata(corpus.documents), v, chat),
                 RerankRag(chunks, v, chat)]
    if "child" in vectors:
        rags.append(ParentChildRag(chunks, corpus.children, corpus.parent_of, VectorSearch(vectors["child"], embedder), chat))
    rags.append(GraphRag(GraphSearch(build_graph(normalize(corpus.triples))), chat))
    return {r.info.id: r for r in rags}
