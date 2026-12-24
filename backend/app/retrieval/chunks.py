"""
무엇: 문서를 청크로 자르는 부품
하는 일: 800자씩, 120자를 겹쳐 자른다
근거: docs/03-rag-survey.md "앞의 세 방식", 노트북 셀 42
이력: 2026-12-24 처음 만듦
"""
from collections.abc import Iterable

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import settings
from app.domain.models import Chunk, Document


def split_documents(documents: Iterable[Document]) -> list[Chunk]:
    splitter = RecursiveCharacterTextSplitter(chunk_size=settings.CHUNK_SIZE, chunk_overlap=settings.CHUNK_OVERLAP)
    return [Chunk(title=d.title, text=piece) for d in documents for piece in splitter.split_text(d.text)]
