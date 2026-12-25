"""
무엇: 질문 하나를 실행하고 기록하는 흐름
하는 일: RAG를 부르고, 성공이든 실패든 로그에 남긴다
근거: docs/02-architecture.md "질문 하나가 지나는 길"
이력: 2026-12-24 처음 만듦
"""
import logging
import sqlite3
from dataclasses import asdict
from time import perf_counter

from app.adapters.log_store import LogStore
from app.config import settings
from app.domain.models import ChunkEvidence, FactEvidence, RagResult, WebEvidence
from app.domain.ports import LlmError
from app.services.library import Library

log = logging.getLogger("rag_playground")


_KINDS = {ChunkEvidence: "chunk", FactEvidence: "triple", WebEvidence: "web"}


class AskFailed(Exception):
    def __init__(self, code: str, log_id: int | None):
        super().__init__(code)
        self.code, self.log_id = code, log_id


def _result_fields(r: RagResult) -> dict:
    evidence = [{"kind": _KINDS[type(e)], **asdict(e)} for e in r.evidence]
    return {"status": r.status, "answer": r.answer, "evidence": evidence,
            "candidates": [asdict(c) for c in r.candidates], "steps": [asdict(s) for s in r.steps],
            "elapsed_ms": r.elapsed_ms, "search_ms": r.search_ms, "llm_calls": r.llm_calls,
            "input_tokens": r.input_tokens, "output_tokens": r.output_tokens, "limit_reached": r.limit_reached, "web_searches": r.web_searches}


class AskService:
    def __init__(self, logs: LogStore):
        self._logs = logs

    def _save(self, row: dict) -> int | None:
        """기록에 실패해도 이미 비용을 낸 답변은 돌려준다. 이때 로그 번호는 없다."""
        try:
            return self._logs.add(row)
        except sqlite3.Error as e:
            log.error("로그 저장 실패: %s", type(e).__name__)
            return None

    def ask(self, library: Library, rag_id: str, question: str, compare_id: str | None,
            version: str | None = None, use_web: bool = False) -> dict:
        rag = library.rag(rag_id)
        used = rag.info.version(version)
        base = {"compare_id": compare_id, "dataset_id": library.dataset_id, "rag_id": rag_id, "question": question,
                "model": settings.CHAT_MODEL, "prompt_version": used.id if used else None}
        start = perf_counter()
        try:
            result = rag.run(question, version, library.web if use_web else None)
            fields = _result_fields(result)
        except Exception as e:
            code = e.code if isinstance(e, LlmError) else "internal_error"
            # 오류 원문은 화면과 로그 테이블에 남기지 않는다
            log.error("질문 실행 실패: %s (%s)", code, e if isinstance(e, LlmError) else type(e).__name__)
            elapsed = round((perf_counter() - start) * 1000)
            raise AskFailed(code, self._save({**base, "status": "error", "elapsed_ms": elapsed, "error_code": code})) from None
        if result.findings:
            log.warning("웹 검색 결과에서 수상한 글 %d건을 찾아 버렸습니다", len(result.findings))
            try:
                self._logs.add_findings(library.dataset_id, result.findings)
            except sqlite3.Error as e:
                log.error("수상한 글 기록 실패: %s", type(e).__name__)
        return {"log_id": self._save({**base, **fields}), **base, **fields,
                "findings": [asdict(f) for f in result.findings]}
