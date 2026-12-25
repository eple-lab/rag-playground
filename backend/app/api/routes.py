"""
무엇: 화면이 부르는 주소
하는 일: 값을 검사해 서비스에 넘기고, 결과와 오류를 정해진 모양으로 돌려준다
근거: docs/06-api.md
이력: 2026-12-24 처음 만듦
"""
from collections.abc import Mapping
from dataclasses import asdict
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, FastAPI, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.adapters.log_store import LogStore
from app.api.schemas import MAX_ID, AskBody, DeleteLogsBody, IndexBody, ShortName, StatusName
from app.config import settings
from app.domain.ports import LlmError
from app.rag.prompt_versions import ROLE_LABELS
from app.services.ask import AskFailed, AskService
from app.services.library import ApiKeyMissing, IndexBusy, IndexNotReady, Library

MESSAGES = {
    "invalid_input": (422, "입력값을 확인해 주세요."),
    "not_found": (404, "찾을 수 없어요."),
    "forbidden_origin": (403, "허용하지 않은 화면에서 온 요청이에요."),
    "index_not_ready": (409, "색인을 먼저 만들어 주세요."),
    "index_busy": (409, "색인을 만드는 중이에요."),
    "api_key_missing": (503, ".env에 OPENAI_API_KEY를 넣고 서버를 다시 켜 주세요."),
    "llm_failed": (502, "OpenAI 호출에 실패했어요."),
    "llm_key_rejected": (502, "OpenAI가 API 키를 거절했어요. .env의 키를 확인하고 서버를 다시 켜 주세요."),
    "llm_quota": (502, "OpenAI 사용 한도를 다 썼어요. OpenAI의 결제 화면에서 남은 금액을 확인해 주세요."),
    "llm_rate_limited": (502, "OpenAI에 짧은 시간에 너무 많이 요청했어요. 잠시 뒤에 다시 해 주세요."),
    "llm_model_unavailable": (502, "이 API 키로는 쓸 수 없는 모델이에요. OpenAI에서 키의 권한을 확인해 주세요."),
    "llm_timeout": (502, "OpenAI의 답이 너무 늦어 멈췄어요. 잠시 뒤에 다시 해 주세요."),
    "llm_offline": (502, "OpenAI에 연결하지 못했어요. 인터넷 연결을 확인해 주세요."),
    "internal_error": (500, "서버에서 문제가 생겼어요."),
}


def error(code: str, message: str | None = None, **extra) -> JSONResponse:
    status, default = MESSAGES[code]
    return JSONResponse({"code": code, "message": message or default, **extra}, status_code=status)


class ApiError(Exception):
    def __init__(self, code: str, message: str | None = None):
        self.code, self.message = code, message


def install_guards(app: FastAPI) -> None:
    """오류 모양을 하나로 맞추고, 다른 웹사이트가 이 서버를 몰래 부르지 못하게 한다."""

    @app.middleware("http")
    async def check_origin(request: Request, call_next):
        origin = request.headers.get("origin")
        if request.method not in ("GET", "HEAD", "OPTIONS") and origin is not None:
            same = urlsplit(origin).netloc == request.headers.get("host")
            if not same and origin not in settings.ALLOWED_ORIGINS:
                return error("forbidden_origin")
        return await call_next(request)

    @app.exception_handler(RequestValidationError)
    async def _invalid(_, exc: RequestValidationError):
        fields = {str(e["loc"][-1]) for e in exc.errors() if e.get("loc")}
        if "question" in fields:
            return error("invalid_input", f"질문은 1~{settings.MAX_QUESTION_CHARS}자로 써 주세요.")
        return error("invalid_input")

    @app.exception_handler(HTTPException)
    async def _http(_, exc: HTTPException):
        return error("not_found") if exc.status_code == 404 else JSONResponse(
            {"code": "invalid_input", "message": MESSAGES["invalid_input"][1]}, status_code=exc.status_code)

    @app.exception_handler(ApiError)
    async def _api(_, exc: ApiError):
        return error(exc.code, exc.message)

    @app.exception_handler(LlmError)
    async def _llm(_, exc: LlmError):
        return error(exc.code)

    @app.exception_handler(AskFailed)
    async def _ask(_, exc: AskFailed):
        return error(exc.code, log_id=exc.log_id)

    for kind, code in ((ApiKeyMissing, "api_key_missing"), (IndexNotReady, "index_not_ready"),
                       (IndexBusy, "index_busy"), (Exception, "internal_error")):
        app.add_exception_handler(kind, lambda _, __, code=code: error(code))


