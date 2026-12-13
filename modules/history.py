"""학습 기록 저장·통계 (학습 대시보드·오답노트)

기록은 JSON 파일 하나에 저장한다. 기본 위치는 프로젝트의 data/history.json이고,
TUTOR_HISTORY_PATH 환경변수로 바꿀 수 있다.

    {
      "problems": [{"id", "created_at", "problem", "subject", "concept", "source", "steps"}],
      "quiz_attempts": [{"id", "problem_id", "concept", "created_at", "question", "choices",
                         "answer", "chosen", "correct", "explanation", "resolved", "retries"}]
    }

- steps: 그 문제에서 본 단계 ("hint", "approach", "solution")
- answer·chosen: 0부터 시작하는 보기 번호
- resolved: 틀린 문제를 오답노트에서 다시 풀어 맞혔는지
"""

from __future__ import annotations

import functools
import json
import os
import threading
import uuid
from datetime import datetime
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "history.json"
STEP_ORDER = ("hint", "approach", "solution")
UNCLASSIFIED = "미분류"  # 분류에 실패한 문제의 개념 이름

# Streamlit은 접속(탭)마다 스레드로 실행된다. 읽기 → 수정 → 저장이 겹쳐 기록이 사라지지 않게 한다.
_LOCK = threading.RLock()


