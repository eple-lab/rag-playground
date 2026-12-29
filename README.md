# rag-playground

같은 자료, 같은 질문에 **RAG 10가지**를 돌려 보고, 무엇을 찾아 어떻게 답하는지 나란히 비교하는 웹 도구다. 자기 PC에서 혼자 쓴다.

RAG는 질문과 관계있는 글을 먼저 찾아 LLM에 함께 넘겨 답하게 하는 방법이다. 수업 노트북 하나에 흩어져 있던 RAG들을 탭으로 나누고, 요즘 기법을 더해 만들었다.

## 할 수 있는 것
- **탭**: RAG 하나를 골라 질문하고 답변, 찾은 근거, 거친 단계, 시간, 토큰을 본다.
- **비교**: 여러 RAG에 같은 질문을 보내 나란히 본다. 하나가 실패해도 나머지는 나온다.
- **데이터 목록**: RAG가 읽는 원문을 연다.
- **로그 목록**: 물어본 질문과 답을 성공, 실패 모두 남기고 다시 연다.
- **자료 바꾸기**: 영화 문서 80건, 또는 이 저장소의 `docs`.
- **지시문 고르기**: 쿼리 확장, Self/Corrective, Agentic에서 LLM에 주는 지시문을 판별로 골라 비교한다.
- **웹 검색 스위치**: Self/Corrective와 Agentic에서 켤 수 있다. 영화 자료에서만 되고, 기본은 꺼짐이다.

## RAG 10가지
| 묶음 | RAG | 하는 일 | LLM 호출 |
| --- | --- | --- | --- |
| 기준 | Naive | 질문과 뜻이 가까운 글을 찾아 답한다 | 1 |
| 검색 품질 | 하이브리드 | 단어 검색과 뜻 검색의 순위를 합친다 | 1 |
| | 쿼리 확장 | 질문을 여러 표현으로 바꿔 함께 찾는다 | 2 |
| | HyDE | 가짜 답변을 먼저 쓰고, 그 글과 가까운 글을 찾는다 | 2 |
| | 메타데이터 필터링 | 종류나 연도 같은 조건으로 먼저 거른다 | 2 |
| | 부모 문서 | 작은 조각으로 찾고 큰 조각을 넘긴다 | 1 |
| | 리랭킹 | 넉넉히 찾은 뒤 다시 순서를 매긴다 | 2 |
| 스스로 판단 | Self/Corrective | 찾은 글과 답변을 점검하고 다시 시도한다 | 2~7 |
| | Agentic | 무엇을 어떤 도구로 찾을지 스스로 정한다 | 3~6 |
| 관계 | GraphRAG | 관계 그래프를 따라가며 찾는다 | 0~1 |

메타데이터 필터링과 GraphRAG는 영화 자료에서만 쓸 수 있다. 흐름과 약한 곳은 [RAG 10가지](docs/10-rag-methods.md)에 있다.