def _intro(text: str) -> str:
    """목록에 보여 줄 본문 첫 부분. 제목 줄과 분류 줄은 뺀다."""
    body = " ".join(x for x in text.splitlines() if x.strip() and not x.startswith(("#", "분류:")))
    return body[:90]


def build_router(libraries: Mapping[str, Library], logs: LogStore, asker: AskService) -> APIRouter:
    api = APIRouter(prefix="/api")

    def library(dataset_id: str) -> Library:
        if dataset_id not in libraries:
            raise ApiError("invalid_input", "없는 자료예요.")
        return libraries[dataset_id]

    @api.get("/datasets")
    def datasets():
        return [{"id": x.dataset_id, "name": x.name, "document_count": len(x.documents),
                 "type_labels": x.profile.type_labels, "relation_labels": x.profile.relation_labels,
                 "source_note": x.profile.source_note, "placeholder": x.profile.placeholder,
                 "prompt_labels": ROLE_LABELS, "web_allowed": x.web is not None} for x in libraries.values()]

    @api.get("/status")
    def status(dataset_id: ShortName = "movies"):
        x = library(dataset_id)
        return {"dataset_id": x.dataset_id, "api_key_ready": x.api_key_ready, "index_building": x.index_building,
                "vectors": x.vectors,
                "findings": [asdict(f) for f in x.findings],
                "skipped": [{"file": f, "kinds": k} for f, k in x.skipped]}

    @api.get("/rags")
    def rags(dataset_id: ShortName = "movies"):
        return [asdict(i) for i in library(dataset_id).infos]

    @api.get("/samples")
    def samples(dataset_id: ShortName = "movies"):
        # 전역 질문은 자료 전체를 요약해야 해서 지금 RAG들의 범위 밖이다
        return [asdict(q) for q in library(dataset_id).questions if q.kind != "전역"]

    @api.post("/ask")
    def ask(body: AskBody):
        x = library(body.dataset_id)
        info = next((i for i in x.infos if i.id == body.rag_id), None)
        if info is None:
            raise ApiError("invalid_input", "이 자료에는 없는 RAG예요.")
        if body.prompt_version and body.prompt_version not in {v.id for v in info.prompt_versions}:
            raise ApiError("invalid_input", "없는 지시문 판이에요.")
        if body.web and (x.web is None and x.api_key_ready or not info.max_web_searches):
            raise ApiError("invalid_input", "이 자료나 RAG에서는 웹 검색을 쓸 수 없어요.")
        r = asker.ask(x, body.rag_id, body.question,
                      str(body.compare_id) if body.compare_id else None, body.prompt_version, body.web)
        r["tokens"] = {"input": r.pop("input_tokens"), "output": r.pop("output_tokens")}
        return r

    @api.post("/index")
    def index(body: IndexBody):
        return {"created": library(body.dataset_id).build_index(body.names)}

    @api.get("/documents")
    def documents(dataset_id: ShortName = "movies", type: ShortName | None = None,
                  q: Annotated[str, Query(max_length=100)] = ""):
        x = library(dataset_id)
        if type is not None and type not in x.profile.type_labels:
            raise ApiError("invalid_input")
        word = q.strip().casefold()
        return [{"id": i, "title": d.title, "type": d.kind, "chars": len(d.text), "intro": _intro(d.text)}
                for i, d in enumerate(x.documents, start=1)
                if (type is None or d.kind == type) and word in d.title.casefold()]

    @api.get("/documents/{doc_id}")
    def document(doc_id: Annotated[int, Path(ge=1, le=MAX_ID)], dataset_id: ShortName = "movies"):
        docs = library(dataset_id).documents
        if doc_id > len(docs):
            raise ApiError("not_found")
        d = docs[doc_id - 1]
        return {"id": doc_id, "title": d.title, "type": d.kind, "chars": len(d.text), "text": d.text}

    @api.get("/logs")
    def log_list(dataset_id: ShortName | None = None, rag_id: ShortName | None = None,
                 status: StatusName | None = None, page: Annotated[int, Query(ge=1, le=100_000)] = 1):
        total, items = logs.page(page, settings.LOG_PAGE_SIZE, dataset_id=dataset_id, rag_id=rag_id, status=status)
        return {"total": total, "page": page, "page_size": settings.LOG_PAGE_SIZE, "items": items}

    @api.get("/logs/{log_id}")
    def log_detail(log_id: Annotated[int, Path(ge=1, le=MAX_ID)]):
        row = logs.get(log_id)
        if row is None:
            raise ApiError("not_found")
        known = MESSAGES.get(row["error_code"] or "")
        return {**row, "error_message": known[1] if known else None}

    @api.post("/logs/delete")
    def delete_logs(body: DeleteLogsBody):
        return {"deleted": logs.delete(body.ids)}

    return api
