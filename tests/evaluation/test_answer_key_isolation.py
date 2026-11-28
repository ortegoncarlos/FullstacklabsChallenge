"""Only evaluation/ may read the answer key: no file under src/ may mention it."""

from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src"


def test_src_never_references_answer_key():
    offenders = [
        str(path.relative_to(SRC))
        for path in SRC.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
        and "answer_key" in path.read_text(encoding="utf-8", errors="ignore")
    ]
    assert SRC.is_dir()
    assert offenders == []
