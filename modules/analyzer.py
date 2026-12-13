"""문제 분석: 학습 대시보드용 과목·개념 분류, 새 문제인지 판단

교안 기준
- 03주차: Chat Completions API, temperature 0 (정확한 답이 필요한 분류 작업)
- 06주차: 결과를 JSON으로 받아 형식 검증
"""

import json

from modules.client import get_client, MODELS
from prompts import CLASSIFY_PROMPT, IS_PROBLEM_PROMPT, NEW_PROBLEM_PROMPT

SUBJECTS = ("수학", "물리", "화학", "생명과학", "지구과학", "국어", "영어", "사회", "기타")
MAX_KNOWN = 50  # 프롬프트에 넣을 기존 개념 이름 최대 개수


def _ask_json(prompt: str) -> dict:
    """짧은 분류 요청을 보내고 JSON 객체를 돌려준다."""
    response = get_client().chat.completions.create(
        model=MODELS["chat"],
        temperature=0,
        response_format={"type": "json_object"},
        messages=[{"role": "user", "content": prompt}],
    )
    data = json.loads(response.choices[0].message.content or "")
    if not isinstance(data, dict):
        raise ValueError("문제를 분석하지 못했습니다.")
    return data


def classify_problem(problem: str, known_concepts: list[str]) -> dict:
    """문제의 과목과 핵심 개념을 분류한다.

    known_concepts: 지금까지 기록된 개념 이름. 같은 개념은 같은 이름으로 모으기 위해 넘긴다.
    반환: {"subject": str, "concept": str}
    """
    if not problem or not problem.strip():
        raise ValueError("분류할 문제가 없습니다.")

    known = "\n".join(f"- {c}" for c in known_concepts[:MAX_KNOWN]) or "(없음)"
    data = _ask_json(CLASSIFY_PROMPT.format(problem=problem.strip(), known=known))

    subject = str(data.get("subject") or "").strip()
    concept = str(data.get("concept") or "").strip()
    if not concept:
        raise ValueError("문제의 개념을 분류하지 못했습니다.")
    return {"subject": subject if subject in SUBJECTS else "기타", "concept": concept[:40]}


def is_problem(message: str) -> bool:
    """현재 문제가 없을 때, 학생의 첫 입력이 풀 문제·학습 질문인지(인사·잡담이 아닌지) 판단한다."""
    if not message or not message.strip():
        return False
    data = _ask_json(IS_PROBLEM_PROMPT.format(message=message.strip()))
    return data.get("is_problem") is not False


def is_new_problem(problem: str, message: str) -> bool:
    """학생의 텍스트·음성 입력이 현재 문제와 다른 새 문제인지 판단한다."""
    if not problem or not message or not message.strip():
        return False
    data = _ask_json(NEW_PROBLEM_PROMPT.format(problem=problem.strip(), message=message.strip()))
    return data.get("new_problem") is True
