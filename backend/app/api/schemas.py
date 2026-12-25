"""
무엇: API가 받는 값의 모양과 검사
하는 일: 길이, 종류, 범위를 벗어난 값을 서비스에 닿기 전에 막는다
근거: docs/06-api.md "입력 검사"
이력: 2026-12-24 처음 만듦
"""
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints

from app.config import settings

MAX_ID = 2**63 - 1   # SQLite 정수의 끝
RowId = Annotated[int, Field(ge=1, le=MAX_ID)]
ShortName = Annotated[str, StringConstraints(min_length=1, max_length=40)]
KindName = Literal["Film", "Person", "Organization", "Award"]
VectorName = Literal["chunk", "child"]
StatusName = Literal["ok", "no_evidence", "error"]


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AskBody(_Body):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=settings.MAX_QUESTION_CHARS)]
    rag_id: ShortName
    dataset_id: ShortName = "movies"
    compare_id: UUID | None = None
    prompt_version: ShortName | None = None
    web: StrictBool = False


class IndexBody(_Body):
    dataset_id: ShortName = "movies"
    names: Annotated[list[VectorName], Field(min_length=1, max_length=2)]


class DeleteLogsBody(_Body):
    ids: Annotated[list[RowId], Field(min_length=1, max_length=100)]
