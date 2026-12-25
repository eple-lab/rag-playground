"""
무엇: 부품을 이어 RAG 목록을 만드는 곳
하는 일: 새 RAG는 여기에 한 줄 더한다. 필요한 벡터가 없는 RAG는 빠진다
근거: docs/02-architecture.md "새 RAG를 더하는 방법"
이력: 2026-12-24 처음 만듦 / 2026-12-24 2차 RAG 5가지를 더함 / 2026-12-25 3차 2가지를 더함
"""
from collections.abc import Mapping

from app.domain.models import RagInfo
from app.domain.ports import ChatModel, Embedder, Rag
from app.rag.agent_tools import AgentTools
from app.rag.agentic import AgenticRag
from app.rag.corrective import CorrectiveRag
from app.rag.graph import GraphRag
from app.rag.hybrid import HybridRag
from app.rag.hyde import HydeRag
from app.rag.metadata_filter import MetadataRag
from app.rag.multi_query import MultiQueryRag
from app.rag.naive import NaiveRag
from app.rag.parent_child import ParentChildRag
from app.rag.profile import MOVIES, Profile, ProfiledChat
from app.rag.rerank import RerankRag
from app.retrieval.bm25 import Bm25Search
from app.retrieval.corpus import Corpus
from app.retrieval.graph_build import build_graph, normalize
from app.retrieval.graph_search import GraphSearch
from app.retrieval.metadata import read_metadata
from app.retrieval.vector import VectorSearch

# 화면의 탭 순서. 아직 쓸 수 없는 RAG도 목록에는 나온다
RAG_INFOS: list[RagInfo] = [r.info for r in (NaiveRag, HybridRag, MultiQueryRag, HydeRag, MetadataRag, ParentChildRag,
                                             RerankRag, CorrectiveRag, AgenticRag, GraphRag)]


def infos_for(corpus: Corpus, profile: Profile) -> list[RagInfo]:
    """이 자료에서 쓸 수 있는 RAG. 관계나 거르는 규칙이 없으면 그 RAG는 빠진다."""
    missing = {name for name, there in (("graph", corpus.triples), ("metadata", profile.movie_metadata)) if not there}
    return [profile.adapt_info(i) for i in RAG_INFOS if i.id not in missing]


def build_rags(corpus: Corpus, vectors: Mapping[str, object], embedder: Embedder, chat: ChatModel,
               profile: Profile = MOVIES) -> dict[str, Rag]:
    chunks = corpus.chunks
    if profile.words:
        chat = ProfiledChat(chat, profile)
    graph = GraphSearch(build_graph(normalize(corpus.triples))) if corpus.triples else None
    rags: list[Rag] = []
    if "chunk" in vectors:
        v = VectorSearch(vectors["chunk"], embedder)
        bm25 = Bm25Search(chunks, profile.split)
        rags += [NaiveRag(chunks, v, chat), HybridRag(chunks, bm25, v, chat), MultiQueryRag(chunks, v, chat),
                 HydeRag(chunks, v, chat),
                 RerankRag(chunks, v, chat), CorrectiveRag(chunks, v, chat),
                 AgenticRag(AgentTools(corpus.documents, chunks, v, bm25, graph), chat)]
        if profile.movie_metadata:
            rags.append(MetadataRag(chunks, read_metadata(corpus.documents), v, chat))
    if "child" in vectors:
        rags.append(ParentChildRag(chunks, corpus.children, corpus.parent_of, VectorSearch(vectors["child"], embedder), chat))
    if graph:
        rags.append(GraphRag(graph, chat))
    return {r.info.id: r for r in rags}
