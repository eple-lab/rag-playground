# 데이터 모델

상태: Claude 제안

## 원본 데이터
노트북이 GitHub 저장소 `88chacha/cinephile-agent-data`에서 받는다(셀 9, 74). 2026-12-24에 내려받아 확인했다. 원본은 `data/raw/`, 압축을 푼 것은 `data/source/movies/`에 있다.

| 파일 | 내용 | 쓰는 곳 | 크기 |
| --- | --- | --- | --- |
| `data/cinephile_d42_data.zip` | 문서 80건, 문서 목록, 골든셋, 한글 글꼴 | 모든 RAG, 데이터 목록 | 1,799,168바이트 (약 1.7MiB) |
| `data/prebuilt/triples_gpt-5.6-luna.json` | 미리 뽑은 삼중항 | GraphRAG, Agentic RAG | 653,198바이트 (약 0.6MiB) |

- 저장소의 마지막 push는 2026-12-23이다. 내용이 바뀔 수 있으므로 `main` 대신 확인한 커밋 `19449c32e7c42e471425ad13c54f3b22b13bb230`에서 받았다. 받은 파일의 SHA-256:
  - zip: `f30002209031627336fa389d59a6f84a319835e0e621442b6b3feb68fa6e9521`
  - 삼중항: `8402a960a9c7d296434943e7ddf9c722724f456133135974992e1643b4a9602c`
- 저장소에 라이선스 표시가 없다(GitHub 조회 기준). 데이터는 git에 올리지 않고 PC에만 둔다.
- 문서는 한국어 위키백과 글이고 CC BY-SA 라이선스다(셀 33). 화면과 README에 출처를 적는다.
- 문서 제목은 파일 이름에서 확장자를 떼고 밑줄을 공백으로 바꾼 것이다(셀 34).

### 받은 데이터 확인 (2026-12-24)
| 항목 | 기대 (노트북 설명) | 실제 |
| --- | --- | --- |
| 문서 | 80건: 영화 33, 인물 28, 회사 11, 시상식 8 | 같음. 빈 문서 없음 |
| 골든셋 | 15문항, 전역 2개 | 같음. 단순 3, 추천 10, 전역 2 |
| 문서 길이 | 설명 없음 | 109~55,384자, 모두 351,417자 |
| 삼중항 | 설명 없음 | 3,037개, 문서 69건에서 나옴. 11건에서는 하나도 나오지 않음 |
| 숨은 지시문 | 없어야 함 | HTML 주석, 숨김 스타일, 태그, 보이지 않는 글자 0건. 지시문처럼 보인 2건은 "동료들의 말도 무시하고" 같은 평범한 문장 |

삼중항의 관계별 개수: `WON_AWARD` 1,183, `ACTED_IN` 1,062, `DIRECTED` 371, `HAS_GENRE` 138, `PRODUCED_OR_DISTRIBUTED_BY` 98, `HAS_THEME` 94, `SET_IN` 91. 정규화하기 전의 수다.

종류 값은 영어다: `Film`, `Person`, `Organization`, `Award`. 화면에서는 한글로 바꿔 보여 준다.

## 만들어 두는 파일
| 파일 | 내용 | 다시 만드는 때 |
| --- | --- | --- |
| `data/index/<dataset_id>/chunk_vectors.npy` | 청크 벡터 | 문서, 청크 설정, 임베딩 모델이 바뀔 때 |
| `data/index/<dataset_id>/child_vectors.npy` | 부모 문서 검색용 200자 조각 2,864개의 벡터 | 위와 같음 |
| `data/index/<dataset_id>/<벡터 이름>.meta.json` | 모델 이름, 청크 수, 청크 내용과 벡터 파일의 SHA-256, 글마다의 지문 | 벡터와 함께 |
| `data/cache/original_*.json` | 원본 노트북의 결과. 테스트가 비교할 때 쓴다 | 노트북, 데이터, 라이브러리가 바뀌면 테스트가 알아서 |
| `data/logs/playground.db` | 실행 로그 | 다시 만들지 않는다 |

