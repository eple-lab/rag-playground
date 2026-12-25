"""
무엇: 실행 로그를 SQLite에 저장하고 읽는 코드
하는 일: 질문 실행 기록과, 문서에서 찾은 수상한 글의 기록을 남긴다
근거: docs/05-data-model.md "로그 테이블", docs/decisions/0003-sqlite-log.md
이력: 2026-12-24 처음 만듦
"""
import json
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from app.domain.models import Finding

_SCHEMA = """
CREATE TABLE IF NOT EXISTS run_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    compare_id TEXT,
    dataset_id TEXT NOT NULL,
    rag_id TEXT NOT NULL,
    prompt_version TEXT,
    web_searches INTEGER,
    question TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ok', 'no_evidence', 'error')),
    answer TEXT,
    evidence_json TEXT NOT NULL DEFAULT '[]',
    candidates_json TEXT NOT NULL DEFAULT '[]',
    steps_json TEXT NOT NULL DEFAULT '[]',
    elapsed_ms INTEGER NOT NULL,
    search_ms INTEGER,
    model TEXT NOT NULL,
    llm_calls INTEGER,
    input_tokens INTEGER,
    output_tokens INTEGER,
    limit_reached INTEGER NOT NULL DEFAULT 0,
    error_code TEXT
);
CREATE TABLE IF NOT EXISTS scan_log (
    found_at TEXT NOT NULL,
    dataset_id TEXT NOT NULL,
    source TEXT NOT NULL,
    kind TEXT NOT NULL,
    snippet TEXT NOT NULL,
    UNIQUE (dataset_id, source, kind, snippet)
);
"""
_COLUMNS = ("compare_id", "dataset_id", "rag_id", "prompt_version", "web_searches", "question", "status", "answer", "evidence_json", "candidates_json",
            "steps_json", "elapsed_ms", "search_ms", "model", "llm_calls", "input_tokens", "output_tokens",
            "limit_reached", "error_code")
_JSON = ("evidence", "candidates", "steps")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class LogStore:
    def __init__(self, path: Path):
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript(_SCHEMA)
            # 예전에 만든 로그 파일에는 새 칸이 없다. 앞의 기록은 비워 둔다
            have = {r["name"] for r in db.execute("PRAGMA table_info(run_log)")}
            for name, kind in (("prompt_version", "TEXT"), ("web_searches", "INTEGER")):
                if name not in have:
                    db.execute(f"ALTER TABLE run_log ADD COLUMN {name} {kind}")

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self._path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def add(self, row: dict) -> int:
        row = dict(row)
        for name in _JSON:
            row[f"{name}_json"] = json.dumps(row.pop(name, []), ensure_ascii=False)
        values = [row.get(c) for c in _COLUMNS]
        values[_COLUMNS.index("limit_reached")] = int(bool(row.get("limit_reached")))
        marks = ", ".join("?" * (len(_COLUMNS) + 1))
        with self._db() as db:
            return db.execute(f"INSERT INTO run_log (created_at, {', '.join(_COLUMNS)}) VALUES ({marks})",
                              [_now(), *values]).lastrowid

    def page(self, page: int, size: int, **filters: str | None) -> tuple[int, list[dict]]:
        """(조건에 맞는 전체 수, 최신순 한 쪽). filters의 이름은 코드에서만 정한다."""
        used = {k: v for k, v in filters.items() if v is not None}
        assert used.keys() <= {"dataset_id", "rag_id", "status"}
        where = " AND ".join(f"{k} = ?" for k in used) or "1"
        with self._db() as db:
            total = db.execute(f"SELECT COUNT(*) FROM run_log WHERE {where}", list(used.values())).fetchone()[0]
            rows = db.execute(
                "SELECT id, created_at, compare_id, dataset_id, rag_id, prompt_version, web_searches, substr(question, 1, 80) AS question, status, "
                f"elapsed_ms, llm_calls, error_code FROM run_log WHERE {where} ORDER BY id DESC LIMIT ? OFFSET ?",
                [*used.values(), size, (page - 1) * size]).fetchall()
        return total, [dict(r) for r in rows]

    def get(self, log_id: int) -> dict | None:
        with self._db() as db:
            row = db.execute("SELECT * FROM run_log WHERE id = ?", [log_id]).fetchone()
        if row is None:
            return None
        out = dict(row)
        for name in _JSON:
            out[name] = json.loads(out.pop(f"{name}_json"))
        out["limit_reached"] = bool(out["limit_reached"])
        return out

    def delete(self, ids: Sequence[int]) -> int:
        with self._db() as db:
            return db.execute(f"DELETE FROM run_log WHERE id IN ({', '.join('?' * len(ids))})", list(ids)).rowcount

    def add_findings(self, dataset_id: str, findings: Sequence[Finding]) -> None:
        """서버를 다시 켜도 같은 것을 두 번 적지 않는다."""
        with self._db() as db:
            db.executemany("INSERT OR IGNORE INTO scan_log VALUES (?, ?, ?, ?, ?)",
                           [(_now(), dataset_id, f.source, f.kind, f.snippet) for f in findings])
