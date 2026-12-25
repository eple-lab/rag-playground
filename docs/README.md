# rag-playground 문서

같은 영화 문서로 RAG 10가지를 탭으로 나눠 돌려 보고 비교하는 웹 화면의 문서다.
PRD는 2026-12-24에 확정했고 계속 고쳐 나간다. 지금은 **RAG 10가지를 모두 만든 단계**다. 10가지 모두 실제 OpenAI로 돌아가는 것을 확인했다. 웹 검색 스위치도 실제로 돌아간다. 이 저장소의 docs도 두 번째 자료로 넣어 질문할 수 있다.

## 목차
| 문서 | 내용 | 이럴 때 읽는다 |
| --- | --- | --- |
| [00-overview.md](00-overview.md) | 무엇을 왜 만드는지, 범위, 성공 기준 | 처음 볼 때 |
| [01-prd.md](01-prd.md) | 요구사항, 하지 않을 것, 위험, 만드는 순서 | 무엇을 만들지 확인할 때 |
| [02-architecture.md](02-architecture.md) | 4층 구조, 요청 흐름, 폴더 구조 | 구현을 시작할 때 |
| [03-rag-survey.md](03-rag-survey.md) | 노트북 조사: RAG 4가지의 설정값, 옮길 때 주의할 점 | RAG 코드를 옮길 때 |
| [04-screens.md](04-screens.md) | 화면 지도, 탭·목록·팝업, 빈 상태와 오류 상태 | 화면을 만들 때 |
| [05-data-model.md](05-data-model.md) | 원본 데이터, 색인 파일, 로그 테이블 | 저장하는 코드를 만들 때 |
| [06-api.md](06-api.md) | 화면과 서버의 약속 | 화면과 서버를 이을 때 |
| [07-security.md](07-security.md) | 비밀값, 입력 검사, 프롬프트 인젝션 방어 | 구현 중, 공개하기 전 |
| [08-test-plan.md](08-test-plan.md) | 테스트 목록과 기대 결과 | 테스트를 만들 때 |
| [09-open-questions.md](09-open-questions.md) | 아직 정하지 않은 것과 추천 | eple이 결정할 때 |
| [10-rag-methods.md](10-rag-methods.md) | RAG 10가지의 흐름, 설정, 볼 것, 약한 곳 | RAG를 만들거나 결과를 읽을 때 |
| [11-evaluation-log.md](11-evaluation-log.md) | 실제로 돌려 본 결과와 읽은 것 | 답변, 시간, 비용이 궁금할 때 |
| [12-research-notes.md](12-research-notes.md) | 기록으로 말할 수 있는 것, eple의 가설과 시험 방법 | 다음에 무엇을 시험할지 정할 때 |
| [decisions/](decisions/README.md) | 결정 기록 (한 결정에 한 파일) | 왜 이렇게 했는지 궁금할 때 |
| [worklog.md](worklog.md) | 날짜별 한 일, 확인 못 한 것 | 작업을 이어받을 때 |

처음 읽는다면 개요 → RAG 10가지 → PRD → 열린 질문 순서를 권한다.

## 표기
- `R-번호`는 요구사항, `D-번호`는 결정, `Q-번호`는 열린 질문, `T-번호`는 테스트다.
- **eple 확인**은 대화에서 eple이 직접 말하거나 고른 것이다. **Claude 제안**은 아직 따로 확인받지 않은 것이다.
- eple의 말은 따옴표로 옮겼다. 맞춤법과 띄어쓰기만 다듬었고 뜻은 그대로다.
- "셀 42"는 원본 노트북을 0부터 센 셀 번호다.
