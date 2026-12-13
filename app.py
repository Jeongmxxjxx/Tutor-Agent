"""Streamlit 화면으로 app.py는 화면 구성과 st.session_state 관리 담당"""

from __future__ import annotations

import importlib
import uuid
from types import ModuleType
from typing import Any

import streamlit as st

from modules.client import describe_error

st.set_page_config(page_title="AI 튜터", layout="wide")

IMAGE_TYPES = ["png", "jpg", "jpeg", "webp"]
CIRCLED = "①②③④"

# (stage, 버튼 이름, 화면에 남길 사용자 요청 문장)
ACTIONS = {
    "approach": ("풀이 방향", "풀이 방향을 알려 주세요."),
    "solution": ("정답과 전체 풀이", "전체 풀이와 정답을 보여 주세요."),
    "quiz": ("유사 퀴즈", "같은 개념으로 유사 문제를 내 주세요."),
}
STEPS = ("hint", "approach", "solution")
UNCLASSIFIED = {"subject": "기타", "concept": "미분류"}


# ---------------------------------------------------------------------------
# 기능 모듈 연결
# ---------------------------------------------------------------------------

def _load_module(name: str) -> ModuleType | None:
    try:
        return importlib.import_module(f"modules.{name}")
    except ModuleNotFoundError as e:
        if e.name == f"modules.{name}":
            return None  # 아직 파일 없음
        raise


MODULES = {name: _load_module(name) for name in ("vision", "stt", "llm", "quiz", "analyzer", "history")}


def call_module(module: str, func: str, *args: Any, spinner: str = "처리 중...") -> Any:
    """기능 모듈 호출. 실패하면 오류 메시지를 상태에 저장하고 None을 반환한다."""
    target = getattr(MODULES.get(module), func, None)
    if not callable(target):
        st.session_state.error = f"modules/{module}.py의 {func}()가 아직 구현되지 않았습니다."
        return None
    try:
        with st.spinner(spinner):
            return target(*args)
    except Exception as e:
        st.session_state.error = describe_error(e)
        return None


def try_module(module: str, func: str, *args: Any, default: Any = None, notice: str | None = None) -> Any:
    """부가 기능(문제 분류·학습 기록) 호출. 실패해도 튜터 대화는 막지 않고 기본값을 돌려준다."""
    target = getattr(MODULES.get(module), func, None)
    if not callable(target):
        return default
    try:
        return target(*args)
    except Exception as e:
        if notice:
            st.session_state.notice = f"{notice} ({describe_error(e)})"
        return default


# ---------------------------------------------------------------------------
# 세션 상태
# ---------------------------------------------------------------------------

def new_state() -> dict[str, Any]:
    return {
        # 채팅 기록: {"role", "content", "text", "image", "audio", "problem", "stage", "quiz", ...}
        "messages": [],
        "problem": "",          # 현재 문제 텍스트
        "problem_start": 0,     # LLM에 넘길 기록의 시작 위치
        "steps": set(),         # 현재 문제에서 진행한 단계 (hint / approach / solution)
        "problem_id": None,     # 학습 기록의 문제 id
        "concept": "",          # 현재 문제의 핵심 개념
        "pending": None,        # 이번 실행에서 처리할 입력 {"text", "image", "image_mime", "audio", "audio_name", "action"}
        "error": None,
        "notice": None,         # 대화는 계속되지만 알려야 할 내용 (학습 기록 저장 실패 등)
    }


def init_state() -> None:
    for key, value in new_state().items():
        st.session_state.setdefault(key, value)


def start_new_chat() -> None:
    """사이드바 '새 대화'"""
    for key, value in new_state().items():
        st.session_state[key] = value


def llm_history() -> list[dict]:
    """현재 문제의 대화 기록을 llm.chat() 형식으로 만든다."""
    return [
        {"role": m["role"], "content": m["content"]}
        for m in st.session_state.messages[st.session_state.problem_start:]
    ]


# ---------------------------------------------------------------------------
# 유사 퀴즈
# ---------------------------------------------------------------------------

def quiz_to_text(quizzes: list[dict], chosen: list[int] | None = None) -> str:
    """퀴즈를 LLM 대화 기록용 텍스트로 만든다. 채점 후에는 학생 선택도 넣어 이어지는 질문에 답할 수 있게 한다."""
    lines = ["[유사 퀴즈]"]
    for i, q in enumerate(quizzes):
        choices = "  ".join(f"{CIRCLED[j]} {c}" for j, c in enumerate(q["choices"]))
        lines += [f"{i + 1}. {q['question']}", f"   {choices}",
                  f"   정답: {CIRCLED[q['answer']]} / 해설: {q['explanation']}"]
        if chosen is not None:
            mark = "정답" if chosen[i] == q["answer"] else "오답"
            lines.append(f"   학생 선택: {CIRCLED[chosen[i]]} ({mark})")
    return "\n".join(lines)


