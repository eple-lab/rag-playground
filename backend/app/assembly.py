"""
무엇: 부품을 이어 RAG 목록을 만드는 곳
하는 일: 새 RAG는 여기에 한 줄 더한다. 벡터가 없으면 벡터가 필요한 RAG는 빠진다
근거: docs/02-architecture.md "새 RAG를 더하는 방법"
이력: 2026-12-24 처음 만듦
"""
from collections.abc import Sequence

from app.domain.models import Chunk, RagInfo, Triple
from app.domain.ports import ChatModel, Embedder, Rag
from app.rag.graph import GraphRag
from app.rag.hybrid import HybridRag
from app.rag.naive import NaiveRag
from app.retrieval.bm25 import Bm25Search
from app.retrieval.graph_build import build_graph, normalize
from app.retrieval.graph_search import GraphSearch
from app.retrieval.vector import VectorSearch


# 화면의 탭 순서. 아직 쓸 수 없는 RAG도 목록에는 나온다
RAG_INFOS: list[RagInfo] = [NaiveRag.info, HybridRag.info, GraphRag.info]


def build_rags(chunks: Sequence[Chunk], triples: Sequence[Triple], vectors, embedder: Embedder,
               chat: ChatModel) -> dict[str, Rag]:
    rags: list[Rag] = []
    if vectors is not None:
        vector = VectorSearch(vectors, embedder)
        rags += [NaiveRag(chunks, vector, chat), HybridRag(chunks, Bm25Search(chunks), vector, chat)]
    rags.append(GraphRag(GraphSearch(build_graph(normalize(triples))), chat))
    return {r.info.id: r for r in rags}
