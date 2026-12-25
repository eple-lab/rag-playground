"""
무엇: 이 저장소의 docs를 자료로 읽는 코드
하는 일: git에 올라간 마크다운만 읽고, 개인정보나 키로 보이는 것이 있는 문서는 통째로 뺀다
근거: docs/decisions/0013-swappable-dataset.md "지킬 것", docs/decisions/0020-project-docs.md
이력: 2026-12-25 처음 만듦
"""
import re
import subprocess
from pathlib import Path, PurePosixPath

from app.domain.models import Document, Question

_PRIVATE = {
    "이메일": r"[\w.%+-]+@[\w-]+\.[A-Za-z]{2,}",
    "PC 경로": r"(?<![A-Za-z])[A-Za-z]:[\\/]+\w|/(?:home|Users|c/Users)/\w",
    "키": r"\bsk-[\w-]{12,}|\bgh[pousr]_\w{10,}|\bAIza[\w-]{10,}|-----BEGIN [A-Z ]*PRIVATE",
    "전화번호": r"(?<!\d)01\d[- ]?\d{3,4}[- ]?\d{4}(?!\d)",
}
_COMPILED = {k: re.compile(p) for k, p in _PRIVATE.items()}

# eple이 답을 아는 질문. 바뀐 결정과 여러 문서를 이어야 하는 것을 섞었다
QUESTIONS = [Question(f"문서-{n:02d}", kind, text) for n, (kind, text) in enumerate([
    ("단순", "로그를 왜 SQLite에 저장하기로 했어?"),
    ("단순", "확인 팝업은 언제 떠?"),
    ("단순", "BM25 탭은 왜 없앴어?"),
    ("바뀐 결정", "화면을 React로 만들기로 한 이유는? 처음부터 React였어?"),
    ("바뀐 결정", "Self/Corrective의 기본 지시문은 몇 판이고, 왜 그 판이야?"),
    ("잇기", "쿼리 확장은 Naive보다 나았어?"),
    ("잇기", "LLM에 넘기는 글의 줄바꿈을 살리기로 한 이유는? 어떤 오류가 있었어?"),
    ("없는 답", "이 프로젝트를 인터넷에 배포한 날짜는 언제야?"),
], start=1)]


def private_kinds(text: str) -> list[str]:
    return [k for k, p in _COMPILED.items() if p.search(text)]


def _kind(path: PurePosixPath) -> str:
    if path.parent.name == "decisions" and path.name[0].isdigit():
        return "Decision"
    return "Record" if path.name in ("worklog.md", "11-evaluation-log.md") else "Plan"


def _tracked(repo: Path, folder: str) -> list[str]:
    done = subprocess.run(["git", "ls-files", "-z", "--", folder], cwd=repo, capture_output=True, check=True, timeout=30)
    return sorted(f for f in done.stdout.decode("utf-8").split("\0") if f.endswith(".md"))


def load_project_docs(repo: Path, folder: str = "docs") -> tuple[list[Document], list[tuple[str, list[str]]]]:
    """(문서, 뺀 파일과 이유). 지운 파일은 건너뛴다."""
    documents, skipped = [], []
    for name in _tracked(repo, folder):
        path = repo / name
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        found = private_kinds(text) + private_kinds(name)
        if found:
            skipped.append((name, found))
            continue
        inside = PurePosixPath(name).relative_to(folder)
        heading = next((x[2:].strip() for x in text.splitlines() if x.startswith("# ")), inside.stem)
        documents.append(Document(title=f"{heading} ({inside})", kind=_kind(PurePosixPath(name)), text=text))
    return documents, skipped
