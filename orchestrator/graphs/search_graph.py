"""검색 그래프 — 사용자가 검색할 때마다 호출.

collect(키워드 기반 탐색 / 없으면 저장소 조회) → match(조건 판정) → 결과

status 분기 (합의안 '에이전트 응답 형식' 표):
  success              → 결과를 화면에 돌려줌
  insufficient_results → 수집 단계에서 못 찾았으면 재탐색 1회, 그래도 없으면 '결과 없음'
  need_user_input      → 되묻기 질문을 화면에 돌려줌 (답은 extra_info 로 재호출)
  failed               → 어느 단계에서 실패했는지 메시지에 담아 돌려줌
                         (네트워크 끊김이면 NET_BACKOFF 초 쉬고 NET_RETRY 번 다시 시도)

모든 노드의 시작·끝·소요 시간과 에이전트 진행 문구가 실행 로그(run_log)로 남는다.
"""

import os
import time
from typing import Any, Optional, TypedDict

from langgraph.graph import StateGraph, START, END

from src.agents_gayeong import collector_agent
from src.agents_matching import matching_agent

from ..common import (SUCCESS, INSUFFICIENT, NEED_INPUT, FAILED, WARN, Progress, envelope,
                      error_kind, failure_text, logged_node, safe_call)

MAX_RETRY = 1  # 수집 재탐색 횟수 (회의 안건: 1회 또는 2회)
NET_RETRY = 1  # 네트워크 끊김 시 다시 시도하는 횟수
NET_BACKOFF = float(os.getenv("ORCH_NET_BACKOFF", "2"))  # 다시 시도하기 전 기다리는 초


class SearchState(TypedDict, total=False):
    conditions: dict          # 사용자 조건 (비로그인·로그인 같은 형식)
    keyword: Optional[str]
    mode: str                 # "fast"(목록) / "precise"(상세·정책함·소식지)
    base_date: Optional[str]
    client: Any
    mock: Any                 # 테스트용 가짜 LLM
    progress: Any
    retry_count: int
    net_retry_count: int
    collect_response: dict
    match_response: dict
    final: dict


def _progress(state: SearchState) -> Progress:
    return state.get("progress") or Progress()


def _profile(conditions: dict) -> dict:
    """수집 에이전트가 쓰는 간단한 프로필 모양으로 추린다."""
    return {
        "region": conditions.get("region"),
        "employment": conditions.get("employment"),
        "marital": conditions.get("marital"),
    }


def _p(state, *_, **__) -> Progress:
    return _progress(state)


@logged_node("collect", _p)
def collect_node(state: SearchState) -> dict:
    p = _progress(state)
    response = safe_call(
        "collector", collector_agent.collect, progress=p,
        keyword=state.get("keyword") or "",
        profile=_profile(state.get("conditions") or {}),
        client=state.get("client"),
        on_progress=p.hook("collector"),
    )
    return {"collect_response": response, "retry_count": state.get("retry_count", 0)}


@logged_node("match", _p)
def match_node(state: SearchState) -> dict:
    p = _progress(state)
    collected = state.get("collect_response") or {}
    p.note("orchestrator", "matching",
           f"가져온 정책 {len(((collected.get('data') or {}).get('policies')) or [])}건을 내 조건과 맞춰 보는 중입니다.")
    response = safe_call(
        "matching", matching_agent.match_collector_result, progress=p,
        conditions=state.get("conditions") or {},
        collector_response=collected,
        mode=state.get("mode", "fast"),
        base_date=state.get("base_date"),
        client=state.get("client"),
        mock=state.get("mock"),
    )
    return {"match_response": response}


@logged_node("expand", _p)
def expand_node(state: SearchState) -> dict:
    """수집 단계에서 결과가 없었을 때 한 번 더 찾아보게 한다."""
    p = _progress(state)
    count = state.get("retry_count", 0) + 1
    p.note("orchestrator", "expand", f"결과가 없어 다른 출처까지 다시 찾아봅니다. ({count}/{MAX_RETRY})")
    return {"retry_count": count}


@logged_node("net_retry", _p)
def net_retry_node(state: SearchState) -> dict:
    """와이파이 끊김 같은 일시적 네트워크 오류 — 잠깐 쉬고 한 번 더 수집한다."""
    p = _progress(state)
    count = state.get("net_retry_count", 0) + 1
    p.note("orchestrator", "net_retry",
           f"네트워크 오류로 {NET_BACKOFF:g}초 뒤 수집을 다시 시도합니다. ({count}/{NET_RETRY})",
           level=WARN, error_kind="network")
    time.sleep(NET_BACKOFF)
    return {"net_retry_count": count}


