"""
무엇: 자료마다 다른 것
하는 일: 자료의 이름, 화면에 보여 줄 말, 지시문에서 바꿀 말을 모은다. RAG의 흐름은 자료와 상관없이 같다
근거: docs/decisions/0020-project-docs.md, docs/decisions/0013-swappable-dataset.md
이력: 2026-12-25 처음 만듦
"""
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace

from app.domain.models import LlmReply, RagInfo
from app.domain.ports import ChatModel
from app.retrieval.bm25 import split_pieces, split_words
from app.retrieval.movie_schema import RELATION_LABELS, TYPE_LABELS


@dataclass(frozen=True)
class Profile:
    id: str
    name: str
    source_note: str      # 출처와 라이선스
    placeholder: str      # 질문 칸의 안내
    type_labels: Mapping[str, str]
    relation_labels: Mapping[str, str] = field(default_factory=dict)
    # 영화 자료에 맞춰 쓴 지시문을 이 자료에 맞게 바꾸는 (원래 말, 바꿀 말)
    words: tuple[tuple[str, str], ...] = ()
    # 종류·연도·장르로 거르는 규칙이 이 자료에 맞는지
    movie_metadata: bool = False
    # 단어 검색이 글을 나누는 방법. 영화는 원본 노트북과 비교해야 해서 원본대로 둔다
    split: Callable[[str], list[str]] = split_words

    def adapt(self, prompt: str) -> str:
        for old, new in self.words:
            prompt = prompt.replace(old, new)
        return prompt

    def adapt_info(self, info: RagInfo) -> RagInfo:
        """화면의 "지시문 보기"에도 실제로 보내는 글이 나오게 한다."""
        if not self.words:
            return info
        return replace(info, prompt_versions=tuple(
            replace(v, texts={k: self.adapt(t) for k, t in v.texts.items()}) for v in info.prompt_versions))


class ProfiledChat:
    """지시문(system)만 자료에 맞게 바꿔 보낸다. 질문과 자료(user)는 건드리지 않는다."""

    def __init__(self, chat: ChatModel, profile: Profile):
        self._chat, self._profile = chat, profile
        self.model = chat.model

    def complete(self, system: str, user: str) -> LlmReply:
        return self._chat.complete(self._profile.adapt(system), user)


MOVIES = Profile("movies", "한국 영화 위키백과", "출처: 한국어 위키백과 · CC BY-SA", "영화에 대해 물어보세요", TYPE_LABELS, RELATION_LABELS,
                 movie_metadata=True)

PROJECT_DOCS = Profile(
    "docs", "rag-playground 문서", "출처: 이 저장소의 docs 폴더", "이 프로젝트에 대해 물어보세요",
    {"Decision": "결정", "Plan": "기획·설계", "Record": "기록"},
    split=split_pieces,
    words=(
        ("너는 한국 영화 위키 에이전트다.", "너는 소프트웨어 프로젝트의 문서를 읽고 답하는 에이전트다."),
        ("근거에 없는 작품, 인물, 시상식 이름을 쓰지 마라.", "근거에 없는 결정, 이름, 숫자를 쓰지 마라."),
        ("추천 질문이면 근거가 뒷받침하는 작품만 고르고, 왜 추천하는지 근거를 들어 한 줄씩 설명하라. 개수를 채우려고 근거가 약한 작품을 넣지 마라.",
         "이유를 물으면 근거에 적힌 이유만 쓰라. 나중에 바뀐 결정이면 처음 결정과 바뀐 결정을 나눠 쓰고, 지금 것이 무엇인지 밝혀라."),
        ("질문에 답하는 한국어 위키백과 문단을 하나 써라.", "질문에 답하는 소프트웨어 프로젝트의 결정 기록 문단을 하나 한국어로 써라."),
        ("위키백과처럼 사실을 설명하는 말투로", "결정과 이유를 설명하는 말투로"),
        ("너는 한국 영화 문서를 찾는 검색어를 만든다. 문서는 영화, 인물, 회사, 시상식을 다룬 위키백과 글이다.",
         "너는 소프트웨어 프로젝트의 문서를 찾는 검색어를 만든다. 문서는 결정 기록, 설계, 평가 기록, 작업 일지다."),
        ("너는 한국 영화 문서를 찾는 검색어를 만든다.", "너는 소프트웨어 프로젝트의 문서를 찾는 검색어를 만든다."),
        ("조건(연도, 장르 등)을 바꾸지 마라. 질문에 없는 작품이나 사람 이름을", "조건(날짜, 단계 등)을 바꾸지 마라. 질문에 없는 기능이나 도구 이름을"),
        ("한국 영화 위키백과 문서에서 부족한", "소프트웨어 프로젝트의 문서에서 부족한"),
        ('("추천해줘", "어떤 영화가 있나")', '("모두 알려줘", "어떤 것이 있나")'),
        ("너는 한국 영화 위키백과 자료에서 답을 찾는", "너는 소프트웨어 프로젝트의 문서에서 답을 찾는"),
        ("- 사람, 작품, 장르, 시상식이 나오면 graph_search에 그 이름 하나만 넣어 먼저 보라. 출연, 연출, 장르, 배경, 수상이 모여 있다.",
         "- 결정 번호(예: D-0003), 파일 이름, 도구 이름이 나오면 word_search에 그 이름만 넣어 먼저 보라."),
        ("- 개봉 연도처럼 관계에 없는 사실은 그 작품의 문서를 read_document로 읽거나 word_search로 확인하라.",
         "- 결정의 이유와 나중에 바뀐 내용은 그 문서를 read_document로 읽어 확인하라."),
    ),
)
