"""
무엇: 관계 그래프에서 근거를 찾는 부품
하는 일: 질문 속 이름 찾기, 주변 관계 모으기, 추천 후보 점수 매기기
근거: 노트북 셀 103·106·110
이력: 2026-12-24 처음 만듦
"""
from collections import defaultdict
from collections.abc import Iterable, Sequence

import networkx as nx

from app.domain.models import Candidate, FactEvidence
from app.retrieval.graph_build import norm
from app.retrieval.movie_schema import (FAMILY, GENERIC_NAMES, PATH_HINTS, RECOMMEND_RELATIONS, RECOMMEND_TYPE,
                                        RELATION_HINTS)

PER_RELATION = 10
MAX_FACTS = 200
MAX_SEEDS = 3


def route(question: str) -> str:
    """추천처럼 건너가야 하는 질문이면 path, 아니면 local."""
    return "path" if any(h in question for h in PATH_HINTS) else "local"


def required_relations(question: str) -> set[str]:
    return {r for r, words in RELATION_HINTS.items() if any(w in question for w in words)}


class GraphSearch:
    def __init__(self, graph: nx.DiGraph):
        self.graph = graph

    def _around(self, node: str) -> list[tuple[str, str, str, dict]]:
        """방향과 상관없이 이웃한 관계 모두."""
        out = [(node, d["relation"], v, d) for _, v, d in self.graph.out_edges(node, data=True)]
        return out + [(u, d["relation"], node, d) for u, _, d in self.graph.in_edges(node, data=True)]

    def _kind(self, node: str) -> str:
        return self.graph.nodes[node].get("type", "?")

    def find_seeds(self, question: str) -> list[str]:
        """질문에 이름이 들어 있는 노드. 고유명사, 긴 이름, 연결이 많은 순서."""
        q = norm(question)
        found = [n for n in self.graph.nodes if len(norm(n)) >= 2 and n not in GENERIC_NAMES and norm(n) in q]
        found.sort(key=lambda n: (FAMILY.get(self._kind(n)) != "entity", -len(n), -self.graph.degree(n)))
        return found[:MAX_SEEDS]

    def collect(self, seeds: Sequence[str], radius: int) -> list[FactEvidence]:
        """시작 노드에서 radius번 건너가며 관계를 모은다."""
        seen: set = set()
        visited: set = set()
        out: list[FactEvidence] = []
        frontier = list(seeds)
        for _ in range(radius):
            following = []
            for node in frontier:
                if node in visited:
                    continue
                visited.add(node)
                by_relation = defaultdict(list)
                for edge in self._around(node):
                    by_relation[edge[1]].append(edge)
                for edges in by_relation.values():
                    for u, r, v, d in edges[:PER_RELATION]:
                        if (u, r, v) not in seen:
                            seen.add((u, r, v))
                            out.append(FactEvidence(u, r, v, d["props"], tuple(d["sources"])))
                            if len(out) >= MAX_FACTS:
                                return out
                        following.append(v if u == node else u)
            frontier = following
        return out

    def recommend(self, seeds: Sequence[str], relations: Iterable[str], top: int = 8, max_hops: int = 3) -> list[Candidate]:
        """영화에 닿을 때까지 걸으며 점수를 쌓는다. 연결이 많은 노드를 지나면 점수가 깎인다."""
        allowed = set(relations) or RECOMMEND_RELATIONS
        seed_keys = {norm(s) for s in seeds}
        scores: dict[str, float] = defaultdict(float)
        paths: dict[str, list[str]] = defaultdict(list)
        frontier: list[tuple[str, float, list[str]]] = [(s, 1.0, []) for s in seeds]
        visited = set(seed_keys)
        for hop in range(max_hops):
            following = []
            for node, score, path in frontier:
                for u, r, v, _ in self._around(node):
                    other = v if u == node else u
                    if r not in allowed or norm(other) in seed_keys:
                        continue
                    here = path + [f"{r}:{other}"]
                    if self._kind(other) == RECOMMEND_TYPE:
                        scores[other] += score
                        if len(paths[other]) < 3:
                            paths[other].append(" → ".join(here))
                    elif hop + 1 < max_hops and norm(other) not in visited:
                        visited.add(norm(other))
                        following.append((other, score / (1 + self.graph.degree(other) ** 0.5), here))
            frontier = following
        ranked = sorted(scores.items(), key=lambda kv: -kv[1])[:top]
        return [Candidate(title, round(score, 4), tuple(paths[title])) for title, score in ranked]