def grade_quiz(index: int) -> None:
    """퀴즈 '채점하기' 버튼"""
    message = st.session_state.messages[index]
    quizzes = message["quiz"]
    chosen = [st.session_state.get(f"quiz_{message['quiz_id']}_{i}") for i in range(len(quizzes))]
    if any(c is None for c in chosen):
        st.session_state.error = "모든 문항에 답을 골라 주세요."
        return

    message["chosen"] = chosen
    message["content"] = quiz_to_text(quizzes, chosen)
    # [수정 전] 저장 결과를 확인하지 않아, 저장에 실패해도 화면에 "오답노트에 저장했어요"가 나왔다.
    # try_module("history", "add_quiz_results", message.get("problem_id"), message.get("concept") or "미분류",
    #            quizzes, chosen, notice="채점 결과를 학습 기록에 저장하지 못했습니다.")
    # [수정 후] 저장 성공 여부를 message["saved"]에 남긴다. (실패하면 try_module이 기본값 None을 돌려준다)
    #           render_quiz()가 이 값을 보고 저장됐을 때만 안내 문구를 보여 준다.
    results = try_module("history", "add_quiz_results", message.get("problem_id"), message.get("concept") or "미분류",
                         quizzes, chosen, notice="채점 결과를 학습 기록에 저장하지 못했습니다.")
    message["saved"] = results is not None


# ---------------------------------------------------------------------------
# 입력 처리
# ---------------------------------------------------------------------------

def queue_input(value: Any) -> None:
    """입력(텍스트·이미지·음성)을 이번 실행에서 처리하도록 저장"""
    image = value.files[0] if value.files else None
    audio = value.audio
    st.session_state.pending = {
        "text": (value.text or "").strip(),
        "image": image.getvalue() if image else None,
        "image_mime": (image.type if image else None) or "image/jpeg",
        "audio": audio.getvalue() if audio else None,
        "audio_name": getattr(audio, "name", None) or "recording.wav",
        "action": None,
    }


def queue_action(action: str) -> None:
    """답변 아래 버튼(풀이 방향·정답·유사 퀴즈) 클릭"""
    st.session_state.pending = {"text": ACTIONS[action][1], "image": None, "audio": None, "action": action}


def record_new_problem(source: str) -> None:
    """새 문제의 과목·개념을 분류해 학습 기록에 남긴다. 실패해도 대화는 계속한다."""
    with st.spinner("학습 기록에 저장하는 중..."):
        known = try_module("history", "known_concepts", default=[])
        info = try_module("analyzer", "classify_problem", st.session_state.problem, known, default=UNCLASSIFIED)
        st.session_state.concept = info["concept"]
        st.session_state.problem_id = try_module(
            "history", "add_problem", st.session_state.problem, info["subject"], info["concept"], source,
            notice="학습 기록을 저장하지 못했습니다.",
        )