@logged_node("finish", _p)
def finish_node(state: SearchState) -> dict:
    p = _progress(state)
    collected = state.get("collect_response") or {}
    matched = state.get("match_response") or {}
    sources = matched.get("searched_sources") or collected.get("searched_sources") or []
    not_found = (collected.get("data") or {}).get("not_found_sources") or []

    # 수집이 실패하면 매칭까지 갈 것도 없다
    if collected.get("status") == FAILED:
        return {"final": envelope("orchestrator", FAILED,
                                  {"results": [], "steps": p.steps, "searched_sources": sources},
                                  failure_text("정책 수집", collected), sources)}
    if matched.get("status") == FAILED:
        return {"final": envelope("orchestrator", FAILED,
                                  {"results": [], "steps": p.steps, "searched_sources": sources},
                                  failure_text("조건 매칭", matched), sources)}

    data = dict(matched.get("data") or {})
    data.update({"steps": p.steps, "searched_sources": sources, "not_found_sources": not_found})

    status = matched.get("status", INSUFFICIENT)
    message = matched.get("message", "")
    if status == INSUFFICIENT and not_found:
        # 어디까지 찾아봤는지 알려 주는 것이 '결과 없음'보다 친절하다
        message = f"{message} · 확인한 출처: {', '.join(sources)}"

    tally = {}
    for item in data.get("results") or []:
        tally[item.get("judgement", "?")] = tally.get(item.get("judgement", "?"), 0) + 1
    p.note("orchestrator", "result",
           f"결과 {len(data.get('results') or [])}건 · "
           + (" / ".join(f"{k} {v}" for k, v in tally.items()) or "판정 없음")
           + f" · 확인한 출처: {', '.join(sources) or '없음'}")
    return {"final": envelope("orchestrator", status, data, message, sources)}


def route_after_collect(state: SearchState) -> str:
    response = state.get("collect_response") or {}
    if response.get("status") == FAILED:
        if error_kind(response) == "network" and state.get("net_retry_count", 0) < NET_RETRY:
            return "net_retry"
        return "finish"
    if response.get("status") == INSUFFICIENT and state.get("retry_count", 0) < MAX_RETRY:
        return "expand"
    return "match"


def build_search_graph():
    g = StateGraph(SearchState)
    g.add_node("collect", collect_node)
    g.add_node("expand", expand_node)
    g.add_node("match", match_node)
    g.add_node("net_retry", net_retry_node)
    g.add_node("finish", finish_node)
    g.add_edge(START, "collect")
    g.add_conditional_edges("collect", route_after_collect,
                            {"expand": "expand", "match": "match", "finish": "finish",
                             "net_retry": "net_retry"})
    g.add_edge("expand", "collect")
    g.add_edge("net_retry", "collect")
    g.add_edge("match", "finish")
    g.add_edge("finish", END)
    return g.compile()


def run_search(conditions: dict, keyword: str = "", mode: str = "fast",
               base_date: str = None, client: Any = None, mock: Any = None,
               on_progress=None) -> dict:
    """화면이 부르는 입구.

    conditions : 검색 조건 (extra_info 에 되묻기 답을 넣어 다시 부르면 된다)
    mode       : "fast" 목록용(LLM 없음) / "precise" 상세·정책함용
    """
    progress = Progress(sink=on_progress, graph="search", meta=_log_meta(conditions, keyword, mode))
    try:
        result = build_search_graph().invoke({
            "conditions": conditions,
            "keyword": keyword,
            "mode": mode,
            "base_date": base_date,
            "client": client,
            "mock": mock,
            "progress": progress,
        })
    except Exception as error:   # 그래프 자체가 깨져도 로그는 남기고 failed 로 돌려준다
        from ..common import explain_error
        progress.note("orchestrator", "error", f"검색 그래프 예외: {explain_error(error)}")
        return progress.finish(envelope("orchestrator", FAILED, {"results": [], "steps": progress.steps},
                                        f"검색 중 오류가 생겼습니다: {explain_error(error)}"))
    return progress.finish(result["final"])


def _log_meta(conditions: dict, keyword: str, mode: str) -> dict:
    """로그에 남길 조건. 생년월일·소득·user_id 같은 개인정보는 남기지 않는다 (기획서 8번)."""
    conditions = conditions or {}
    return {
        "keyword": keyword or "",
        "mode": mode,
        "user_type": conditions.get("user_type", "guest"),
        "region": conditions.get("region"),
        "has_extra_info": bool(conditions.get("extra_info")),
    }
