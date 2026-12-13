"""학습 대시보드: 학습 기록 통계, 개념별 정답률, 오답노트 (화면만 담당)"""

from __future__ import annotations

import streamlit as st

from modules import history
from modules.client import describe_error

st.set_page_config(page_title="학습 대시보드 · AI 튜터", layout="wide")

CIRCLED = "①②③④"
STEP_LABELS = {"hint": "힌트", "approach": "풀이 방향", "solution": "정답 확인"}
SOURCE_LABELS = {"image": "사진", "voice": "음성", "text": "텍스트"}


def pct(value: float | None) -> str:
    return "-" if value is None else f"{value * 100:.0f}%"


def retry(attempt_id: str) -> None:
    """오답노트 '다시 풀기' 버튼"""
    chosen = st.session_state.get(f"retry_{attempt_id}")
    if chosen is None:
        st.session_state.retry_result = (attempt_id, None)
        return
    try:
        st.session_state.retry_result = (attempt_id, history.retry_wrong(attempt_id, chosen))
    except Exception as e:
        st.session_state.dashboard_error = describe_error(e)


def clear_history() -> None:
    try:
        history.clear()
    except Exception as e:
        st.session_state.dashboard_error = describe_error(e)


def render_reset() -> None:
    """기록 초기화. 기록 파일이 손상돼 통계를 못 읽을 때도 쓸 수 있어야 한다."""
    with st.expander("기록 초기화"):
        confirm = st.checkbox("학습 기록과 오답노트를 모두 지우는 데 동의합니다. 되돌릴 수 없습니다.")
        st.button("모든 기록 지우기", disabled=not confirm, on_click=clear_history, type="secondary")


# ---------------------------------------------------------------------------
# 화면
# ---------------------------------------------------------------------------

with st.sidebar:
    st.title("AI 튜터")
    st.page_link("app.py", label="튜터와 대화", icon=":material/chat:")
    st.page_link("pages/dashboard.py", label="학습 대시보드", icon=":material/monitoring:")

st.title("학습 대시보드")

if error := st.session_state.pop("dashboard_error", None):
    st.error(error)

try:
    stats = history.summary()
except Exception as e:
    st.error(describe_error(e))
    render_reset()
    st.stop()

if stats["problem_count"] == 0 and stats["quiz_total"] == 0:
    st.info("아직 학습 기록이 없어요. 튜터와 문제를 풀고 유사 퀴즈를 채점하면 여기에 모여요.")
    st.page_link("app.py", label="문제 풀러 가기", icon=":material/arrow_forward:")
    st.stop()

# --- 핵심 지표 -------------------------------------------------------------
c1, c2, c3, c4 = st.columns(4)
c1.metric("푼 문제", f"{stats['problem_count']}개")
c2.metric(
    "스스로 푼 비율",
    pct(stats["self_solved"] / stats["problem_count"]) if stats["problem_count"] else "-",
    help="전체 풀이와 정답을 요청하지 않고 끝낸 문제의 비율",
)
c3.metric("퀴즈 정답률", pct(stats["quiz_accuracy"]),
          help=f"{stats['quiz_total']}문항 중 {stats['quiz_correct']}문항 정답")
c4.metric("남은 오답", f"{len(stats['wrong_open'])}개",
          help=f"오답노트에서 다시 풀어 맞힌 문제: {stats['wrong_resolved']}개")

if stats["weakest"]:
    w = stats["weakest"]
    st.warning(
        f"**가장 약한 개념: {w['concept']}** · 퀴즈 정답률 {pct(w['accuracy'])} "
        f"({w['quiz_total']}문항 중 {w['quiz_correct']}문항). 이 개념 문제를 더 풀어 보세요.",
        icon=":material/trending_down:",
    )

# 탭 이름에 개수를 넣으면 다시 풀 때마다 이름이 바뀌어 첫 탭으로 돌아가므로 고정 이름을 쓴다
tab_concept, tab_wrong, tab_recent = st.tabs(["개념별 현황", "오답노트", "최근 푼 문제"])

# --- 개념별 현황 -----------------------------------------------------------
with tab_concept:
    rows = [
        {
            "개념": r["concept"],
            "과목": r["subject"],
            "푼 문제": r["problems"],
            "정답 확인한 문제": r["solution_viewed"],
            "퀴즈 문항": r["quiz_total"],
            "퀴즈 정답률": None if r["accuracy"] is None else round(r["accuracy"] * 100),
            "남은 오답": r["wrong_open"],
        }
        for r in stats["concepts"]
    ]
    st.dataframe(
        rows,
        hide_index=True,
        width="stretch",
        column_config={
            "퀴즈 정답률": st.column_config.ProgressColumn(
                "퀴즈 정답률", min_value=0, max_value=100, format="%d%%",
                help="유사 퀴즈를 풀지 않은 개념은 비어 있어요",
            ),
        },
    )

# --- 오답노트 --------------------------------------------------------------
with tab_wrong:
    if not stats["wrong_open"]:
        st.success("남은 오답이 없어요!" + (f" 다시 풀어 맞힌 문제 {stats['wrong_resolved']}개." if stats["wrong_resolved"] else ""))
    last = st.session_state.pop("retry_result", None)
    for a in stats["wrong_open"]:
        with st.container(border=True):
            st.caption(f"{a['concept']} · {a['created_at'][:10]}" + (f" · 다시 푼 횟수 {a['retries']}" if a["retries"] else ""))
            st.markdown(a["question"])
            st.radio(
                "답 고르기",
                options=range(len(a["choices"])),
                format_func=lambda j, a=a: f"{CIRCLED[j]} {a['choices'][j]}",
                index=None,
                key=f"retry_{a['id']}",
                label_visibility="collapsed",
            )
            st.button("다시 풀기", key=f"retry_btn_{a['id']}", on_click=retry, args=(a["id"],))
            if last and last[0] == a["id"]:
                if last[1] is None:
                    st.warning("답을 먼저 골라 주세요.")
                else:
                    st.error("아직 틀렸어요. 해설을 보고 다시 생각해 보세요.")
            with st.expander("처음 고른 답과 해설"):
                st.markdown(f"- 처음 고른 답: {CIRCLED[a['chosen']]} {a['choices'][a['chosen']]}")
                st.markdown(a["explanation"])
    if last and last[1]:
        st.toast("정답이에요! 오답노트에서 해결했어요.", icon=":material/check_circle:")

# --- 최근 푼 문제 ----------------------------------------------------------
with tab_recent:
    for p in stats["recent_problems"]:
        steps = " → ".join(STEP_LABELS[s] for s in history.STEP_ORDER if s in p["steps"]) or "-"
        with st.expander(f"{p['created_at'][:16].replace('T', ' ')} · {p['concept']} · {SOURCE_LABELS.get(p['source'], p['source'])}"):
            st.markdown(p["problem"])
            st.caption(f"본 단계: {steps}")

# --- 기록 초기화 -----------------------------------------------------------
st.divider()
render_reset()