## 시작하기
Windows의 PowerShell 기준이다. [uv](https://docs.astral.sh/uv/), Node.js(개발할 때 쓴 것은 26.15), OpenAI API 키가 필요하다. Python 3.12는 uv가 맞춰 준다.

### 1. 데이터 받기 (처음 한 번)
영화 자료는 저장소에 들어 있지 않다. 저장소 맨 위 폴더에서 실행한다. 이 자료가 없으면 서버가 켜지지 않는다.

```powershell
$base = "https://raw.githubusercontent.com/88chacha/cinephile-agent-data/19449c32e7c42e471425ad13c54f3b22b13bb230/data"
New-Item -ItemType Directory -Force data/raw, data/source/movies | Out-Null
Invoke-WebRequest "$base/cinephile_d42_data.zip" -OutFile data/raw/cinephile_d42_data.zip
Invoke-WebRequest "$base/prebuilt/triples_gpt-5.6-luna.json" -OutFile data/raw/triples_gpt-5.6-luna.json
Expand-Archive data/raw/cinephile_d42_data.zip data/source/movies
```

받은 파일을 확인할 SHA-256은 [데이터 모델](docs/05-data-model.md)에 있다.

### 2. API 키 넣기 (처음 한 번)
```powershell
Copy-Item .env.example .env
```
`.env`를 열어 `OPENAI_API_KEY=` 뒤에 키를 붙여 넣는다. `.env`는 git에 올라가지 않는다. 키가 없어도 서버는 켜지고 데이터와 로그는 볼 수 있다.

### 3. 켜기
터미널 두 개를 저장소 맨 위 폴더에서 연다.

서버:
```powershell
cd backend
uv run python -m app.main
```

화면 (`npm ci`는 처음 한 번만):
```powershell
cd frontend
npm ci
npm run dev
```

브라우저에서 <http://127.0.0.1:5173>을 연다. 처음에는 "색인 없음"이 보인다. **색인 만들기**를 한 번 누르면 질문할 수 있다. GraphRAG는 색인 없이도 된다.

### 돈을 쓰지 않고 둘러보기
서버 대신 가짜 서버를 켠다. OpenAI를 부르지 않고, 로그와 색인도 따로 둔다. 1번의 데이터는 필요하다.
```powershell
cd backend
uv run python -m tests.fake_server
```

## 비용과 밖으로 나가는 것
- 질문과 색인 만들기는 OpenAI를 부르고, 쓴 만큼 청구된다. 여러 RAG를 비교하거나 색인을 만들기 전에는 확인 팝업이 뜬다.
- 참고: 2026-12-25에 `docs` 자료로 64번 질문했을 때 약 $0.08였다(노트북에 적힌 단가로 계산, 임베딩 제외. 실제 청구액은 확인하지 않음).
- OpenAI로 가는 것은 **질문과, 고른 자료의 내용**이다. `docs`를 고르고 색인을 만들면 이 저장소의 문서 내용이 나간다. 회사 문서나 개인정보를 `docs`에 넣지 않는다.
- 웹 검색을 켜면 검색 비용이 따로 든다.
- 서버는 이 PC(`127.0.0.1`)에서만 접속된다. 로그인이 없으므로 인터넷에 열지 않는다.

## 지금까지 알게 된 것
질문 수가 적어 일반적인 순위로 읽으면 안 된다. 조건과 한계는 [평가 기록](docs/11-evaluation-log.md)에 있다.
- 잘 정리된 문서에 단순하게 물으면 Naive로도 충분했다. `docs`에 던진 8문항을 모두 맞혔다.
- 유명한 기법이 늘 낫지는 않았다. 쿼리 확장은 필요한 사실을 Naive보다 적게 찾았다(24 대 26).
- 한국어 단어 검색은 조사에 약하다. 한글을 두 글자씩 겹쳐 자르자 정답 문서를 6위 안에서 찾은 질문이 22개 중 11개에서 18개로 늘었다.
- 줄바꿈을 없애는 사소한 처리가 틀린 답을 만들었다.

다음에 시험할 가설은 [연구 노트](docs/12-research-notes.md)에 있다.

## 구조
| 폴더 | 내용 |
| --- | --- |
| `backend/` | FastAPI 서버와 RAG 10가지 (Python) |
| `frontend/` | 화면 (React, TypeScript, Vite) |
| `docs/` | 기획, 설계, 결정, 평가 기록 |
| `data/` | 받은 자료, 색인, 로그. git에 올라가지 않음 |

RAG를 새로 더하는 방법은 [아키텍처](docs/02-architecture.md)에 있다.

## 테스트
OpenAI를 부르지 않는다. 각각 저장소 맨 위 폴더에서 시작한다.
```powershell
cd backend
uv run pytest
```
```powershell
cd frontend
npm test
```
원본 노트북과 결과를 비교하는 테스트는 노트북 파일이 있어야 돌고, 없으면 건너뛴다. 위치는 환경변수 `ORIGINAL_NOTEBOOK`으로 알려 준다.

## 문서
[문서 목차](docs/README.md)에서 시작한다. 왜 이렇게 만들었는지는 [결정 기록](docs/decisions/README.md)에 한 결정에 한 파일로 남겼다.

## 출처
- 영화 문서: 한국어 위키백과, CC BY-SA. 문서 묶음과 미리 뽑은 관계는 [cinephile-agent-data](https://github.com/88chacha/cinephile-agent-data)에서 받는다.
- RAG 코드의 일부는 수업 노트북 "영화 추천 에이전트 만들기 - GraphRAG"에서 옮겼다.
- 이 저장소의 라이선스는 아직 정하지 않았다.
