"""오케스트레이터 공통 조각: 진행 기록, 응답 틀, 예외.

각 에이전트는 이미 같은 응답 틀({agent, status, data, message, searched_sources})을 쓴다.
오케스트레이터는 그 status 를 보고 다음 단계를 정하고, 진행/오류를 화면에 전달한다.
"""

from typing import Any, Callable, Optional

# 에이전트가 돌려주는 status
SUCCESS = "success"
INSUFFICIENT = "insufficient_results"
NEED_INPUT = "need_user_input"
FAILED = "failed"


class RetryableError(Exception):
    """다시 시도하면 될 수도 있는 오류 (네트워크, 일시적 API 오류)."""


class FatalError(Exception):
    """다시 해도 소용없는 오류 (입력 자체가 잘못됨)."""


class Progress:
    """에이전트들의 on_progress 를 한곳에 모아 둔다.

    화면(Streamlit 등)은 sink 에 함수를 넘겨 실시간으로 받을 수 있고,
    끝난 뒤에는 steps 로 전체 기록을 확인할 수 있다.
    """

    def __init__(self, sink: Optional[Callable[[dict], None]] = None):
        self.sink = sink
        self.steps: list[dict] = []

    def hook(self, agent: str) -> Callable[[dict], None]:
        """에이전트에 넘길 on_progress 함수를 만든다."""
        def on_progress(event: dict) -> None:
            row = {"agent": agent, **event}
            self.steps.append(row)
            if self.sink:
                try:
                    self.sink(row)
                except Exception:
                    pass  # 화면 쪽 오류가 에이전트를 멈추지 않도록
        return on_progress

    def note(self, agent: str, stage: str, message: str) -> None:
        """오케스트레이터 자신의 판단도 같은 기록에 남긴다."""
        self.hook(agent)({"stage": stage, "message": message})


def envelope(agent: str, status: str, data: Any, message: str,
             searched_sources: Optional[list] = None) -> dict:
    """오케스트레이터가 직접 만드는 응답도 에이전트와 같은 틀을 쓴다."""
    return {
        "agent": agent,
        "status": status,
        "data": data if data is not None else {},
        "message": message,
        "searched_sources": list(searched_sources or []),
    }


def failure_text(step: str, response: dict) -> str:
    """사용자에게 보여줄 오류 문장. 어느 단계에서 무엇이 잘못됐는지 알린다.

    에이전트마다 자세한 사유를 두는 자리가 다르다(message / data.reason / data.message).
    오케스트레이터는 가장 구체적인 것을 찾아 끝까지 전달한다.
    """
    response = response or {}
    data = response.get("data") or {}
    message = (response.get("message") or "").strip()
    detail = (data.get("reason") or data.get("message") or "").strip()

    if detail and detail not in message:
        reason = f"{message} ({detail})" if message else detail
    else:
        reason = message or detail or "알 수 없는 오류"
    return f"{step} 단계에서 문제가 생겼습니다: {reason}"