def handle_pending() -> None:
    """입력을 처리해 사용자·튜터 메시지를 기록에 추가한다.

    중간에 실패하면 아무것도 기록하지 않고 오류만 표시한다 (UI 상태 복구).
    """
    pending = st.session_state.pending
    st.session_state.pending = None
    action = pending["action"]

    # 처리 중에도 사용자 입력이 바로 보이도록 먼저 그린다
    with st.chat_message("user"):
        if pending["image"]:
            st.image(pending["image"], width=280)
        if pending["audio"]:
            st.audio(pending["audio"], format="audio/wav")
        if pending["text"]:
            st.markdown(pending["text"])

    with st.chat_message("assistant"):
        text = pending["text"]

        # 음성 → 텍스트
        if pending["audio"]:
            spoken = call_module("stt", "transcribe", pending["audio"], pending["audio_name"], spinner="음성을 인식하는 중...")
            if spoken is None:
                return
            text = f"{text}\n\n{spoken}".strip()

        # 이미지 → 문제 텍스트
        extracted = None
        if pending["image"]:
            extracted = call_module("vision", "extract_problem", pending["image"], pending["image_mime"], spinner="사진에서 문제를 읽는 중...")
            if extracted is None:
                return

        if not text and not extracted:
            st.session_state.error = "질문 내용을 입력하거나 이미지·음성을 첨부해 주세요."
            return

        # [수정 전] 이미지가 오거나 현재 문제가 없으면 무조건 새 문제로 처리했다.
        #   - 첫 입력이 "안녕하세요" 같은 인사여도 문제로 기록되어 대시보드의 '푼 문제' 수에 들어갔다.
        #   - 풀던 문제의 내 풀이를 사진으로 올려도 새 문제로 바뀌어 현재 문제가 초기화됐다.
        # # 이미지가 오거나 현재 문제가 없으면 새 문제.
        # # 텍스트·음성만 왔으면 현재 문제와 다른 새 문제인지 AI가 판단한다 (판단 실패 시 이어지는 질문)
        # is_new_problem = action is None and (extracted is not None or not st.session_state.problem)
        # if action is None and not is_new_problem:
        #     with st.spinner("질문을 확인하는 중..."):
        #         is_new_problem = try_module("analyzer", "is_new_problem", st.session_state.problem, text, default=False)
        #
        # content = text
        # if extracted is not None:
        #     content = f"[사진에서 인식한 문제]\n{extracted}" + (f"\n\n{text}" if text else "")
        # [수정 후] 경우를 나눠 판단한다. (버튼 클릭(action)은 전과 같이 새 문제가 아니다)
        #   1) 현재 문제가 없고 사진이 왔다          → 새 문제 (전과 같음)
        #   2) 현재 문제가 없고 텍스트·음성만 왔다    → analyzer.is_problem()으로 인사·잡담인지 판단.
        #      문제가 아니면 기록하지 않고 튜터가 대화로만 답한다. (판단 실패 시 전처럼 새 문제)
        #   3) 현재 문제가 있다                      → 사진이 와도 analyzer.is_new_problem()으로 판단.
        #      사진 속 내용이 현재 문제의 풀이면 이어지는 질문이 된다.
        #      (판단 실패 시 전과 같이 사진은 새 문제, 텍스트·음성은 이어지는 질문)
        photo_text = f"{extracted}\n\n{text}".strip() if extracted is not None else text
        if action is not None:
            is_new_problem = False
        elif not st.session_state.problem:
            is_new_problem = True
            if extracted is None:
                with st.spinner("질문을 확인하는 중..."):
                    is_new_problem = try_module("analyzer", "is_problem", text, default=True)
        else:
            with st.spinner("질문을 확인하는 중..."):
                is_new_problem = try_module("analyzer", "is_new_problem", st.session_state.problem, photo_text,
                                            default=extracted is not None)

        # [수정 후] 사진이 이어지는 질문(내 풀이 등)이면 LLM이 새 문제로 오해하지 않게 머리말을 바꾼다.
        content = text
        if extracted is not None:
            label = "[사진에서 인식한 문제]" if is_new_problem else "[학생이 올린 사진의 내용]"
            content = f"{label}\n{extracted}" + (f"\n\n{text}" if text else "")

        # 실패 시 되돌릴 상태
        prev = (st.session_state.problem, st.session_state.problem_start, set(st.session_state.steps),
                st.session_state.problem_id, st.session_state.concept)
        if is_new_problem:
            st.session_state.problem = (extracted or text).strip()
            st.session_state.problem_start = len(st.session_state.messages)
            st.session_state.steps = set()
            st.session_state.problem_id = None
            st.session_state.concept = ""
        st.session_state.messages.append({
            "role": "user",
            "content": content,      # LLM에 넘기는 내용
            "text": text,            # 화면에 보여줄 문장 (음성은 인식 결과)
            "image": pending["image"],
            "audio": pending["audio"],
            "problem": extracted,
        })

        # 튜터 답변
        if action == "quiz":
            stage = "quiz"
            quizzes = call_module("quiz", "generate_quiz", st.session_state.problem, spinner="유사 퀴즈를 만드는 중...")
            answer = quiz_to_text(quizzes) if quizzes else None
        else:
            stage = action or ("hint" if is_new_problem else "followup")
            quizzes = None
            answer = call_module("llm", "chat", llm_history(), stage, spinner="튜터가 생각하는 중...")

        if not answer:
            st.session_state.messages.pop()
            (st.session_state.problem, st.session_state.problem_start, st.session_state.steps,
             st.session_state.problem_id, st.session_state.concept) = prev
            return

        message = {"role": "assistant", "content": answer, "stage": stage}
        if quizzes:
            message.update(quiz=quizzes, quiz_id=uuid.uuid4().hex[:8], chosen=None,
                           problem_id=st.session_state.problem_id, concept=st.session_state.concept)
        st.session_state.messages.append(message)

        # 학습 기록
        if is_new_problem:
            source = "image" if extracted is not None else "voice" if pending["audio"] else "text"
            record_new_problem(source)
        if stage in STEPS:
            st.session_state.steps.add(stage)
            if st.session_state.problem_id:
                try_module("history", "add_step", st.session_state.problem_id, stage)


# ---------------------------------------------------------------------------
# 화면
# ---------------------------------------------------------------------------

