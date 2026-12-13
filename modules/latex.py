"""LaTeX 수식 표기 정리

- normalize_latex: Streamlit 마크다운은 $...$ · $$...$$만 수식으로 그린다.
  모델이 가끔 쓰는 \\(...\\) · \\[...\\]를 화면에 보내기 전에 바꾼다.
- escape_json_latex: 모델이 JSON 문자열 안에 LaTeX 명령을 백슬래시 한 번으로 쓰면
  (\\frac, \\times 등) json.loads가 \\f, \\t를 제어문자로 읽어 수식이 깨진다.
  JSON을 읽기 전에 그런 백슬래시를 두 번으로 고친다.
"""

import re

_BLOCK = re.compile(r"\\\[(.+?)\\\]", re.DOTALL)
_INLINE = re.compile(r"\\\((.+?)\\\)", re.DOTALL)

# 백슬래시와 그 다음 한 글자 (이미 두 번 쓴 \\\\는 한 쌍으로 잡혀 그대로 남는다)
_ESCAPE = re.compile(r"\\(.)", re.DOTALL)
_HEX4 = re.compile(r"[0-9a-fA-F]{4}")
# \n(줄바꿈)·\t(탭)와 헷갈리는 LaTeX 명령. 이 이름일 때만 LaTeX로 본다.
_N_OR_T_COMMAND = re.compile(
    r"(?:n(?:eq?|u|ot(?:in)?|abla|eg|i|mid|leq|geq|less|gtr|subseteq|exists|parallel|ewline|cong|sim)"
    r"|t(?:ext[a-z]*|imes|heta|anh?|o|frac|riangle[a-z]*|herefore|au|op|ilde|binom|ag))(?![A-Za-z])"
)


def normalize_latex(text: str) -> str:
    """\\[...\\] → $$...$$, \\(...\\) → $...$ 로 바꾼 문자열을 돌려준다."""
    text = _BLOCK.sub(lambda m: f"$${m.group(1).strip()}$$", text)
    return _INLINE.sub(lambda m: f"${m.group(1).strip()}$", text)


def _fix_escape(m: re.Match) -> str:
    char, rest = m.group(1), m.string[m.end():]
    if char in '\\"/':
        return m.group(0)                                   # 올바른 JSON 이스케이프
    if char == "u":
        keep = _HEX4.match(rest)                            # \uXXXX 유니코드
    elif char in "nt":
        keep = not _N_OR_T_COMMAND.match(m.string, m.start(1))
    elif char in "bfr":
        keep = not rest[:1].isalpha()                       # \beta, \frac, \rho 등은 LaTeX
    else:
        keep = False                                        # \sqrt, \alpha 등 JSON에 없는 이스케이프
    return m.group(0) if keep else "\\" + m.group(0)


def escape_json_latex(raw: str) -> str:
    """JSON 텍스트에서 LaTeX 명령 앞의 백슬래시 한 번을 두 번으로 고친다."""
    return _ESCAPE.sub(_fix_escape, raw)
