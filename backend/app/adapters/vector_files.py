"""
무엇: 글의 벡터를 파일로 저장하고 읽는 코드
하는 일: 벡터와 함께 만든 조건(모델, 글)을 남기고, 조건이 다르면 읽지 않는다. 글마다 지문을 남겨 안 바뀐 벡터는 다시 쓴다
근거: docs/05-data-model.md "만들어 두는 파일", docs/decisions/0021-docs-search.md
이력: 2026-12-24 처음 만듦 / 2026-12-25 바뀐 글만 다시 만들 수 있게 글마다 지문을 남김
"""
import hashlib
import json
from collections.abc import Sequence
from pathlib import Path

import numpy as np

from app.domain.models import Chunk


def fingerprint(text: str) -> str:
    """임베딩하는 것은 글뿐이라 제목은 넣지 않는다."""
    return hashlib.sha256(text.encode()).hexdigest()


def _condition(chunks: Sequence[Chunk], model: str) -> dict:
    h = hashlib.sha256()
    for c in chunks:
        h.update(json.dumps([c.title, c.text], ensure_ascii=False).encode())
    return {"model": model, "count": len(chunks), "chunks_sha256": h.hexdigest()}


def _paths(folder: Path, name: str) -> tuple[Path, Path]:
    return folder / f"{name}.npy", folder / f"{name}.meta.json"


def _read(folder: Path, name: str) -> tuple[dict, np.ndarray] | None:
    """(조건, 벡터). 없거나 깨졌거나 둘의 짝이 맞지 않으면 None."""
    vec, meta = _paths(folder, name)
    try:
        info = json.loads(meta.read_text(encoding="utf-8"))
        # 저장하다 멈추면 새 벡터와 옛 조건이 짝이 될 수 있다. 예전 파일에는 이 칸이 없다
        if "vectors_sha256" in info and info["vectors_sha256"] != hashlib.sha256(vec.read_bytes()).hexdigest():
            return None
        arr = np.load(vec, allow_pickle=False)
    except (ValueError, OSError):
        return None
    if not isinstance(info, dict) or arr.ndim != 2 or len(arr) != info.get("count"):
        return None
    return info, arr


def save_vectors(folder: Path, name: str, chunks: Sequence[Chunk], model: str, vectors) -> None:
    arr = np.asarray(vectors, dtype=float)
    if arr.ndim != 2 or len(arr) != len(chunks):
        raise ValueError("벡터 수가 글 수와 다릅니다")
    folder.mkdir(parents=True, exist_ok=True)
    vec, meta = _paths(folder, name)
    np.save(vec, arr)
    info = {**_condition(chunks, model), "vectors_sha256": hashlib.sha256(vec.read_bytes()).hexdigest(),
            "pieces": [fingerprint(c.text) for c in chunks]}
    # 조건 파일을 마지막에 쓴다. 저장하다 멈추면 짝이 맞지 않아 다시 만들게 된다
    meta.write_text(json.dumps(info), encoding="utf-8")


def load_vectors(folder: Path, name: str, chunks: Sequence[Chunk], model: str) -> np.ndarray | None:
    """글과 모델이 모두 같을 때만 준다."""
    found = _read(folder, name)
    if found is None:
        return None
    info, arr = found
    want = _condition(chunks, model)
    return arr if {k: info.get(k) for k in want} == want else None


def reusable_vectors(folder: Path, name: str, model: str) -> dict[str, np.ndarray]:
    """{글의 지문: 벡터}. 글이 일부 바뀌었을 때 안 바뀐 것을 다시 쓴다. 모델이 다르면 쓸 수 없다."""
    found = _read(folder, name)
    if found is None or found[0].get("model") != model or len(found[0].get("pieces") or []) != len(found[1]):
        return {}
    return dict(zip(found[0]["pieces"], found[1]))
