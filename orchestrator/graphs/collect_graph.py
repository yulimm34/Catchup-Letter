"""수집 그래프 — 매일 00:00 스케줄러가 호출.

refresh(전체 수집·저장) → summarize_one_liners(한 줄 요약 생성·저장)

refresh 가 failed 면 요약은 하지 않는다. 저장된 정책이 없으니 요약할 것도 없고,
그날 검색은 전날 저장분을 쓰게 되므로 그 사실을 기록해 화면에 알린다.
"""

import os
import time
from typing import Any, Optional, TypedDict

from langgraph.graph import StateGraph, START, END

from src.agents_gayeong import refresh as refresh_mod
from src.agents_gayeong import summary_agent

from ..common import (SUCCESS, FAILED, WARN, Progress, envelope, error_kind, explain_error,
                      failure_text, logged_node, safe_call)

MAX_RETRY = 1  # refresh 실패 시 재시도 횟수
NET_BACKOFF = float(os.getenv("ORCH_NET_BACKOFF", "2"))  # 네트워크 오류면 쉬었다가 재시도


class CollectState(TypedDict, total=False):
    fetch_youth: bool             # False 면 온통청년 캐시 사용 (개발 확인용)
    summary_limit: Optional[int]  # 시험용으로 앞 N건만 요약
    client: Any                   # OpenAI 클라이언트 (테스트용)
    progress: Any                 # Progress 객체
    retry_count: int
    refresh_response: dict
    summary_response: dict
    final: dict


def _progress(state: CollectState) -> Progress:
    return state.get("progress") or Progress()


def _p(state, *_, **__) -> Progress:
    return _progress(state)


@logged_node("refresh", _p)
def refresh_node(state: CollectState) -> dict:
    p = _progress(state)
    response = safe_call(
        "collector", refresh_mod.refresh, progress=p,
        client=state.get("client"),
        on_progress=p.hook("collector"),
        fetch_youth=state.get("fetch_youth", True),
    )
    return {"refresh_response": response, "retry_count": state.get("retry_count", 0)}


@logged_node("retry", _p)
def retry_node(state: CollectState) -> dict:
    p = _progress(state)
    count = state.get("retry_count", 0) + 1
    kind = error_kind(state.get("refresh_response") or {})
    wait = NET_BACKOFF if kind == "network" else 0
    p.note("orchestrator", "retry",
           f"수집에 실패해 다시 시도합니다. ({count}/{MAX_RETRY}) · 오류종류={kind}"
           + (f" · {wait:g}초 대기" if wait else ""), level=WARN, error_kind=kind)
    time.sleep(wait)
    return {"retry_count": count}


@logged_node("summarize", _p)
def summarize_node(state: CollectState) -> dict:
    p = _progress(state)
    needed = (state["refresh_response"].get("data") or {}).get("needs_summary", 0)
    if not needed:
        p.note("orchestrator", "skip", "새로 요약할 정책이 없습니다.")
        return {"summary_response": envelope("summary", SUCCESS, {"done": 0}, "요약할 정책 없음")}
    response = safe_call(
        "summary", summary_agent.summarize_one_liners, progress=p,
        client=state.get("client"),
        on_progress=p.hook("summary"),
        limit=state.get("summary_limit"),
    )
    return {"summary_response": response}


@logged_node("finish", _p)
def finish_node(state: CollectState) -> dict:
    p = _progress(state)
    refreshed = state.get("refresh_response") or {}
    summarized = state.get("summary_response") or {}

    if refreshed.get("status") == FAILED:
        p.note("orchestrator", "failed", "수집에 실패했습니다. 검색은 기존 저장분으로 동작합니다.")
        return {"final": envelope(
            "orchestrator", FAILED,
            {"refresh": refreshed.get("data"), "summary": None, "steps": p.steps},
            failure_text("수집", refreshed) + " · 검색은 기존 저장분으로 동작합니다.",
            refreshed.get("searched_sources"),
        )}

    saved = (refreshed.get("data") or {}).get("saved", 0)
    done = (summarized.get("data") or {}).get("done", 0)
    status = SUCCESS if summarized.get("status") != FAILED else FAILED
    message = f"정책 {saved}건 저장, 한 줄 요약 {done}건 생성"
    if summarized.get("status") == FAILED:
        message = failure_text("요약", summarized) + f" (정책 {saved}건은 저장됨)"

    return {"final": envelope(
        "orchestrator", status,
        {"refresh": refreshed.get("data"), "summary": summarized.get("data"), "steps": p.steps},
        message, refreshed.get("searched_sources"),
    )}


NO_RETRY_HINTS = ("권한", "키가 잘못", "키 오류", "_KEY")  # 설정 문제는 다시 해도 같다


def route_after_refresh(state: CollectState) -> str:
    response = state.get("refresh_response") or {}
    reason = (response.get("message") or "")
    retryable = not any(hint in reason for hint in NO_RETRY_HINTS)
    if response.get("status") == FAILED and retryable and state.get("retry_count", 0) < MAX_RETRY:
        return "retry"
    if response.get("status") == FAILED:
        return "finish"
    return "summarize"


def build_collect_graph():
    g = StateGraph(CollectState)
    g.add_node("refresh", refresh_node)
    g.add_node("retry", retry_node)
    g.add_node("summarize", summarize_node)
    g.add_node("finish", finish_node)
    g.add_edge(START, "refresh")
    g.add_conditional_edges("refresh", route_after_refresh,
                            {"retry": "retry", "summarize": "summarize", "finish": "finish"})
    g.add_edge("retry", "refresh")
    g.add_edge("summarize", "finish")
    g.add_edge("finish", END)
    return g.compile()


def run_daily_collect(fetch_youth: bool = True, summary_limit: Optional[int] = None,
                      client: Any = None, on_progress=None) -> dict:
    """스케줄러(또는 수동 실행)가 부르는 입구."""
    progress = Progress(sink=on_progress, graph="collect",
                        meta={"fetch_youth": fetch_youth, "summary_limit": summary_limit})
    try:
        result = build_collect_graph().invoke({
            "fetch_youth": fetch_youth,
            "summary_limit": summary_limit,
            "client": client,
            "progress": progress,
        })
    except Exception as error:
        progress.note("orchestrator", "error", f"수집 그래프 예외: {explain_error(error)}")
        return progress.finish(envelope("orchestrator", FAILED, {"steps": progress.steps},
                                        f"수집 중 오류가 생겼습니다: {explain_error(error)}"))
    return progress.finish(result["final"])
