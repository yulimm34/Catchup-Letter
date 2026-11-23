"""오케스트레이터 공통 조각: 진행 기록(=실행 로그), 응답 틀, 예외, 오류 분류.

각 에이전트는 이미 같은 응답 틀({agent, status, data, message, searched_sources})을 쓴다.
오케스트레이터는 그 status 를 보고 다음 단계를 정하고, 진행/오류를 화면에 전달한다.

[로그] Progress 한 개 = 실행(run) 한 번. 모든 기록 줄에 run_id·시각·경과 시간·레벨이 붙고,
run_log.RunLogger 가 콘솔·로컬 파일·DB(orchestrator_runs / orchestrator_logs)에 남긴다.
"""

import time
import traceback
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from functools import wraps
from typing import Any, Callable, Optional

KST = timezone(timedelta(hours=9))

# 에이전트가 돌려주는 status
SUCCESS = "success"
INSUFFICIENT = "insufficient_results"
NEED_INPUT = "need_user_input"
FAILED = "failed"

# 로그 레벨
INFO, WARN, ERROR = "INFO", "WARN", "ERROR"
_WARN_STAGES = {"retry", "expand", "skip", "net_retry", "warn"}
_ERROR_STAGES = {"failed", "error", "node_error"}


class RetryableError(Exception):
    """다시 시도하면 될 수도 있는 오류 (네트워크, 일시적 API 오류)."""


class FatalError(Exception):
    """다시 해도 소용없는 오류 (입력 자체가 잘못됨)."""


# ---------------------------------------------------------------
# 오류 분류 — 네트워크 끊김을 다른 오류와 구분한다
# ---------------------------------------------------------------

NETWORK_TYPES = {
    "ConnectError", "ConnectTimeout", "ReadTimeout", "WriteTimeout", "PoolTimeout",
    "RemoteProtocolError", "NetworkError", "TimeoutException",          # httpx (supabase)
    "ConnectionError", "ConnectTimeoutError", "NewConnectionError",
    "MaxRetryError", "ProtocolError",                                   # requests/urllib3
    "APIConnectionError", "APITimeoutError",                            # openai
    "gaierror", "timeout", "TimeoutError", "ConnectionResetError",
    "ConnectionRefusedError", "ConnectionAbortedError", "BrokenPipeError",
}
NETWORK_HINTS = (
    "connection error", "connecterror", "failed to establish", "max retries exceeded",
    "name or service not known", "nodename nor servname", "getaddrinfo",
    "temporary failure in name resolution", "network is unreachable",
    "no route to host", "timed out", "connection reset", "connection refused",
    "errno 8]", "errno 11001]", "errno -2]", "errno -3]", "errno 51]", "errno 101]",
    "remote end closed", "네트워크",
)
NETWORK_MESSAGE = ("네트워크 연결이 끊겨 서버에 접속하지 못했습니다. "
                   "와이파이·인터넷 연결을 확인한 뒤 다시 시도해 주세요.")


def _chain(error: BaseException):
    """예외가 다른 예외를 감싼 경우(raise ... from ...)까지 따라간다."""
    seen = set()
    while error is not None and id(error) not in seen:
        seen.add(id(error))
        yield error
        error = error.__cause__ or error.__context__


def classify_error(error: Any) -> str:
    """예외 또는 오류 문장을 network / auth / config / unknown 중 하나로 분류한다."""
    if isinstance(error, BaseException):
        if any(type(e).__name__ in NETWORK_TYPES for e in _chain(error)):
            return "network"
        text = " ".join(f"{type(e).__name__}: {e}" for e in _chain(error))
    else:
        text = str(error or "")
    lower = text.lower()
    if any(hint in lower for hint in NETWORK_HINTS):
        return "network"
    if "permission denied" in lower or "42501" in lower or "invalid api key" in lower \
            or "jwt" in lower or "401" in lower or "incorrect api key" in lower:
        return "auth"
    if "캐시가 없습니다" in text or "_KEY" in text or "secret_key" in lower:
        return "config"
    return "unknown"


def explain_error(error: Exception) -> str:
    """예외를 사용자가 이해할 수 있는 한 문장으로 바꾼다. 흔한 원인은 해결 방법까지 붙인다."""
    text = str(error)
    first_line = text.splitlines()[0] if text else ""
    if classify_error(error) == "network":
        return f"{NETWORK_MESSAGE} (원인: {type(error).__name__}: {first_line[:120]})"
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
    return f"{type(error).__name__}: {first_line[:200]}"


def error_kind(response: dict) -> str:
    """에이전트 응답에서 오류 종류를 꺼낸다. 에이전트가 직접 잡은 오류는 문장으로 판단한다."""
    response = response or {}
    data = response.get("data") or {}
    if data.get("error_kind"):
        return data["error_kind"]
    return classify_error(f"{response.get('message', '')} {data.get('reason', '')}")


