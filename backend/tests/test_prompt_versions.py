"""
무엇: 지시문의 판 테스트
하는 일: 고른 판이 실제로 쓰이고 로그에 남는지, 어느 판이든 안전 규칙이 붙는지, 옛 판이 바뀌지 않는지 본다
근거: docs/decisions/0018-prompt-versions.md
이력: 2026-12-25 처음 만듦
"""
import hashlib
import json
import sqlite3

import pytest

from app.adapters.log_store import LogStore
from app.assembly import RAG_INFOS
from app.rag.prompt_versions import ROLE_LABELS
from app.rag.prompts import SAFETY_RULES
from tests.test_api import Server
from tests.test_second_round import Q, make

VERSIONED = [i for i in RAG_INFOS if i.prompt_versions]
CASES = [(i.id, v.id) for i in VERSIONED for v in i.prompt_versions]

# 판을 고치면 옛 기록이 가리키는 지시문이 달라진다. 고칠 일이 있으면 새 판을 더하고 여기에 한 줄 더한다
FINGERPRINTS = {
    "multi_query/v1": "fe06efe4b62f50b9",
    "multi_query/v2": "0dfd5e61d12b0c67",
    "corrective/v1": "6fc320c8b9f8ebfc",
    "corrective/v2": "abcd666f53c81027",
    "corrective/v3": "9e8b1181fd578e26",
    "agentic/v1": "a5c4c838ce24322c",
    "agentic/v2": "be7cd7ab8178bb45",
}


def _fingerprint(version):
    return hashlib.sha256(json.dumps(version.texts, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def test_published_versions_never_change():
    assert {f"{i.id}/{v.id}": _fingerprint(v) for i in VERSIONED for v in i.prompt_versions} == FINGERPRINTS


def test_every_versioned_rag_has_a_valid_default():
    # 기본 판은 재 보고 eple이 정한다(D-0018)
    assert {i.id: i.default_version for i in VERSIONED} == {"multi_query": "v2", "corrective": "v1", "agentic": "v2"}
    for i in RAG_INFOS:
        assert (i.default_version in {v.id for v in i.prompt_versions}) if i.prompt_versions else i.default_version is None
        for v in i.prompt_versions:
            assert v.based_on is None or v.based_on in {x.id for x in i.prompt_versions}
            assert v.name and v.note and set(v.texts) <= set(ROLE_LABELS)
            assert not any("안전 규칙" in t for t in v.texts.values())


@pytest.mark.parametrize("rag_id, version", CASES)
def test_chosen_version_is_what_the_llm_reads(corpus, vectors, rag_id, version):
    info = next(i for i in VERSIONED if i.id == rag_id)
    rags, chat = make(corpus, vectors)
    rags[rag_id].run(Q, version)
    text = next(iter(info.version(version).texts.values()))
    system = chat.calls[0][0]
    # 쿼리 확장은 자료가 아니라 질문만 읽어 안전 규칙을 붙이지 않는다
    tail = "" if rag_id == "multi_query" else f"\n\n{SAFETY_RULES}"
    head, _, rest = text.partition("{도구}")
    assert system.startswith(head) and system.endswith((rest or head) + tail) and "{도구}" not in system
    if not rest:
        assert system == text + tail


def test_safety_rules_reach_every_judging_step(corpus, vectors):
    for version in ("v1", "v2"):
        rags, chat = make(corpus, vectors, '{"relevant": [1], "enough": true}', "답", '{"supported": true}')
        rags["corrective"].run(Q, version)
        assert len(chat.calls) == 3 and all(SAFETY_RULES in s for s, _ in chat.calls)


def test_version_is_logged_and_default_is_used(tmp_path):
    server = Server(tmp_path)
    server.build()
    for asked, used in (("v1", "v1"), ("v2", "v2"), (None, "v2")):
        body = server.ask(rag_id="multi_query", prompt_version=asked).json()
        assert body["prompt_version"] == used
        assert server.http.get(f"/api/logs/{body['log_id']}").json()["prompt_version"] == used
    assert [x["prompt_version"] for x in server.logs()["items"]] == ["v2", "v2", "v1"]
    assert server.ask(rag_id="naive").json()["prompt_version"] is None


@pytest.mark.parametrize("rag_id, version", [("multi_query", "v9"), ("naive", "v1"), ("agentic", "x" * 41), ("agentic", "")])
def test_unknown_version_is_rejected_before_spending(tmp_path, rag_id, version):
    server = Server(tmp_path)
    server.build()
    r = server.ask(rag_id=rag_id, prompt_version=version)
    assert (r.status_code, r.json()["code"]) == (422, "invalid_input")
    assert server.chat.calls == [] and server.logs()["total"] == 0


def test_old_log_file_gets_the_new_column(tmp_path):
    path = tmp_path / "log.db"
    LogStore(path)
    db = sqlite3.connect(path)
    db.execute("ALTER TABLE run_log DROP COLUMN prompt_version")
    db.execute("INSERT INTO run_log (created_at, dataset_id, rag_id, question, status, elapsed_ms, model) "
               "VALUES ('2026-12-24T00:00:00+00:00', 'movies', 'agentic', '옛 질문', 'ok', 1, 'm')")
    db.commit()
    db.close()
    for _ in range(2):   # 두 번 열어도 괜찮다
        store = LogStore(path)
    assert store.get(1)["question"] == "옛 질문" and store.get(1)["prompt_version"] is None


def test_third_corrective_version_changes_only_the_first_check():
    v = {x.id: x for i in VERSIONED if i.id == "corrective" for x in i.prompt_versions}
    assert v["v3"].based_on == "v1" and v["v3"].texts["grade"] != v["v1"].texts["grade"]
    assert {k: t for k, t in v["v3"].texts.items() if k != "grade"} == {k: t for k, t in v["v1"].texts.items() if k != "grade"}
    # 1판의 줄은 모두 남아 있다
    assert set(v["v1"].texts["grade"].splitlines()) < set(v["v3"].texts["grade"].splitlines())
