"""검색 그래프 — 사용자가 검색할 때마다 호출.

collect(키워드 기반 탐색 / 없으면 저장소 조회) → match(조건 판정) → 결과

status 분기 (합의안 '에이전트 응답 형식' 표):
  success              → 결과를 화면에 돌려줌
  insufficient_results → 수집 단계에서 못 찾았으면 재탐색 1회, 그래도 없으면 '결과 없음'
  need_user_input      → 되묻기 질문을 화면에 돌려줌 (답은 extra_info 로 재호출)
  failed               → 어느 단계에서 실패했는지 메시지에 담아 돌려줌
"""

from typing import Any, Optional, TypedDict

from langgraph.graph import StateGraph, START, END

from src.agents_gayeong import collector_agent
from src.agents_matching import matching_agent

from ..common import SUCCESS, INSUFFICIENT, NEED_INPUT, FAILED, Progress, envelope, failure_text, safe_call

MAX_RETRY = 1  # 수집 재탐색 횟수 (회의 안건: 1회 또는 2회)


class SearchState(TypedDict, total=False):
    conditions: dict          # 사용자 조건 (비로그인·로그인 같은 형식)
    keyword: Optional[str]
    mode: str                 # "fast"(목록) / "precise"(상세·정책함·소식지)
    base_date: Optional[str]
    client: Any
    mock: Any                 # 테스트용 가짜 LLM
    progress: Any
    retry_count: int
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


def expand_node(state: SearchState) -> dict:
    """수집 단계에서 결과가 없었을 때 한 번 더 찾아보게 한다."""
    p = _progress(state)
    count = state.get("retry_count", 0) + 1
    p.note("orchestrator", "expand", f"결과가 없어 다른 출처까지 다시 찾아봅니다. ({count}/{MAX_RETRY})")
    return {"retry_count": count}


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
    return {"final": envelope("orchestrator", status, data, message, sources)}


def route_after_collect(state: SearchState) -> str:
    response = state.get("collect_response") or {}
    if response.get("status") == FAILED:
        return "finish"
    if response.get("status") == INSUFFICIENT and state.get("retry_count", 0) < MAX_RETRY:
        return "expand"
    return "match"


def build_search_graph():
    g = StateGraph(SearchState)
    g.add_node("collect", collect_node)
    g.add_node("expand", expand_node)
    g.add_node("match", match_node)
    g.add_node("finish", finish_node)
    g.add_edge(START, "collect")
    g.add_conditional_edges("collect", route_after_collect,
                            {"expand": "expand", "match": "match", "finish": "finish"})
    g.add_edge("expand", "collect")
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
    progress = Progress(sink=on_progress)
    result = build_search_graph().invoke({
        "conditions": conditions,
        "keyword": keyword,
        "mode": mode,
        "base_date": base_date,
        "client": client,
        "mock": mock,
        "progress": progress,
    })
    return result["final"]
