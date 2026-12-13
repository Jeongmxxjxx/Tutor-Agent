"""유사 퀴즈 생성

교안 기준
- 03주차: Chat Completions API (client.chat.completions.create)
- 04주차: System Prompt로 퀴즈 출제 규칙 설정
- 06주차: Quiz Maker (퀴즈 프롬프트 → 메시지 → 퀴즈 생성, 실패 시 재시도),
          Image_Quiz (퀴즈를 JSON으로 받아 형식 검증)
"""

import json
import random
import re

from modules.client import get_client, MODELS
from modules.latex import escape_json_latex, normalize_latex
from prompts import QUIZ_SYSTEM_PROMPT, QUIZ_USER_PROMPT

QUIZ_COUNT = 2      # 만들 유사 문제 수
REQUEST_COUNT = 4   # 형식이 틀린 문항을 걸러낼 수 있도록 넉넉히 요청
N_CHOICES = 4       # 4지선다
MAX_TRIAL = 3       # 퀴즈 생성 최대 시도 횟수 (06주차 max_trial)
TEMPERATURE = 0.7   # 숫자·상황을 바꿔야 하므로 힌트 답변보다 조금 높게


def _choice_key(choice: str) -> tuple[str, ...]:
    """보기를 비교용으로 정리한다. 순서만 다른 답("-1, 5"와 "5, -1")은 같은 키가 된다."""
    text = re.sub(r"[\s$]|\\[()\[\]]", "", choice)
    text = re.sub(r"^x=", "", text)
    parts = re.split(r",|또는|x=|(?<=[\d}])(?:와|과|and)", text)
    return tuple(sorted(p for p in parts if p))


def _parse_item(item: object) -> dict | None:
    """퀴즈 한 문항이 형식에 맞으면 정리한 dict를, 아니면 None을 돌려준다.

    answer는 화면·기록에서 쓰기 쉽도록 0부터 시작하는 번호로 바꾸고,
    정답이 한 위치에 몰리지 않도록 보기 순서를 섞는다.
    """
    if not isinstance(item, dict):
        return None
    question = str(item.get("question") or "").strip()
    explanation = str(item.get("explanation") or "").strip()
    choices = item.get("choices")
    answer = item.get("answer")
    if not question or not explanation:
        return None
    if not isinstance(choices, list) or len(choices) != N_CHOICES:
        return None
    choices = [normalize_latex(str(c).strip()) for c in choices]
    if not all(choices) or len({_choice_key(c) for c in choices}) != N_CHOICES:
        return None  # 순서만 바꾼 보기 등 같은 답이 두 개면 정답이 둘이 된다
    if isinstance(answer, str) and answer.strip().isdigit():
        answer = int(answer)  # "2"처럼 문자열로 준 번호도 받는다
    if isinstance(answer, bool) or not isinstance(answer, int) or not 1 <= answer <= N_CHOICES:
        return None

    correct = choices[answer - 1]
    random.shuffle(choices)
    return {
        "question": normalize_latex(question),
        "choices": choices,
        "answer": choices.index(correct),
        "explanation": normalize_latex(explanation),
    }


def _validate(data: object) -> list[dict]:
    """AI가 준 JSON에서 형식에 맞는 문항만 골라 돌려준다."""
    if not isinstance(data, dict) or not isinstance(data.get("quizzes"), list):
        return []
    return [q for q in map(_parse_item, data["quizzes"]) if q]


def generate_quiz(problem: str, n_trial: int = 0, max_trial: int = MAX_TRIAL) -> list[dict]:
    """현재 문제와 같은 개념을 쓰는 4지선다 유사 퀴즈를 돌려준다.

    problem: 현재 문제 텍스트
    반환: [{"question": str, "choices": [str x4], "answer": int(0~3), "explanation": str}, ...]
    """
    # 최대 시도 횟수를 넘으면 예외 발생 (06주차)
    if n_trial >= max_trial:
        raise ValueError("유사 퀴즈를 만들지 못했습니다. 잠시 후 다시 시도해 주세요.")
    if not problem or not problem.strip():
        raise ValueError("퀴즈를 만들 문제가 없습니다. 먼저 문제를 입력해 주세요.")

    quiz_prompt = QUIZ_USER_PROMPT.format(problem=problem.strip(), count=REQUEST_COUNT)

    messages = [
        {"role": "system", "content": QUIZ_SYSTEM_PROMPT},
        {"role": "user", "content": quiz_prompt},
    ]

    client = get_client()
    response = client.chat.completions.create(
        model=MODELS["chat"],
        temperature=TEMPERATURE,
        response_format={"type": "json_object"},  # JSON 객체만 받도록 강제
        messages=messages,
    )

    # 형식에 맞는 문항이 모자라면 다시 생성 (06주차 형식 검증 + 재시도)
    try:
        quizzes = _validate(json.loads(escape_json_latex(response.choices[0].message.content or "")))
    except json.JSONDecodeError:
        quizzes = []
    if len(quizzes) < QUIZ_COUNT:
        return generate_quiz(problem, n_trial + 1, max_trial)
    return quizzes[:QUIZ_COUNT]