# ---------------------------------------------------------------
# 진행 기록 = 실행 로그
# ---------------------------------------------------------------

def new_run_id() -> str:
    return uuid.uuid4().hex[:12]


def now_kst() -> datetime:
    return datetime.now(KST)


class Progress:
    """에이전트들의 on_progress 를 한곳에 모으고, 동시에 실행 로그로 남긴다.

    화면(Streamlit 등)은 sink 에 함수를 넘겨 실시간으로 받을 수 있고,
    끝난 뒤에는 steps 로 전체 기록을 확인할 수 있다.
    graph 를 주면 RunLogger 가 붙어 콘솔·파일·DB 에 저장된다. (주지 않으면 예전처럼 메모리에만)
    """

    def __init__(self, sink: Optional[Callable[[dict], None]] = None,
                 graph: Optional[str] = None, meta: Optional[dict] = None,
                 run_id: Optional[str] = None, logger: Any = None):
        self.sink = sink
        self.steps: list[dict] = []
        self.graph = graph or "orchestrator"
        self.meta = meta or {}
        self.run_id = run_id or new_run_id()
        self.started_at = now_kst()
        self._t0 = time.perf_counter()
        self._seq = 0
        self.finished = False
        self.logger = logger
        if self.logger is None and graph:
            from .run_log import RunLogger
            self.logger = RunLogger()
        if self.logger:
            self.logger.start_run(self)

    # 기록 한 줄 ---------------------------------------------------
    def emit(self, agent: str, stage: str, message: str, level: Optional[str] = None,
             **extra) -> dict:
        self._seq += 1
        if level is None:
            level = ERROR if stage in _ERROR_STAGES else WARN if stage in _WARN_STAGES else INFO
        row = {
            "run_id": self.run_id,
            "seq": self._seq,
            "ts": now_kst().isoformat(timespec="milliseconds"),
            "elapsed_ms": int((time.perf_counter() - self._t0) * 1000),
            "level": level,
            "agent": agent,
            "stage": stage,
            "message": message,
            **extra,
        }
        self.steps.append(row)
        if self.logger:
            try:
                self.logger.write(self, row)
            except Exception:
                pass  # 로그 저장 실패가 서비스를 멈추지 않도록
        if self.sink:
            try:
                self.sink(row)
            except Exception:
                pass  # 화면 쪽 오류가 에이전트를 멈추지 않도록
        return row

    def hook(self, agent: str) -> Callable[[dict], None]:
        """에이전트에 넘길 on_progress 함수를 만든다."""
        def on_progress(event: dict) -> None:
            event = dict(event or {})
            stage = event.pop("stage", "progress")
            message = event.pop("message", "")
            level = event.pop("level", None)
            self.emit(agent, stage, message, level=level, **event)
        return on_progress

    def note(self, agent: str, stage: str, message: str, level: Optional[str] = None,
             **extra) -> None:
        """오케스트레이터 자신의 판단도 같은 기록에 남긴다."""
        self.emit(agent, stage, message, level=level, **extra)

    # 노드 시작·끝 ------------------------------------------------
    @contextmanager
    def node(self, name: str):
        """그래프 노드 하나의 시작·끝·소요 시간을 남긴다."""
        t = time.perf_counter()
        self.emit("orchestrator", "node_start", f"[{name}] 시작", node=name)
        box: dict = {}
        try:
            yield box
        except Exception as error:
            self.emit("orchestrator", "node_error", f"[{name}] 예외: {explain_error(error)}",
                      node=name, duration_ms=int((time.perf_counter() - t) * 1000),
                      error_kind=classify_error(error), trace=_short_trace())
            raise
        ms = int((time.perf_counter() - t) * 1000)
        status = box.get("status")
        level = ERROR if status == FAILED else WARN if status in (INSUFFICIENT, NEED_INPUT) else INFO
        summary = f" · {box['summary']}" if box.get("summary") else ""
        self.emit("orchestrator", "node_end",
                  f"[{name}] 끝 · {ms:,}ms" + (f" · status={status}" if status else "") + summary,
                  level=level, node=name, duration_ms=ms, status=status)

    # 실행 끝 -----------------------------------------------------
    def finish(self, final: dict) -> dict:
        """실행 한 번을 마무리하고 DB 에 올린다. final 응답에 run_id 를 붙여 돌려준다."""
        if self.finished:
            return final
        self.finished = True
        final = final or {}
        status = final.get("status", "unknown")
        total = int((time.perf_counter() - self._t0) * 1000)
        level = ERROR if status == FAILED else WARN if status in (INSUFFICIENT, NEED_INPUT) else INFO
        self.emit("orchestrator", "run_end",
                  f"RUN END · {self.graph} · status={status} · 총 {total:,}ms · {final.get('message', '')}",
                  level=level, status=status, duration_ms=total)
        if self.logger:
            try:
                self.logger.finish_run(self, final, total)
            except Exception:
                pass
        if isinstance(final.get("data"), dict):
            final["data"]["run_id"] = self.run_id
        return final

    def counts(self) -> dict:
        return {
            "error_count": sum(1 for s in self.steps if s["level"] == ERROR),
            "warn_count": sum(1 for s in self.steps if s["level"] == WARN),
        }


