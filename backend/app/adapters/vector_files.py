"""
무엇: 청크 벡터를 파일로 저장하고 읽는 코드
하는 일: 벡터와 함께 만든 조건(모델, 청크 내용)을 남기고, 조건이 다르면 읽지 않는다
근거: docs/05-data-model.md "만들어 두는 파일". 원본은 조건이 바뀌어도 예전 벡터를 다시 쓴다
이력: 2026-12-24 처음 만듦
"""
import hashlib
import json
from collections.abc import Sequence
from pathlib import Path

import numpy as np

from app.domain.models import Chunk


def _meta(chunks: Sequence[Chunk], model: str) -> dict:
    h = hashlib.sha256()
    for c in chunks:
        h.update(json.dumps([c.title, c.text], ensure_ascii=False).encode())
    return {"model": model, "count": len(chunks), "chunks_sha256": h.hexdigest()}


def save_vectors(folder: Path, name: str, chunks: Sequence[Chunk], model: str, vectors) -> None:
    arr = np.asarray(vectors, dtype=float)
    if arr.ndim != 2 or len(arr) != len(chunks):
        raise ValueError("벡터 수가 청크 수와 다릅니다")
    folder.mkdir(parents=True, exist_ok=True)
    np.save(folder / f"{name}.npy", arr)
    # 조건 파일을 마지막에 쓴다. 저장하다 멈추면 조건이 맞지 않아 다시 만들게 된다
    (folder / f"{name}.meta.json").write_text(json.dumps(_meta(chunks, model)), encoding="utf-8")


def load_vectors(folder: Path, name: str, chunks: Sequence[Chunk], model: str) -> np.ndarray | None:
    """조건이 맞는 벡터가 없으면 None."""
    vec, meta = folder / f"{name}.npy", folder / f"{name}.meta.json"
    if not (vec.exists() and meta.exists()):
        return None
    try:
        if json.loads(meta.read_text(encoding="utf-8")) != _meta(chunks, model):
            return None
        arr = np.load(vec, allow_pickle=False)
    except (ValueError, OSError):
        return None
    return arr if arr.ndim == 2 and len(arr) == len(chunks) else None
