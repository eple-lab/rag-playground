# API 계약

상태: 서버 구현 완료 (2026-12-24). 구현하면서 바뀌면 이 문서를 먼저 고친다.

| 방식 | 주소 | 하는 일 |
| --- | --- | --- |
| GET | `/api/status` | API 키가 있는지, 색인(`vectors`)마다 준비됐는지, 만드는 중인지, 문서에서 찾은 수상한 글, 개인정보가 있어 뺀 파일(`skipped`) |
| GET | `/api/rags` | 그 자료에서 쓸 수 있는 RAG 목록: 이름, 묶음, 설명, 예상 LLM 호출 수(최소, 최대), 필요한 색인, 지시문의 판. 화면이 탭과 확인 팝업에 쓴다 |
| GET | `/api/datasets` | 쓸 수 있는 자료 목록과 종류·관계의 한글 이름. `movies`와 `docs` |
| GET | `/api/samples` | 예시 질문 |
| POST | `/api/ask` | RAG 하나로 질문 실행 |
| POST | `/api/index` | 벡터 만들기. `names`에 `chunk`, `child` 중 필요한 것을 넣는다. 이미 있으면 건너뛴다 |
| GET | `/api/documents` | 문서 목록 (`type`, `q`로 거르기) |
| GET | `/api/documents/{id}` | 문서 원문 |
| GET | `/api/logs` | 로그 목록 (`rag_id`, `status`, `page`) |
| GET | `/api/logs/{id}` | 로그 상세 |
| POST | `/api/logs/delete` | 고른 로그 삭제 |

## 질문 실행
요청:
```json
{"dataset_id": "movies", "rag_id": "graph", "question": "영화 《기생충》의 감독은 누구인가?", "compare_id": null}
```

응답(값은 모양을 보여 주는 예시이고 실제 실행 결과가 아니다):
```json
{
  "log_id": 12,
  "rag_id": "graph",
  "status": "ok",
  "answer": "...",
  "evidence": [
    {"kind": "triple", "head": "봉준호", "relation": "DIRECTED", "tail": "기생충", "sources": ["기생충 (영화)"]}
  ],
  "candidates": [],
  "steps": [
    {"name": "route", "title": "질문 종류", "detail": "바로 이어진 것을 묻는 질문"},
    {"name": "find_seeds", "title": "시작 이름 찾기", "detail": "기생충"}
  ],
  "llm_calls": 1,
  "limit_reached": false,
  "elapsed_ms": 0,
  "search_ms": 0,
  "tokens": {"input": 0, "output": 0}
}
```
- 청크를 쓰는 방식은 `evidence`에 `{"kind": "chunk", "title": "...", "text": "...", "rank": 1, "note": "유사도 0.48", "extra": {}}`를 담는다. `note`는 화면에 그대로 보여 줄 글이고, `highlight`는 청크 안에서 실제로 맞은 부분이다.
- 웹에서 찾은 것은 `{"kind": "web", "query": "...", "text": "...", "sources": [{"title": "...", "url": "..."}]}`이다. `extra`에는 처음 순위나 맞은 자식 조각처럼 방식마다 다른 정보를 넣는다.
- `candidates`는 GraphRAG만 채운다.
- `steps`는 모든 방식이 채운다. 거친 순서대로 담는다.

예시 질문, 색인 만들기, 문서 목록, 로그 목록도 `dataset_id`를 받는다.

## 입력 검사
| 값 | 규칙 |
| --- | --- |
| `question` | 앞뒤 공백을 뗀 뒤 1~500자 |
| `rag_id` | `/api/rags`에 있는 값만 |
| `dataset_id` | `/api/datasets`에 있는 값만 |
| `compare_id` | 비우거나 UUID |
| `prompt_version` | 비우거나 그 RAG에 있는 판. 비우면 기본 판을 쓴다 |
| `web` | `true`나 `false`. 비우면 `false`. 웹을 쓸 수 없는 RAG나 자료에서 `true`면 거절한다 |
| 문서 `id` | 서버가 가진 목록의 번호만. 파일 경로는 받지 않는다 |
| 삭제할 로그 | 1~100개의 번호 |

## 오류
오류는 `{"code": "...", "message": "..."}` 모양으로 돌려준다.

| 상태 | `code` | 때 |
| --- | --- | --- |
| 422 | `invalid_input` | 입력 검사에 걸림 |
| 404 | `not_found` | 없는 문서나 로그 |
| 403 | `forbidden_origin` | 다른 웹사이트에서 온 요청 |
| 409 | `index_not_ready` | 필요한 색인 없이 실행 |
| 409 | `index_busy` | 색인을 만드는 중에 또 만들기 |
| 503 | `api_key_missing` | API 키가 없음 |
| 502 | `llm_key_rejected` | OpenAI가 API 키를 거절 |
| 502 | `llm_quota` | OpenAI 사용 한도를 다 씀 |
| 502 | `llm_rate_limited` | 짧은 시간에 너무 많이 요청 |
| 502 | `llm_model_unavailable` | 이 키로 쓸 수 없는 모델 |
| 502 | `llm_timeout` | 답이 너무 늦음 |
| 502 | `llm_offline` | OpenAI에 연결하지 못함 |
| 502 | `llm_failed` | 그 밖의 OpenAI 호출 실패 |
| 500 | `internal_error` | 그 밖의 문제 |

질문을 실행하다 실패하면 `log_id`도 함께 준다. OpenAI 실패는 **사용자가 할 일이 달라지는 만큼** 나눴다. 로그 상세의 `error_message`는 같은 문구다.
