"""LaTeX 수식 구분자 정리

Streamlit 마크다운은 $...$ · $$...$$만 수식으로 그린다.
모델이 가끔 쓰는 \\(...\\) · \\[...\\]를 화면에 보내기 전에 바꾼다.
"""

import re

_BLOCK = re.compile(r"\\\[(.+?)\\\]", re.DOTALL)
_INLINE = re.compile(r"\\\((.+?)\\\)", re.DOTALL)


def normalize_latex(text: str) -> str:
    """\\[...\\] → $$...$$, \\(...\\) → $...$ 로 바꾼 문자열을 돌려준다."""
    text = _BLOCK.sub(lambda m: f"$${m.group(1).strip()}$$", text)
    return _INLINE.sub(lambda m: f"${m.group(1).strip()}$", text)
