"""검색 그래프 (사용자 검색마다 실행): 조건 → 매칭 → 결과.

status 분기 (합의안 '에이전트 응답 형식' 표 그대로):
  success              → 결과 정리 후 종료
  insufficient_results → 추가 출처 탐색 요청 후 재매칭 (최대 MAX_RETRY회)
  need_user_input      → 질문을 담아 종료 (화면이 질문 표시, 답은 extra_info로 재호출)
  failed               → message 기록, 조건 필터 결과만으로 대체 종료
"""

from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from schemas import Policy, UserProfile, AgentResponse, MatchResult
from repository import PolicyRepository

MAX_RETRY = 1   # 회의에서 1회/2회 확정 전까지 임시값 (서영 담당 안건)


class SearchState(TypedDict, total=False):
    user: UserProfile
    candidates: list[Policy]
    match_response: AgentResponse
    retry_count: int
    final: dict                 # 웹(C)에 돌려줄 최종 JSON


def build_search_graph(repo: PolicyRepository):

    def load_node(state: SearchState) -> dict:
        # DB(저장소)에서 후보를 읽는다. 온통청년 API를 부르지 않는다.
        return {"candidates": repo.find_policies(state["user"]),
                "retry_count": state.get("retry_count", 0)}

    def match_node(state: SearchState) -> dict:
        # [stub] 진짜 버전: B의 매칭 함수 (합의안 매칭 규칙 표 적용)
        results = [
            MatchResult(policy_id=p.policy_id, judgement="충족",
                        reasons=["(stub) 원문 근거 문장"])
            for p in state["candidates"]
        ]
        status = "success" if results else "insufficient_results"
        resp = AgentResponse(agent="matching", status=status,
                             data={"results": [r.model_dump() for r in results],
                                   "question_to_user": None},
                             searched_sources=["온통청년"])
        return {"match_response": resp}

    def expand_node(state: SearchState) -> dict:
        # [stub] 진짜 버전: 수집 에이전트에 추가 출처(은평구청 등) 탐색 요청
        return {"retry_count": state.get("retry_count", 0) + 1}

    def finish_node(state: SearchState) -> dict:
        resp = state["match_response"]
        if resp.status == "success":
            results = resp.data["results"]
            policies = []
            for r in results:
                p = repo.get_policy(r["policy_id"])
                if p:
                    policies.append({
                        "policy_id": p.policy_id, "title": p.title,
                        "summary": p.summary, "apply_end": p.apply_end,
                        "source_url": p.source_url, "collected_at": p.collected_at,
                        "judgement": r["judgement"],
                        "missing_fields": p.missing_fields,
                    })
            final = {"status": "ok", "count": len(policies), "policies": policies,
                     "searched_sources": resp.searched_sources}
        elif resp.status == "need_user_input":
            final = {"status": "need_input",
                     "question": resp.data.get("question_to_user")}
        elif resp.status == "insufficient_results":
            final = {"status": "empty", "policies": [],
                     "searched_sources": resp.searched_sources}
        else:
            final = {"status": "error", "message": resp.message}
        return {"final": final}

    def route_after_match(state: SearchState) -> str:
        resp = state["match_response"]
        if (resp.status == "insufficient_results"
                and state.get("retry_count", 0) < MAX_RETRY):
            return "expand"
        return "finish"

    g = StateGraph(SearchState)
    g.add_node("load", load_node)
    g.add_node("match", match_node)
    g.add_node("expand", expand_node)
    g.add_node("finish", finish_node)
    g.add_edge(START, "load")
    g.add_edge("load", "match")
    g.add_conditional_edges("match", route_after_match,
                            {"expand": "expand", "finish": "finish"})
    g.add_edge("expand", "load")
    g.add_edge("finish", END)
    return g.compile()
