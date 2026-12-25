"""
무엇: 서버를 켜는 곳
하는 일: 데이터와 API 키를 읽어 부품을 잇고, 이 PC에서만 접속되는 서버를 켠다
실행: backend 폴더에서 uv run python -m app.main
근거: docs/02-architecture.md, docs/07-security.md
이력: 2026-12-24 처음 만듦
"""
import logging
import os
from collections.abc import Sequence

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.adapters.log_store import LogStore
from app.adapters.movie_files import load_documents, load_questions, load_triples
from app.api.routes import build_router, install_guards
from app.config import settings
from app.services.ask import AskService
from app.services.library import Library

log = logging.getLogger("rag_playground")


def create_app(libraries: Sequence[Library], logs: LogStore) -> FastAPI:
    app = FastAPI(title="rag-playground", docs_url=None, redoc_url=None)
    install_guards(app)
    app.add_middleware(CORSMiddleware, allow_origins=settings.ALLOWED_ORIGINS, allow_methods=["GET", "POST"],
                       allow_headers=["Content-Type"])
    # 다른 도메인 이름으로 돌려 접속하는 공격(DNS rebinding)을 막는다
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    for x in libraries:
        logs.add_findings(x.dataset_id, x.findings)
        if x.findings:
            log.warning("%s 자료에서 수상한 글 %d건을 찾았습니다", x.dataset_id, len(x.findings))
    app.include_router(build_router({x.dataset_id: x for x in libraries}, logs, AskService(logs)))
    return app


def load_movies() -> Library:
    source = settings.source_dir("movies")
    if not source.exists():
        raise SystemExit("data/source/movies가 없습니다. docs/05-data-model.md를 보고 데이터를 받아 주세요.")
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    chat = embedder = web = None
    if key:
        from app.adapters.openai_client import OpenAIChat, OpenAIEmbedder
        from app.adapters.openai_web import OpenAIWebSearch
        chat, embedder, web = OpenAIChat(key), OpenAIEmbedder(key), OpenAIWebSearch(key)
    return Library("movies", "한국 영화 위키백과", load_documents(source), load_questions(source),
                   load_triples(settings.triples_path("movies")), settings.index_dir("movies"), chat, embedder, web)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    # 요청 주소를 줄마다 찍는 라이브러리 기록은 끈다
    logging.getLogger("httpx").setLevel(logging.WARNING)
    load_dotenv(settings.REPO_DIR / ".env", encoding="utf-8-sig")
    # LangChain이 질문과 답변을 외부 추적 서비스로 보내지 않게 한다
    os.environ["LANGSMITH_TRACING"] = os.environ["LANGCHAIN_TRACING_V2"] = "false"
    app = create_app([load_movies()], LogStore(settings.log_db_path()))
    uvicorn.run(app, host=settings.HOST, port=settings.PORT)


if __name__ == "__main__":
    main()