원본 노트북은 벡터 파일이 있으면 무조건 다시 쓴다(셀 45). 청크 설정을 바꾸면 청크와 벡터가 어긋날 수 있어 `.meta.json`으로 맞는지 확인하고, 다르면 쓰지 않는다.

BM25 색인과 그래프는 LLM 호출 없이 만들 수 있으므로 서버를 켤 때 만든다.

## 로그 테이블 `run_log`
| 칸 | 형식 | 설명 |
| --- | --- | --- |
| `id` | INTEGER | 로그 번호 |
| `created_at` | TEXT | 실행 시각 (UTC, 화면에서는 한국 시각) |
| `compare_id` | TEXT, 비울 수 있음 | 비교로 함께 실행한 로그를 묶는 값 |
| `dataset_id` | TEXT | 쓴 자료. 처음에는 `movies` 하나 |
| `rag_id` | TEXT | [RAG 10가지](10-rag-methods.md)의 `rag_id` |
| `prompt_version` | TEXT, 비울 수 있음 | 지시문의 판. 판이 없는 RAG와 2026-12-25 전의 로그는 비어 있다 |
| `web_searches` | INTEGER, 비울 수 있음 | 웹을 검색한 횟수. 2026-12-25 전의 로그는 비어 있다 |
| `question` | TEXT | 질문 |
| `status` | TEXT | `ok`, `no_evidence`, `error` |
| `answer` | TEXT, 비울 수 있음 | 답변 |
| `evidence_json` | TEXT | 찾은 근거 |
| `candidates_json` | TEXT | GraphRAG의 추천 후보와 경로 |
| `steps_json` | TEXT | 거친 단계. 바꾼 질문, 순위 변화, 고른 도구 등 |
| `elapsed_ms` | INTEGER | 전체 걸린 시간 |
| `search_ms` | INTEGER, 비울 수 있음 | 근거를 찾는 데 걸린 시간 |
| `model` | TEXT | 답변 모델 |
| `llm_calls` | INTEGER, 비울 수 있음 | LLM을 부른 횟수. 중간에 실패하면 비운다 |
| `input_tokens`, `output_tokens` | INTEGER, 비울 수 있음 | 모든 LLM 호출의 토큰을 더한 값 |
| `limit_reached` | INTEGER | 횟수 상한에 걸렸으면 1 |
| `error_code` | TEXT, 비울 수 있음 | 오류 종류. 원문 메시지는 남기지 않는다 |

- `no_evidence`는 GraphRAG가 LLM을 부르지 않고 멈춘 경우다. LLM이 스스로 "근거가 부족합니다"라고 답하면 `ok`다.
- API 키와 요청 헤더는 어떤 칸에도 남기지 않는다.

색인이나 키가 없어 실행하지 못한 질문은 남기지 않는다. 로그 저장이 실패하면 답변은 화면에 주고 로그 번호만 비운다. 이미 비용을 낸 답변을 잃지 않기 위해서다.

## 검사 테이블 `scan_log`
문서와 웹 검색 결과에서 찾은 숨은 지시문을 남긴다. 웹이면 `source`가 주소다. 칸은 `found_at`, `dataset_id`, `source`(문서 제목), `kind`(숨김 방식), `snippet`(문장 일부)이다. 서버를 다시 켜도 같은 것을 두 번 적지 않는다.

## 메타데이터
메타데이터 필터링이 쓸 정보다.

| 정보 | 어디서 | 상태 |
| --- | --- | --- |
| 문서 종류 | `manifest.json`의 `type` (셀 34) | 노트북에서 사용 확인 |
| 제목 | 파일 이름 (셀 34) | 노트북에서 사용 확인 |
| 분류 태그 | 문서의 `분류:` 줄 | 80건 모두 있음. 장르, 소재, 배경, 배급사도 들어 있다 |
| 개봉 연도 | 분류 태그의 "2017년 영화" 모양 | 영화 33건 중 31건에서 뽑을 수 있음 |
