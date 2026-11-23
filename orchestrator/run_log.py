"""오케스트레이터 실행 로그 저장기.

실행(run) 한 번 = Progress 한 개. 기록 한 줄이 생길 때마다 아래 세 곳에 남긴다.

  1) 콘솔        : 사람이 바로 읽는 한 줄 형식 (터미널 스크린샷용)
  2) 로컬 파일    : logs/orchestrator_YYYYMMDD.log (읽기용), logs/runs.jsonl (실행 단위 전체 기록)
  3) DB(Supabase): orchestrator_runs / orchestrator_logs (모니터링 화면용)

와이파이가 끊기면 DB 에도 못 쓴다. 그래서 파일에 먼저 쓰고, DB 저장은 실행이 끝날 때
한 번에 시도한다. 실패하면 '미전송'으로 남겨 두었다가 다음 실행(또는 모니터링 화면의
'동기화' 버튼)에서 다시 올린다. 로그 저장이 실패해도 서비스는 멈추지 않는다.

환경 변수
  ORCH_LOG_DIR   로컬 로그 폴더 (기본 logs)
  ORCH_LOG_DB    0 이면 DB 저장 안 함 (기본 1, SUPABASE_URL 이 없으면 자동으로 안 함)
  ORCH_LOG_ECHO  0 이면 콘솔 출력 안 함 (기본 1)
  RUN_TABLE / LOG_TABLE 이름은 아래 상수
"""

import json
import os
import threading
from pathlib import Path
from typing import Optional

RUN_TABLE = os.getenv("ORCH_RUN_TABLE", "orchestrator_runs")
LOG_TABLE = os.getenv("ORCH_LOG_TABLE", "orchestrator_logs")

_lock = threading.Lock()


