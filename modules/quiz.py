"""유사 퀴즈 생성

교안 기준
- 03주차: Chat Completions API (client.chat.completions.create)
- 04주차: System Prompt로 퀴즈 출제 규칙 설정
- 06주차: Quiz Maker (퀴즈 프롬프트 → 메시지 → 퀴즈 생성, 실패 시 재시도)
"""

from modules.client import get_client, MODELS
from prompts import QUIZ_SYSTEM_PROMPT, QUIZ_USER_PROMPT

QUIZ_COUNT = 2      # 만들 유사 문제 수
MAX_TRIAL = 3       # 퀴즈 생성 최대 시도 횟수 (06주차 max_trial)
TEMPERATURE = 0.7   # 숫자·상황을 바꿔야 하므로 힌트 답변보다 조금 높게


def generate_quiz(problem: str, n_trial: int = 0, max_trial: int = MAX_TRIAL) -> str:
    """현재 문제와 같은 개념을 쓰는 유사 퀴즈를 마크다운으로 돌려준다.

    problem: 현재 문제 텍스트
    """
    # 최대 시도 횟수를 넘으면 예외 발생 (06주차)
    if n_trial >= max_trial:
        raise ValueError("유사 퀴즈를 만들지 못했습니다. 잠시 후 다시 시도해 주세요.")
    if not problem or not problem.strip():
        raise ValueError("퀴즈를 만들 문제가 없습니다. 먼저 문제를 입력해 주세요.")

    quiz_prompt = QUIZ_USER_PROMPT.format(problem=problem.strip(), count=QUIZ_COUNT)

    messages = [
        {"role": "system", "content": QUIZ_SYSTEM_PROMPT},
        {"role": "user", "content": quiz_prompt},
    ]

    client = get_client()
    response = client.chat.completions.create(
        model=MODELS["chat"],
        temperature=TEMPERATURE,
        messages=messages,
    )

    quiz = response.choices[0].message.content
    # 비어 있거나 정답이 빠진 퀴즈는 다시 생성
    if not quiz or not quiz.strip() or "정답" not in quiz:
        return generate_quiz(problem, n_trial + 1, max_trial)
    return quiz.strip()
