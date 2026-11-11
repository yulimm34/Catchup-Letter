"""수집 그래프 (하루 1회 실행): 수집 → 정제 → 요약 → 저장.

지금은 전부 stub(가짜 함수). A(이가영)·요약 담당 함수가 완성되면
각 노드 안의 호출만 진짜 함수로 바꾼다.
"""

from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from schemas import Policy, AgentResponse
from repository import PolicyRepository, sample_policies


class CollectState(TypedDict, total=False):
    raw_policies: list[Policy]
    clean_policies: list[Policy]
    responses: list[AgentResponse]      # 각 에이전트 응답 기록
    status: str


def build_collect_graph(repo: PolicyRepository):

    def collect_node(state: CollectState) -> dict:
        # [stub] 진짜 버전: A의 수집 함수 (온통청년 API 호출)
        policies = sample_policies()
        resp = AgentResponse(agent="collect", status="success",
                             searched_sources=["온통청년", "은평구청"])
        return {"raw_policies": policies,
                "responses": state.get("responses", []) + [resp]}

    def clean_node(state: CollectState) -> dict:
        # [stub] 진짜 버전: A의 정제 함수 (중복·결측·형식 검사)
        return {"clean_policies": state["raw_policies"]}

    def summary_node(state: CollectState) -> dict:
        # [stub] 진짜 버전: 요약 에이전트 (LLM, 원문 대조 검증 포함)
        for p in state["clean_policies"]:
            p.summary = f"[가짜 요약] {p.title} — 대상/혜택/기간은 원문 참고"
        return {"clean_policies": state["clean_policies"]}

    def save_node(state: CollectState) -> dict:
        repo.save_policies(state["clean_policies"])
        return {"status": "saved"}

    g = StateGraph(CollectState)
    g.add_node("collect", collect_node)
    g.add_node("clean", clean_node)
    g.add_node("summarize", summary_node)
    g.add_node("save", save_node)
    g.add_edge(START, "collect")
    g.add_edge("collect", "clean")
    g.add_edge("clean", "summarize")
    g.add_edge("summarize", "save")
    g.add_edge("save", END)
    return g.compile()