def log_dir() -> Path:
    path = Path(os.getenv("ORCH_LOG_DIR", "logs"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def db_enabled() -> bool:
    if os.getenv("ORCH_LOG_DB", "1").strip() in ("0", "false", "no"):
        return False
    return bool(os.getenv("SUPABASE_URL") or _env_file_has("SUPABASE_URL"))


def _env_file_has(name: str) -> bool:
    try:
        from dotenv import dotenv_values, find_dotenv
        return bool((dotenv_values(find_dotenv(usecwd=True)) or {}).get(name))
    except Exception:
        return False


def _db():
    """에이전트와 같은 비밀 키 연결을 쓴다 (로그 테이블은 일반 사용자에게 열지 않는다)."""
    from src.agents_gayeong import policy_store
    return policy_store._db()


def format_line(graph: str, row: dict) -> str:
    """콘솔·텍스트 파일에 쓰는 한 줄. 스크린샷에서 한눈에 읽히도록 칸을 맞춘다."""
    ts = row["ts"].replace("T", " ")[:23]
    return (f"{ts} | {row['level']:<5} | {graph}#{row['run_id'][:6]} | "
            f"+{row['elapsed_ms']:>6,}ms | {row['agent']:<12} | {row['stage']:<10} | "
            f"{row['message']}")


class RunLogger:
    def __init__(self, echo: Optional[bool] = None, use_db: Optional[bool] = None):
        self.echo = (os.getenv("ORCH_LOG_ECHO", "1") != "0") if echo is None else echo
        self.use_db = db_enabled() if use_db is None else use_db

    # 실행 시작 ---------------------------------------------------
    def start_run(self, progress) -> None:
        from .common import now_kst
        meta = json.dumps(progress.meta, ensure_ascii=False, default=str)
        progress.emit("orchestrator", "run_start",
                      f"RUN START · {progress.graph} · run_id={progress.run_id} · "
                      f"store={os.getenv('STORE_BACKEND', 'supabase')} · 조건={meta}")

    # 한 줄 -------------------------------------------------------
    def write(self, progress, row: dict) -> None:
        line = format_line(progress.graph, row)
        if self.echo:
            print(line, flush=True)
        day = row["ts"][:10].replace("-", "")
        with _lock, open(log_dir() / f"orchestrator_{day}.log", "a", encoding="utf-8") as file:
            file.write(line + "\n")
            if row.get("trace"):
                for trace_line in row["trace"].rstrip().splitlines():
                    file.write(f"{'':>26}| {trace_line}\n")

    # 실행 끝 -----------------------------------------------------
    def finish_run(self, progress, final: dict, total_ms: int) -> None:
        from .common import now_kst, error_kind, FAILED
        counts = progress.counts()
        run = {
            "run_id": progress.run_id,
            "graph": progress.graph,
            "status": final.get("status", "unknown"),
            "message": (final.get("message") or "")[:500],
            "error_kind": error_kind(final) if final.get("status") == FAILED else None,
            "started_at": progress.started_at.isoformat(timespec="milliseconds"),
            "ended_at": now_kst().isoformat(timespec="milliseconds"),
            "duration_ms": total_ms,
            "step_count": len(progress.steps),
            **counts,
            "meta": progress.meta,
        }
        logs = [_db_row(row) for row in progress.steps]
        record = {"run": run, "logs": logs}
        with _lock, open(log_dir() / "runs.jsonl", "a", encoding="utf-8") as file:
            file.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")

        if self.use_db:
            ok, error = upload(record)
            if ok:
                _mark_synced([progress.run_id])
                # 이번에 연결이 됐으니, 전에 못 올린 실행도 같이 올린다
                pending = sync_pending()
                note = f" · 미전송 {pending['synced']}건도 함께 저장" if pending["synced"] else ""
                self._echo(f"[log] DB 저장 완료 (run_id={progress.run_id}){note}")
            else:
                self._echo(f"[log] DB 저장 실패 → 로컬에 보관, 다음 실행 때 다시 올림 ({error})")

    def _echo(self, text: str) -> None:
        if self.echo:
            print(text, flush=True)
        with _lock, open(log_dir() / "sync.log", "a", encoding="utf-8") as file:
            from .common import now_kst
            file.write(f"{now_kst():%Y-%m-%d %H:%M:%S} {text}\n")


def _db_row(row: dict) -> dict:
    """한 줄을 DB 컬럼 모양으로. 정해진 컬럼 밖의 값은 extra 에 모은다."""
    known = {"run_id", "seq", "ts", "elapsed_ms", "level", "agent", "stage", "message",
             "node", "duration_ms", "error_kind", "trace"}
    extra = {k: v for k, v in row.items() if k not in known}
    return {
        "run_id": row["run_id"], "seq": row["seq"], "ts": row["ts"],
        "elapsed_ms": row["elapsed_ms"], "level": row["level"], "agent": row["agent"],
        "stage": row["stage"], "message": str(row.get("message", ""))[:2000],
        "node": row.get("node"), "duration_ms": row.get("duration_ms"),
        "error_kind": row.get("error_kind"), "trace": row.get("trace"),
        "extra": json.loads(json.dumps(extra, ensure_ascii=False, default=str)),
    }


# ---------------------------------------------------------------
# DB 업로드 · 미전송분 동기화
# ---------------------------------------------------------------

def upload(record: dict) -> tuple[bool, str]:
    """실행 1건과 그 로그를 DB 에 올린다. 같은 run_id 는 덮어써서 두 번 올려도 안전하다."""
    try:
        db = _db()
        db.table(RUN_TABLE).upsert(record["run"], on_conflict="run_id").execute()
        if record["logs"]:
            db.table(LOG_TABLE).upsert(record["logs"], on_conflict="run_id,seq").execute()
        return True, ""
    except Exception as error:
        from .common import explain_error
        return False, explain_error(error)


def _synced_ids() -> set:
    path = log_dir() / "synced_runs.txt"
    if not path.exists():
        return set()
    return set(path.read_text(encoding="utf-8").split())


def _mark_synced(run_ids) -> None:
    with _lock, open(log_dir() / "synced_runs.txt", "a", encoding="utf-8") as file:
        for run_id in run_ids:
            file.write(run_id + "\n")


def load_local_runs() -> list[dict]:
    """runs.jsonl 의 실행 기록 전체 (최신이 앞)."""
    path = log_dir() / "runs.jsonl"
    if not path.exists():
        return []
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue  # 저장 도중 끊긴 줄은 건너뛴다
    synced = _synced_ids()
    for record in records:
        record["run"]["synced"] = record["run"]["run_id"] in synced
    return sorted(records, key=lambda r: r["run"]["started_at"], reverse=True)


def sync_pending() -> dict:
    """DB 에 아직 못 올린 실행을 올린다. {'synced': n, 'failed': m, 'error': 마지막 오류}"""
    result = {"synced": 0, "failed": 0, "error": ""}
    for record in reversed(load_local_runs()):        # 오래된 것부터
        if record["run"].pop("synced"):
            continue
        ok, error = upload(record)
        if ok:
            _mark_synced([record["run"]["run_id"]])
            result["synced"] += 1
        else:
            result["failed"] += 1
            result["error"] = error
            break                                       # 아직 오프라인이면 더 해 봐야 같다
    return result


# ---------------------------------------------------------------
# 모니터링 화면이 읽는 함수
# ---------------------------------------------------------------

def read_runs(limit: int = 50, source: str = "auto") -> tuple[list[dict], str]:
    """최근 실행 목록. source: auto(DB 실패 시 파일) / db / file. 반환: (목록, 실제 읽은 곳)"""
    if source in ("auto", "db") and db_enabled():
        try:
            rows = (_db().table(RUN_TABLE).select("*")
                    .order("started_at", desc=True).limit(limit).execute().data or [])
            return rows, "db"
        except Exception:
            if source == "db":
                raise
    return [r["run"] for r in load_local_runs()[:limit]], "file"


def read_logs(run_id: str, source: str = "auto") -> list[dict]:
    if source in ("auto", "db") and db_enabled():
        try:
            return (_db().table(LOG_TABLE).select("*").eq("run_id", run_id)
                    .order("seq").execute().data or [])
        except Exception:
            if source == "db":
                raise
    for record in load_local_runs():
        if record["run"]["run_id"] == run_id:
            return record["logs"]
    return []
