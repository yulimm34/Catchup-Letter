"""소식지 그래프 — 초안 생성 → 사람 승인 대기 → 발송.

기획서대로 외부 발송은 반드시 사람 승인 뒤에만 한다.
LangGraph 의 interrupt 로 승인 지점에서 그래프를 멈추고, 승인(또는 거부)을 받으면 이어서 돈다.

사용법:
    paused = start_newsletter(user, scraps, policies, thread_id="user-01")
    result = approve_newsletter(approved=True, approver="김서영", thread_id="user-01")

진행 기록(Progress)은 상태가 아니라 config 로 넘긴다. 승인 대기 중에는 상태가
저장되는데, Progress 는 저장할 수 있는 값이 아니기 때문이다.
"""

from typing import Any, Optional, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt

from src.agents_mail import mail_agent

from ..common import SUCCESS, FAILED, Progress, envelope, failure_text, logged_node


class MailState(TypedDict, total=False):
    user: dict                 # 수신자 (user_id, email, 조건)
    scraps: list               # 스크랩한 정책 id
    policies: list             # 저장된 정책 리스트
    settings: dict             # 수신 설정
    render: bool               # 소식지 PNG 생성 여부 (playwright 필요)
    base_date: Optional[str]
    client: Any
    mock: Any
    draft_response: dict
    approval: dict             # {"approved": bool, "approver": str}
    final: dict


def _progress(config) -> Progress:
    return ((config or {}).get("configurable") or {}).get("progress") or Progress()


def _p(state, config=None, *_, **kwargs) -> Progress:
    return _progress(config if config is not None else kwargs.get("config"))


@logged_node("draft", _p)
def draft_node(state: MailState, config=None) -> dict:
    p = _progress(config)
    p.note("orchestrator", "drafting", "소식지에 넣을 정책을 고르고 초안을 만드는 중입니다.")
    response = mail_agent.run_mail_agent(
        user=state.get("user") or {},
        scraps=state.get("scraps") or [],
        policies=state.get("policies") or [],
        settings=state.get("settings"),
        base_date=state.get("base_date"),
        client=state.get("client"),
        mock=state.get("mock"),
        render=state.get("render", True),
    )
    return {"draft_response": response}


def approval_node(state: MailState, config=None) -> dict:
    """사람 승인 지점. 여기서 그래프가 멈춘다."""
    p = _progress(config)
    data = (state.get("draft_response") or {}).get("data") or {}
    p.note("orchestrator", "waiting", "발송 승인을 기다리는 중입니다.")
    answer = interrupt({
        "need": "approval",
        "subject": (data.get("draft") or {}).get("subject"),
        "to": (data.get("draft") or {}).get("to"),
        "policy_ids": (data.get("draft") or {}).get("policy_ids"),
        "reason": data.get("reason"),
    })
    return {"approval": answer or {}}


@logged_node("send", _p)
def send_node(state: MailState, config=None) -> dict:
    p = _progress(config)
    approval = state.get("approval") or {}
    approved = approval.get("approved") is True
    p.note("orchestrator", "sending",
           "승인됐습니다. 발송합니다." if approved else "승인되지 않아 발송하지 않습니다.")
    response = mail_agent.approve_and_send(
        state.get("draft_response") or {},
        approved=approved,
        approver=approval.get("approver", ""),
    )
    return {"final": _wrap(response, p, "발송")}


@logged_node("skip", _p)
def skip_node(state: MailState, config=None) -> dict:
    """보낼 것이 없거나 초안 생성이 실패한 경우 — 승인 단계로 가지 않는다."""
    p = _progress(config)
    response = state.get("draft_response") or {}
    data = response.get("data") or {}
    if response.get("status") == FAILED:
        p.note("orchestrator", "failed", "소식지 초안을 만들지 못했습니다.")
        return {"final": envelope("orchestrator", FAILED, {**data, "steps": p.steps},
                                  failure_text("소식지 초안", response))}
    p.note("orchestrator", "skip", data.get("reason") or "보낼 정책이 없습니다.")
    return {"final": envelope("orchestrator", SUCCESS, {**data, "steps": p.steps},
                              data.get("reason") or "이번 회차는 보내지 않습니다.")}


def _wrap(response: dict, p: Progress, step: str) -> dict:
    data = {**(response.get("data") or {}), "steps": p.steps}
    if response.get("status") == FAILED:
        return envelope("orchestrator", FAILED, data, failure_text(step, response))
    return envelope("orchestrator", SUCCESS, data, response.get("message", ""))


def route_after_draft(state: MailState) -> str:
    response = state.get("draft_response") or {}
    data = response.get("data") or {}
    if response.get("status") == FAILED or data.get("decision") != "send" or not data.get("draft"):
        return "skip"
    return "approval"


def build_mail_graph(checkpointer=None):
    g = StateGraph(MailState)
    g.add_node("draft", draft_node)
    g.add_node("approval", approval_node)
    g.add_node("send", send_node)
    g.add_node("skip", skip_node)
    g.add_edge(START, "draft")
    g.add_conditional_edges("draft", route_after_draft, {"approval": "approval", "skip": "skip"})
    g.add_edge("approval", "send")
    g.add_edge("send", END)
    g.add_edge("skip", END)
    return g.compile(checkpointer=checkpointer or MemorySaver())


def start_newsletter(user: dict, scraps: list, policies: list, settings: dict = None,
                     thread_id: str = "default", base_date: str = None,
                     client: Any = None, mock: Any = None, on_progress=None,
                     graph=None, render: bool = True) -> dict:
    """초안을 만들고 승인 대기 상태로 멈춘다.

    반환: {"status": "waiting"|..., "ask": 승인 화면에 보여줄 내용, "final": 보낼 것이 없을 때}
    """
    graph = graph or build_mail_graph()
    progress = Progress(sink=on_progress, graph="mail.start",
                        meta={"thread_id": thread_id, "scraps": len(scraps or []), "render": render})
    config = {"configurable": {"thread_id": thread_id, "progress": progress}}
    paused = graph.invoke({
        "user": user, "scraps": scraps, "policies": policies,
        "settings": settings, "base_date": base_date, "client": client, "mock": mock,
        "render": render,
    }, config)
    pending = paused.get("__interrupt__")
    if pending:
        progress.finish(envelope("orchestrator", "waiting", {}, "발송 승인 대기"))
        return {"status": "waiting", "ask": pending[0].value, "graph": graph,
                "run_id": progress.run_id}
    final = progress.finish(paused.get("final") or {})
    return {"status": "done", "final": final, "graph": graph, "run_id": progress.run_id}


def approve_newsletter(approved: bool, approver: str, thread_id: str = "default",
                       graph=None, on_progress=None) -> dict:
    """승인(또는 거부)을 받아 멈춘 지점부터 이어서 돈다."""
    from langgraph.types import Command

    graph = graph or build_mail_graph()
    progress = Progress(sink=on_progress, graph="mail.approve",
                        meta={"thread_id": thread_id, "approved": approved, "approver": approver})
    config = {"configurable": {"thread_id": thread_id, "progress": progress}}
    result = graph.invoke(Command(resume={"approved": approved, "approver": approver}), config)
    return progress.finish(result["final"])
