"""
무엇: 교재 영화 데이터를 읽는 코드
하는 일: 문서 80건, 골든셋 질문, 미리 뽑은 삼중항을 프로그램이 쓰는 모양으로 바꾼다
근거: docs/05-data-model.md, 노트북 셀 34·37·74
이력: 2026-12-24 처음 만듦
"""
import json
from pathlib import Path

from app.domain.models import Document, Question, Triple


def load_documents(source: Path) -> list[Document]:
    base = source / "cinephile_kb_80"
    manifest = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
    kinds = {d["title"]: d["type"] for d in manifest["docs"]}
    out = []
    for path in sorted((base / "docs").glob("*.md"), key=lambda p: p.name):
        title = path.name[:-3].replace("_", " ")
        out.append(Document(title=title, kind=kinds[title], text=path.read_text(encoding="utf-8")))
    return out


def load_questions(source: Path) -> list[Question]:
    gold = json.loads((source / "cinephile_goldenset.json").read_text(encoding="utf-8"))
    return [Question(id=q["id"], kind=q["kind"], text=q["user_input"]) for q in gold["items"]]


def load_triples(path: Path) -> list[Triple]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    return [Triple(head=r["h"], head_type=r["h_type"], relation=r["r"], tail=r["t"], tail_type=r["t_type"],
                   props=r.get("props") or {}, source=r["source"]) for r in rows]
