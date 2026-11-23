"""정책 상세의 'AI 요약' — 그래프가 필요 없는 단일 호출.

분기도 순서도 없는 한 단계라 LangGraph 로 감싸지 않는다.
화면은 이 함수만 부르면 되고, 오케스트레이터는 실패 문구만 다듬어 준다.
"""

from typing import Any

from src.agents_gayeong import summary_agent

from .common import FAILED, Progress, envelope, failure_text, safe_call


def get_detail_summary(policy_id: str, client: Any = None, force: bool = False,
                       on_progress=None) -> dict:
    p = Progress(sink=on_progress, graph="detail", meta={"policy_id": policy_id, "force": force})
    with p.node("summarize_detail") as box:
        response = safe_call(
            "summary", summary_agent.summarize_detail, progress=p,
            policy_id=policy_id, client=client, on_progress=p.hook("summary"), force=force,
        )
        box["status"] = response.get("status")
    data = {**(response.get("data") or {}), "steps": p.steps}
    if response.get("status") == FAILED:
        return p.finish(envelope("orchestrator", FAILED, data, failure_text("AI 요약", response)))
    return p.finish(envelope("orchestrator", response.get("status"), data, response.get("message", "")))
