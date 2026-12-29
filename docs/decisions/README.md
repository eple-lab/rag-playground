# 결정 기록

eple: "계속 고칠 거라 결정 기록 자세히 써 줘" (2026-12-24)

| 번호 | 결정 | 상태 |
| --- | --- | --- |
| [D-0001](0001-tabs-and-compare.md) | RAG 탭과 비교 화면을 둘 다 둔다 | eple 확인. 탭 수는 D-0007에서 바뀜 |
| [D-0002](0002-fastapi-react.md) | 서버는 FastAPI, 화면은 React | eple 확인. Vite·TypeScript는 Claude 제안 |
| [D-0003](0003-sqlite-log.md) | 로그는 SQLite 파일에 저장한다 | eple 확인 |
| [D-0004](0004-prebuilt-graph.md) | 그래프는 미리 뽑아 둔 삼중항으로 만든다 | eple 확인 |
| [D-0005](0005-confirm-popups.md) | 확인 팝업은 비용이 크거나 되돌릴 수 없을 때만 띄운다 | eple 확인. 기준은 D-0010에서 보완 |
| [D-0006](0006-no-scoring-in-v1.md) | 골든셋 채점 화면은 첫 버전에서 뺀다 | eple 확인 |
| [D-0007](0007-ten-rag-methods.md) | RAG를 4가지에서 10가지로 넓힌다 | eple 확인. 묶음 이름은 Claude 제안 |
| [D-0008](0008-one-change-from-naive.md) | 기법마다 Naive RAG에서 한 가지만 바꾼다 | eple 확인 |
| [D-0009](0009-build-in-three-rounds.md) | 10가지를 세 번에 나눠 만든다 | eple 확인 |
| [D-0010](0010-choose-what-to-compare.md) | 비교할 RAG를 골라서 실행한다 | eple 확인 |
| [D-0011](0011-llm-reranker.md) | 리랭킹은 LLM으로 한다 | eple 확인 |
| [D-0012](0012-self-judging-limits.md) | 스스로 판단하는 RAG는 읽기 도구만 쓰고 횟수를 제한한다. 웹 검색은 스위치로 | eple 확인. 상한의 숫자는 Claude 제안 |
| [D-0013](0013-swappable-dataset.md) | 교재 데이터로 시작하고 나중에 eple의 프로젝트 문서를 더한다 | eple 확인 |
| [D-0014](0014-screen-layout.md) | 화면은 시안 1대로, 탭은 한 줄로 | eple 확인 |
| [D-0015](0015-second-round-details.md) | 2차 RAG 5가지의 세부 설정 | Claude 제안 |
| [D-0016](0016-third-round-details.md) | 3차 RAG 2가지의 세부 설정 | Claude 제안 |
| [D-0017](0017-keep-line-breaks.md) | LLM에 넘기는 글의 줄바꿈을 살린다 | eple 확인 |
| [D-0018](0018-prompt-versions.md) | 지시문을 판으로 나눠 화면에서 고른다 | eple 확인. 2판의 내용은 Claude 제안 |
| [D-0019](0019-web-search.md) | 웹 검색 스위치는 OpenAI의 웹 검색으로 만든다 | eple 확인. 세부 설정은 Claude 제안 |
| [D-0020](0020-project-docs.md) | 이 저장소의 docs를 두 번째 자료로 넣는다 | eple 확인. 세부 설정은 Claude 제안 |
| [D-0021](0021-docs-search.md) | 프로젝트 문서의 단어 검색은 두 글자씩 자르고, 바뀐 글만 다시 색인한다 | eple 확인. 방법은 재서 고름 |
| [D-0022](0022-public-repository.md) | 저장소를 공개로 둔다 | eple 확인 |

## 관계
```mermaid
flowchart TB
    D1["D-0001 탭과 비교"] --> D2["D-0002 React"]
    D1 --> D7["D-0007 RAG 10가지"]
    D2 --> D3["D-0003 SQLite 로그"]
    D7 --> D8["D-0008 한 가지만 바꾸기"]
    D7 --> D9["D-0009 세 번에 나누기"]
    D7 --> D10["D-0010 골라서 비교"]
    D5["D-0005 확인 팝업"] --> D10
    D12 --> D16["D-0016 3차 세부 설정"]
    D12 --> D17["D-0017 줄바꿈 살리기"]
    D10 --> D18["D-0018 지시문의 판"]
    D12 --> D19["D-0019 웹 검색"]
    D9 --> D15["D-0015 2차 세부 설정"]
    D8 --> D11["D-0011 LLM 리랭킹"]
    D7 --> D12["D-0012 횟수 제한"]
    D4["D-0004 미리 뽑은 그래프"] --> D12
    D4 --> D13["D-0013 자료 바꿔 끼우기"]
    D9 --> D13
    D13 --> D20["D-0020 프로젝트 문서"]
    D20 --> D21["D-0021 docs 검색"]
    D4 --> D22["D-0022 저장소 공개"]
    D7 --> D14["D-0014 화면 배치"]
```

## 쓰는 법
1. 한 결정에 한 파일로 쓴다. 번호는 다시 쓰지 않는다.
2. 항목은 배경, 선택지, 결정, 근거, 결과, **다시 볼 때**, **이력** 순서로 쓴다.
3. 작은 보완은 그 파일의 이력에 날짜와 이유를 더한다.
4. 결정이 뒤집히면 새 파일을 만들고 서로 링크한다. 예전 파일은 지우지 않고 상태만 "D-번호로 바뀜"으로 고친다.
5. 버린 선택지와 틀린 추천도 남긴다.
6. eple이 확인한 것과 Claude가 제안한 것을 상태에 나눠 적는다.
