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


def explain_error(error: Exception) -> str:
    """예외를 사용자가 이해할 수 있는 한 문장으로 바꾼다. 흔한 원인은 해결 방법까지 붙인다."""
    text = str(error)
    if "permission denied" in text or "42501" in text:
        return ("Supabase 쓰기 권한이 없습니다. .env 의 SUPABASE_SECRET_KEY 에 "
                "공개용(anon) 키가 아니라 비밀(secret/service_role) 키를 넣어야 합니다.")
    if "Invalid API key" in text or "JWT" in text:
        return "Supabase 키가 잘못됐습니다. .env 의 SUPABASE_URL 과 키를 확인하세요."
    if "캐시가 없습니다" in text:
        return text
    if "500 Server Error" in text and "youthcenter" in text:
        return "온통청년 API 가 500 오류를 냈습니다. .env 의 YOUTH_POLICY_API_KEY 를 확인하세요."
    if "OPENAI" in text.upper() and ("key" in text.lower() or "auth" in text.lower()):
        return "OpenAI 키 오류입니다. .env 의 OPENAI_API_KEY 를 확인하세요."
    first_line = text.splitlines()[0] if text else ""
    return f"{type(error).__name__}: {first_line[:200]}"


def safe_call(agent: str, fn: Callable, progress: Optional["Progress"] = None, **kwargs) -> dict:
    """에이전트를 부르되, 예외가 나도 그래프가 멈추지 않게 failed 응답으로 바꾼다.

    에이전트가 status 를 돌려주지 않고 예외를 던지는 경우가 있다(DB 권한, 네트워크 등).
    그대로 두면 그래프 전체가 멈추고 사용자는 이유를 모른다.
    """
    try:
        return fn(**kwargs)
    except Exception as error:
        reason = explain_error(error)
        if progress:
            progress.note("orchestrator", "error", f"{agent} 에이전트에서 오류: {reason}")
        return envelope(agent, FAILED, {"reason": reason, "error_type": type(error).__name__},
                        reason)
