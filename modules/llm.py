"""질문·답변 생성

교안 기준
- 03주차: Chat Completions API (client.chat.completions.create)
- 04주차: System Prompt로 튜터 페르소나 설정, messages 리스트로 멀티턴 대화
"""

from modules.client import get_client, MODELS
from modules.latex import normalize_latex
from prompts import TUTOR_SYSTEM_PROMPT, STAGE_PROMPTS

# 0에 가까울수록 정확한 답변, 1에 가까울수록 창의적인 답변 (03주차)
# 문제 풀이 튜터이므로 낮게 설정
TEMPERATURE = 0.2
# 한 문제로 대화가 길어져도 비용·컨텍스트 한도를 넘지 않도록 최근 메시지만 보낸다
MAX_HISTORY = 20


def chat(history: list[dict], stage: str) -> str:
    """대화 기록과 답변 단계를 받아 튜터 답변을 돌려준다.

    history: [{"role": "user" | "assistant", "content": "..."}, ...]
    stage:   "hint" | "approach" | "solution" | "followup"
    """
    if stage not in STAGE_PROMPTS:
        raise ValueError(f"알 수 없는 답변 단계입니다: {stage}")
    if not history:
        raise ValueError("질문 내용이 없습니다. 문제나 질문을 먼저 입력해 주세요.")

    # system 프롬프트(튜터 규칙 + 이번 단계 지시) + 지금까지의 대화 기록 (04주차 멀티턴)
    messages = [
        {"role": "system", "content": TUTOR_SYSTEM_PROMPT + "\n\n" + STAGE_PROMPTS[stage]},
    ]
    # 첫 메시지(문제)는 항상 남기고, 나머지는 최근 것만 보낸다
    if len(history) > MAX_HISTORY:
        history = history[:1] + history[-(MAX_HISTORY - 1):]
    for message in history:
        messages.append({"role": message["role"], "content": message["content"]})

    client = get_client()
    response = client.chat.completions.create(
        model=MODELS["chat"],
        temperature=TEMPERATURE,
        messages=messages,
    )

    answer = response.choices[0].message.content
    if not answer or not answer.strip():
        raise ValueError("튜터 답변을 받지 못했습니다. 다시 시도해 주세요.")
    return normalize_latex(answer.strip())
