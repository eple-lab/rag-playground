"""
무엇: LLM이 준 JSON을 읽는 부품
하는 일: 앞뒤 설명이나 코드 표시가 붙어도 읽고, 못 읽으면 빈 사전을 준다. 값이 맞는지는 쓰는 쪽이 검사한다
이력: 2026-12-25 metadata_filter.py에서 나눔
"""
import json
import re


def read_json(text: str) -> dict:
    found = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        value = json.loads(found[0]) if found else {}
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def short_text(value: object, limit: int = 200) -> str:
    """글이 아니면 빈 글. 한 줄로 줄이고 길이를 자른다."""
    return re.sub(r"\s+", " ", value).strip()[:limit] if isinstance(value, str) else ""