def _short_trace(limit: int = 1500) -> str:
    """디버깅용 traceback. 라이브러리 내부는 빼고 우리 코드가 거친 줄 + 마지막 예외만 남긴다."""
    import sys
    error = sys.exc_info()[1]
    if error is None:
        return ""
    lines = []
    for e in reversed(list(_chain(error))):          # 가장 안쪽(원인) 예외부터
        frames = traceback.extract_tb(e.__traceback__)
        ours = [f for f in frames if "site-packages" not in f.filename
                and "dist-packages" not in f.filename and "/lib/python" not in f.filename]
        if frames and frames[-1] not in ours:
            ours.append(frames[-1])                  # 실제로 터진 라이브러리 위치 한 줄
        for f in ours:
            lines.append(f'File "{f.filename}", line {f.lineno}, in {f.name}: {(f.line or "").strip()}')
        lines.append(f"{type(e).__name__}: {e}")
    text = "\n".join(lines)
    return text if len(text) <= limit else "...\n" + text[-limit:]


def response_status(result: dict) -> tuple[Optional[str], str]:
    """노드 반환값 안의 *_response 에서 status 와 한 줄 요약을 꺼낸다."""
    for key, value in (result or {}).items():
        if key.endswith("_response") and isinstance(value, dict):
            data = value.get("data") or {}
            parts = []
            if isinstance(data.get("policies"), list):
                parts.append(f"정책 {len(data['policies'])}건")
            if isinstance(data.get("results"), list):
                parts.append(f"판정 {len(data['results'])}건")
            if value.get("status") == FAILED:
                parts.append(f"오류종류={error_kind(value)}")
            return value.get("status"), " · ".join(parts)
    return None, ""


def logged_node(name: str, get_progress: Callable[..., "Progress"]):
    """그래프 노드 함수를 감싸 시작·끝·소요 시간·status 를 자동으로 남긴다."""
    def deco(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            p = get_progress(*args, **kwargs)
            with p.node(name) as box:
                result = fn(*args, **kwargs)
                box["status"], box["summary"] = response_status(result)
            return result
        return wrapper
    return deco


# ---------------------------------------------------------------
# 응답 틀·실패 문장
# ---------------------------------------------------------------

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
    네트워크 끊김이면 원인 문장 대신 '연결을 확인하라'는 안내를 앞에 둔다.
    """
    response = response or {}
    data = response.get("data") or {}
    message = (response.get("message") or "").strip()
    detail = (data.get("reason") or data.get("message") or "").strip()

    if detail and detail not in message:
        reason = f"{message} ({detail})" if message else detail
    else:
        reason = message or detail or "알 수 없는 오류"
    if error_kind(response) == "network" and NETWORK_MESSAGE not in reason:
        reason = f"{NETWORK_MESSAGE} (원인: {reason[:150]})"
    return f"{step} 단계에서 문제가 생겼습니다: {reason}"


def safe_call(agent: str, fn: Callable, progress: Optional["Progress"] = None, **kwargs) -> dict:
    """에이전트를 부르되, 예외가 나도 그래프가 멈추지 않게 failed 응답으로 바꾼다.

    에이전트가 status 를 돌려주지 않고 예외를 던지는 경우가 있다(DB 권한, 네트워크 등).
    그대로 두면 그래프 전체가 멈추고 사용자는 이유를 모른다.
    예외의 종류(error_kind)와 traceback 을 로그에 남겨 나중에 추적할 수 있게 한다.
    """
    try:
        response = fn(**kwargs)
    except Exception as error:
        reason = explain_error(error)
        kind = classify_error(error)
        if progress:
            progress.note("orchestrator", "error", f"{agent} 에이전트에서 오류: {reason}",
                          level=ERROR, error_kind=kind, error_type=type(error).__name__,
                          trace=_short_trace())
        return envelope(agent, FAILED,
                        {"reason": reason, "error_type": type(error).__name__, "error_kind": kind},
                        reason)
    # 에이전트가 스스로 잡아 failed 로 돌려준 오류도 종류를 붙여 둔다
    if isinstance(response, dict) and response.get("status") == FAILED:
        if not isinstance(response.get("data"), dict):
            response["data"] = {}
        kind = error_kind(response)
        response["data"].setdefault("error_kind", kind)
        if progress:
            progress.note("orchestrator", "error",
                          f"{agent} 에이전트가 실패를 보고: {(response.get('message') or '')[:200]}",
                          level=ERROR, error_kind=kind)
    return response
