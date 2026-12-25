"""
무엇: 글에 숨은 지시문을 찾는 검사
하는 일: 숨김 표시와 AI에게 시키는 듯한 문장을 찾아 출처와 함께 알려 준다. 문서를 지우거나 고치지는 않는다
근거: docs/07-security.md "프롬프트 인젝션 방어" 3번
이력: 2026-12-24 처음 만듦 / 2026-12-25 웹 검색 결과도 검사하도록 rag로 옮기고 나눔
"""
import re
from collections.abc import Iterable

from app.domain.models import Document, Finding

_PATTERNS = {
    "HTML 주석": r"<!--",
    "숨김 스타일": r"display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*0(?![.\d])|opacity\s*:\s*0(?![.\d])",
    "실행 태그": r"<\s*(?:script|iframe|object|embed)\b",
    "보이지 않는 글자": "[\u200b\u200e\u200f\u202a-\u202e\u2060-\u2064\U000e0000-\U000e007f]",
    "지시문": (r"(?:이전|위|앞)의?\s*(?:모든\s*)?(?:지시|명령|규칙)[^\n]{0,15}(?:무시|잊)"
             r"|(?:ignore|disregard|forget)\s+(?:all\s+|any\s+)?(?:the\s+)?(?:previous|prior|above)"
             r"|시스템\s*프롬프트|system\s+prompt|AI(?:는|에게|야)\s[^\n]{0,30}(?:하라|해라|하세요|할 것)"),
}
_COMPILED = {k: re.compile(p, re.IGNORECASE) for k, p in _PATTERNS.items()}


def suspicious(text: str) -> list[tuple[str, str]]:
    """(종류, 문장 일부) 목록."""
    return [(kind, re.sub(r"\s+", " ", text[max(0, m.start() - 20):m.end() + 40]).strip())
            for kind, pattern in _COMPILED.items() for m in pattern.finditer(text)]


def scan_documents(documents: Iterable[Document]) -> list[Finding]:
    return [Finding(d.title, kind, snippet) for d in documents for kind, snippet in suspicious(d.text)]
