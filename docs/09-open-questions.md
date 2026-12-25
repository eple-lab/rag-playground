# 열린 질문

답을 받으면 결정 기록을 만들고 여기서 닫는다.

| 번호 | 질문 | 추천 | 언제까지 |
| --- | --- | --- | --- |
| Q-03 | 수업 노트북에서 옮긴 코드를 GitHub에 올려도 될까? 저장소는 공개인가? | 수업 자료의 공개 조건을 확인하기 전에는 비공개로 두거나 push하지 않는다 | 첫 push 전 |
| Q-07 | 그림의 네 번째 주제 "발전된 RAG 기법의 도입 사례"도 넣을까? | 실행할 RAG가 아니므로 화면이 아니라 조사 문서로 만든다. 실제 사례는 출처를 찾아 적는다 | 2차 뒤 |
| Q-09 | 골든셋 채점 화면을 언제 다시 이야기할까? ([D-0006](decisions/0006-no-scoring-in-v1.md)) | 2차가 끝나고 RAG가 8개가 됐을 때 | 2차 뒤 |
| Q-13 | 화면에서 지시문을 직접 고쳐 쓰는 기능은 언제 만들까? ([D-0018](decisions/0018-prompt-versions.md)) | 고르기를 써 보고, Agentic과 Self/Corrective의 2판을 잰 뒤 | 2판을 잰 뒤 |
| Q-14 | 프로젝트 문서에서도 GraphRAG와 메타데이터를 쓸까? ([D-0020](decisions/0020-project-docs.md)) | 8가지로 먼저 써 보고 정한다. 결정끼리의 링크를 관계로 쓰면 LLM 없이도 그래프를 만들 수 있을 것 같다(추측) | docs를 써 본 뒤 |
| Q-15 | 지어낸 내규 자료로 기법의 차이를 시험해 아키텍처를 제안할까? ([연구 노트](12-research-notes.md)) | 그렇게 한다. 실제 회사 문서는 쓰지 않는다 | eple이 정할 때 |

## 닫은 질문
| 질문 | 답 | 기록 |
| --- | --- | --- |
| 탭마다 따로 질문할까, 한 번에 비교할까? | 둘 다 | [D-0001](decisions/0001-tabs-and-compare.md) |
| 화면은 무엇으로 만들까? | React | [D-0002](decisions/0002-fastapi-react.md) |
| Q-01 확인 팝업은 언제 띄울까? | 비교 실행, 색인 만들기, 로그 삭제 | [D-0005](decisions/0005-confirm-popups.md) |
| Q-02 로그를 SQLite에 저장할까? | 그렇게 한다 | [D-0003](decisions/0003-sqlite-log.md) |
| Q-04 그래프는 미리 뽑은 삼중항으로 만들까? | 그렇게 한다 | [D-0004](decisions/0004-prebuilt-graph.md) |
| Q-05 다른 RAG도 더 있을까? | 노트북을 더 찾는 대신 eple이 10가지를 골랐다 | [D-0007](decisions/0007-ten-rag-methods.md) |
| Q-06 골든셋 채점 화면도 만들까? | 첫 버전에서는 뺀다. 다시 볼 때는 Q-09 | [D-0006](decisions/0006-no-scoring-in-v1.md) |
| Q-08 세부 결정을 그대로 쓸까? | D-0008~D-0011은 그대로. D-0012의 웹 검색은 Q-10으로 | [결정 목록](decisions/README.md) |
| Q-10 스스로 판단하는 RAG에 웹 검색을 넣을까? | 스위치로 넣는다. 기본은 끔 | [D-0012](decisions/0012-self-judging-limits.md) |
| Q-11 프로젝트 문서는 무엇부터 넣을까? | 이 저장소의 `docs/` | [D-0013](decisions/0013-swappable-dataset.md) |
| Q-12 웹 검색 스위치는 어떤 서비스로 만들까? | OpenAI의 웹 검색 | [D-0019](decisions/0019-web-search.md) |