def render_quiz(index: int, message: dict) -> None:
    """유사 퀴즈: 채점 전에는 보기 선택, 채점 후에는 결과와 해설"""
    quizzes, chosen = message["quiz"], message.get("chosen")
    st.markdown("**유사 퀴즈**" + (" · 보기를 골라 채점해 보세요." if chosen is None else ""))

    if chosen is None:
        with st.form(f"quiz_form_{message['quiz_id']}", border=True):
            for i, q in enumerate(quizzes):
                st.markdown(f"**{i + 1}.** {q['question']}")
                st.radio(
                    f"{i + 1}번 답",
                    options=range(len(q["choices"])),
                    format_func=lambda j, q=q: f"{CIRCLED[j]} {q['choices'][j]}",
                    index=None,
                    key=f"quiz_{message['quiz_id']}_{i}",
                    label_visibility="collapsed",
                )
            st.form_submit_button("채점하기", type="primary", on_click=grade_quiz, args=(index,))
        return

    n_correct = sum(c == q["answer"] for c, q in zip(chosen, quizzes))
    st.markdown(f"#### {len(quizzes)}문제 중 {n_correct}문제 정답")
    for i, (q, c) in enumerate(zip(quizzes, chosen)):
        correct = c == q["answer"]
        st.markdown(f"{'✅' if correct else '❌'} **{i + 1}.** {q['question']}")
        lines = []
        for j, choice in enumerate(q["choices"]):
            label = f"{CIRCLED[j]} {choice}"
            if j == q["answer"]:
                label = f"**{label}** ← 정답"
            elif j == c:
                label = f"{label} ← 내 답 (오답)"
            lines.append(f"- {label}")
        st.markdown("\n".join(lines))
        with st.expander("해설"):
            st.markdown(q["explanation"])
    # [수정 전] 틀린 문제가 있으면 저장 성공 여부와 관계없이 항상 안내 문구를 보여 줬다.
    # if n_correct < len(quizzes):
    #     st.caption("틀린 문제는 학습 대시보드의 오답노트에 저장했어요.")
    # [수정 후] grade_quiz()가 남긴 message["saved"]가 True일 때(실제로 저장됐을 때)만 보여 준다.
    if n_correct < len(quizzes) and message.get("saved"):
        st.caption("틀린 문제는 학습 대시보드의 오답노트에 저장했어요.")


def render_message(index: int, message: dict) -> None:
    with st.chat_message(message["role"]):
        if message.get("image"):
            st.image(message["image"], width=280)
        if message.get("audio"):
            st.audio(message["audio"], format="audio/wav")
        if message.get("problem"):
            with st.expander("인식된 문제"):
                st.markdown(message["problem"])
        if message.get("quiz"):
            render_quiz(index, message)
        else:
            st.markdown(message["text"] if message["role"] == "user" else message["content"])


def render_actions() -> None:
    """마지막 튜터 답변 아래의 빠른 버튼"""
    messages = st.session_state.messages
    if not st.session_state.problem or not messages or messages[-1]["role"] != "assistant":
        return

    for col, (action, (label, _)) in zip(st.columns(len(ACTIONS)), ACTIONS.items()):
        col.button(
            label,
            key=f"action_{action}",
            on_click=queue_action,
            args=(action,),
            disabled=action in st.session_state.steps,  # 이미 본 풀이 방향·정답은 비활성화
            width="stretch",
        )


def render_welcome() -> None:
    st.title("AI 튜터")
    with st.chat_message("assistant"):
        st.markdown(
            "안녕하세요! 풀고 싶은 문제를 보내 주세요.\n\n"
            "- **사진**을 올리거나\n"
            "- **음성**으로 얘기하거나\n"
            "- **텍스트**로 입력해도 됩니다.\n\n"
            "차근차근 알려 드릴게요. 푼 문제와 퀴즈 결과는 **학습 대시보드**에 모아 드려요."
        )


# ---------------------------------------------------------------------------
# 실행
# ---------------------------------------------------------------------------

init_state()

with st.sidebar:
    st.title("AI 튜터")
    st.page_link("app.py", label="튜터와 대화", icon=":material/chat:")
    st.page_link("pages/dashboard.py", label="학습 대시보드", icon=":material/monitoring:")
    st.divider()
    st.button("새 대화", on_click=start_new_chat, width="stretch")
    if st.session_state.concept:
        st.caption(f"현재 문제 개념: **{st.session_state.concept}**")

submitted = st.chat_input(
    "문제를 입력하거나 사진·음성으로 질문하세요",
    accept_file=True,
    file_type=IMAGE_TYPES,
    accept_audio=True,
)
if submitted:
    queue_input(submitted)

if not st.session_state.messages and not st.session_state.pending:
    render_welcome()

for i, message in enumerate(st.session_state.messages):
    render_message(i, message)

if st.session_state.pending:
    handle_pending()
    st.rerun()

if st.session_state.error:
    st.error(st.session_state.error)
    st.session_state.error = None

if st.session_state.notice:
    st.toast(st.session_state.notice)
    st.session_state.notice = None

render_actions()