def _locked(func):
    """기록 파일을 읽거나 고치는 함수를 한 번에 하나씩만 실행한다."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        with _LOCK:
            return func(*args, **kwargs)
    return wrapper


def _path() -> Path:
    return Path(os.getenv("TUTOR_HISTORY_PATH") or DEFAULT_PATH)


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


@_locked
def load() -> dict:
    """기록 전체를 읽는다. 파일이 없으면 빈 기록을 돌려준다."""
    path = _path()
    if not path.exists():
        return {"problems": [], "quiz_attempts": []}
    broken = ValueError("학습 기록 파일이 손상되어 읽을 수 없습니다. 학습 대시보드에서 기록을 초기화해 주세요.")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise broken from e
    if not isinstance(data, dict):
        raise broken
    data.setdefault("problems", [])
    data.setdefault("quiz_attempts", [])
    if not isinstance(data["problems"], list) or not isinstance(data["quiz_attempts"], list):
        raise broken
    return data


def _save(data: dict) -> None:
    """임시 파일에 쓴 뒤 바꿔치기해서, 저장 중 꺼져도 기록 파일이 깨지지 않게 한다."""
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        os.replace(tmp, path)
    except OSError:
        tmp.unlink(missing_ok=True)
        raise


def _find(items: list[dict], item_id: str) -> dict:
    for item in items:
        if item["id"] == item_id:
            return item
    raise ValueError("학습 기록에서 해당 항목을 찾을 수 없습니다.")


# ---------------------------------------------------------------------------
# 기록하기
# ---------------------------------------------------------------------------

def known_concepts() -> list[str]:
    """지금까지 기록된 개념 이름 (최근 순, 중복 없이). 분류에 실패한 '미분류'는 뺀다."""
    seen: dict[str, None] = {}
    for p in reversed(load()["problems"]):
        if p.get("concept") and p["concept"] != UNCLASSIFIED:
            seen.setdefault(p["concept"], None)
    return list(seen)


@_locked
def add_problem(problem: str, subject: str, concept: str, source: str) -> str:
    """새 문제를 기록하고 id를 돌려준다. source: "image" | "voice" | "text" """
    data = load()
    problem_id = _new_id("p")
    data["problems"].append({
        "id": problem_id,
        "created_at": _now(),
        "problem": problem,
        "subject": subject,
        "concept": concept,
        "source": source,
        "steps": [],
    })
    _save(data)
    return problem_id


@_locked
def add_step(problem_id: str, stage: str) -> None:
    """문제에서 힌트·풀이 방향·정답 중 어느 단계까지 봤는지 기록한다."""
    if stage not in STEP_ORDER:
        return
    data = load()
    problem = _find(data["problems"], problem_id)
    if stage not in problem["steps"]:
        problem["steps"].append(stage)
        _save(data)


@_locked
def add_quiz_results(problem_id: str | None, concept: str, quizzes: list[dict], chosen: list[int]) -> list[bool]:
    """퀴즈 채점 결과를 기록하고 문항별 정답 여부를 돌려준다."""
    if len(quizzes) != len(chosen):
        raise ValueError("모든 문항에 답을 골라 주세요.")
    data = load()
    results = []
    for quiz, pick in zip(quizzes, chosen):
        correct = pick == quiz["answer"]
        results.append(correct)
        data["quiz_attempts"].append({
            "id": _new_id("q"),
            "problem_id": problem_id,
            "concept": concept,
            "created_at": _now(),
            "question": quiz["question"],
            "choices": quiz["choices"],
            "answer": quiz["answer"],
            "chosen": pick,
            "correct": correct,
            "explanation": quiz["explanation"],
            "resolved": correct,
            "retries": 0,
        })
    _save(data)
    return results


@_locked
def retry_wrong(attempt_id: str, chosen: int) -> bool:
    """오답노트에서 다시 푼 결과를 기록한다. 맞히면 해결한 오답이 된다."""
    data = load()
    attempt = _find(data["quiz_attempts"], attempt_id)
    attempt["retries"] = attempt.get("retries", 0) + 1
    correct = chosen == attempt["answer"]
    if correct:
        attempt["resolved"] = True
        attempt["resolved_at"] = _now()
    _save(data)
    return correct


@_locked
def clear() -> None:
    """기록을 모두 지운다. 손상되어 읽을 수 없는 파일은 지우지 않고 옆에 백업해 둔다."""
    path = _path()
    try:
        load()
    except ValueError:
        os.replace(path, path.with_name(f"{path.stem}.broken-{datetime.now():%Y%m%d-%H%M%S}{path.suffix}"))
    _save({"problems": [], "quiz_attempts": []})


# ---------------------------------------------------------------------------
# 통계 (대시보드)
# ---------------------------------------------------------------------------

def summary() -> dict:
    """대시보드에 보여 줄 통계를 계산한다."""
    data = load()
    problems, attempts = data["problems"], data["quiz_attempts"]

    by_concept: dict[str, dict] = {}

    def row(concept: str, subject: str = "기타") -> dict:
        return by_concept.setdefault(concept, {
            "concept": concept, "subject": subject, "problems": 0, "solution_viewed": 0,
            "quiz_total": 0, "quiz_correct": 0, "wrong_open": 0, "last_at": "",
        })

    for p in problems:
        r = row(p.get("concept") or UNCLASSIFIED, p.get("subject") or "기타")
        r["problems"] += 1
        r["solution_viewed"] += "solution" in p["steps"]
        r["last_at"] = max(r["last_at"], p["created_at"])
    for a in attempts:
        r = row(a.get("concept") or UNCLASSIFIED)
        r["quiz_total"] += 1
        r["quiz_correct"] += a["correct"]
        r["wrong_open"] += not a["resolved"]
        r["last_at"] = max(r["last_at"], a["created_at"])

    concepts = []
    for r in by_concept.values():
        r["accuracy"] = r["quiz_correct"] / r["quiz_total"] if r["quiz_total"] else None
        concepts.append(r)
    concepts.sort(key=lambda r: r["last_at"], reverse=True)

    # 퀴즈를 2문항 이상 푼 개념 중 정답률이 가장 낮은 개념
    rated = [r for r in concepts if r["quiz_total"] >= 2 and r["accuracy"] < 1]
    weakest = min(rated, key=lambda r: (r["accuracy"], -r["quiz_total"])) if rated else None

    quiz_total = len(attempts)
    quiz_correct = sum(a["correct"] for a in attempts)
    return {
        "problem_count": len(problems),
        "self_solved": sum("solution" not in p["steps"] for p in problems),
        "quiz_total": quiz_total,
        "quiz_correct": quiz_correct,
        "quiz_accuracy": quiz_correct / quiz_total if quiz_total else None,
        "wrong_open": [a for a in reversed(attempts) if not a["resolved"]],
        "wrong_resolved": sum(1 for a in attempts if not a["correct"] and a["resolved"]),
        "concepts": concepts,
        "weakest": weakest,
        "recent_problems": list(reversed(problems))[:10],
    }
