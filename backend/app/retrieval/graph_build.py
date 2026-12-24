"""
무엇: 삼중항으로 관계 그래프를 만드는 부품
하는 일: 흩어진 표기를 합치고, 규칙에 맞지 않는 관계를 버린 뒤 그래프로 잇는다
근거: 노트북 셀 84·87
이력: 2026-12-24 처음 만듦
"""
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import replace

import networkx as nx

from app.domain.models import Triple
from app.retrieval.movie_schema import FAMILY, GENERIC_NAMES, HEAD_TYPES, TAIL_TYPE

_PAREN = re.compile(r"\s*\([^)]*\)\s*$")
_BRACKET = re.compile(r"[《》〈〉<>\"']")
# 닫는 기호 바로 뒤의 조사만 뗀다. 끝 글자만 보면 '올드보이'가 '올드보'가 된다
_JOSA = re.compile(r"^([《〈\"'].+[》〉\"'])[은는이가을를의]$")
_YEAR = re.compile(r"^\d{3,4}\s*년?$")


def clean_name(name: str) -> str:
    s = _JOSA.sub(r"\1", str(name).strip())
    return re.sub(r"\s+", " ", _BRACKET.sub("", s).strip())


def norm(name: str) -> str:
    """비교용 이름: 끝의 괄호를 떼고 공백과 기호를 지운 소문자."""
    return re.sub(r"[\s·・\-_]", "", _PAREN.sub("", clean_name(name))).lower()


def _is_junk(name: str, kind: str) -> bool:
    s = clean_name(name)
    if len(s) < 2 or s in GENERIC_NAMES or kind not in FAMILY:
        return True
    # 《1987》처럼 연도가 제목일 수 있어 속성 자리에 온 연도만 버린다
    return bool(_YEAR.match(s)) and FAMILY[kind] == "attr"


def _key(name: str, kind: str) -> tuple[str, str]:
    return FAMILY[kind], norm(name)


def normalize(triples: Sequence[Triple]) -> list[Triple]:
    kinds: dict = defaultdict(Counter)
    spellings: dict = defaultdict(Counter)
    for t in triples:
        for name, kind in ((t.head, t.head_type), (t.tail, t.tail_type)):
            if not _is_junk(name, kind):
                kinds[_key(name, kind)][kind] += 1
                spellings[_key(name, kind)][clean_name(name)] += 1

    # 대표 표기는 가장 많이 나온 것, 같으면 짧은 것. 이미 쓰인 표기면 종류를 붙여 구분한다
    chosen: dict = {}
    chosen_kind: dict[str, str] = {}
    for key in sorted(spellings, key=lambda k: -sum(spellings[k].values())):
        count = spellings[key]
        kind = kinds[key].most_common(1)[0][0]
        best = next((s for s in sorted(count, key=lambda x: (-count[x], len(x))) if s not in chosen_kind),
                    f"{max(count, key=count.get)} ({kind})")
        chosen[key], chosen_kind[best] = best, kind

    out = []
    for t in triples:
        if _is_junk(t.head, t.head_type) or _is_junk(t.tail, t.tail_type) or t.relation not in TAIL_TYPE:
            continue
        head, tail = chosen[_key(t.head, t.head_type)], chosen[_key(t.tail, t.tail_type)]
        if head == tail or chosen_kind[tail] != TAIL_TYPE[t.relation] or chosen_kind[head] not in HEAD_TYPES[t.relation]:
            continue
        out.append(replace(t, head=head, tail=tail, head_type=chosen_kind[head], tail_type=chosen_kind[tail]))
    return out


def build_graph(triples: Iterable[Triple]) -> nx.DiGraph:
    g = nx.DiGraph()
    for t in triples:
        g.add_node(t.head, type=t.head_type)
        g.add_node(t.tail, type=t.tail_type)
        if not g.has_edge(t.head, t.tail):
            g.add_edge(t.head, t.tail, relation=t.relation, props=t.props, sources=[t.source])
        elif g[t.head][t.tail]["relation"] == t.relation:
            edge = g[t.head][t.tail]
            edge["sources"] = sorted(set(edge["sources"]) | {t.source})
        # 같은 두 노드에 다른 관계가 오면 먼저 온 것만 남는다. 원본과 같게 둔다(조사 문서 N-3)
    return g
