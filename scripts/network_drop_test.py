"""네트워크 끊김 모니터링 테스트 — 보고서 스크린샷용.

같은 검색을 세 번 돌리며 로그가 어떻게 남는지 본다.

  1) 정상      : 연결된 상태로 검색
  2) 끊김      : 실행이 시작된 '도중에' 와이파이를 끈다 → 수집 실패 → 2초 뒤 재시도 → 실패 안내
                 DB 에도 못 쓰므로 로그는 logs/ 에만 남고 '미전송'으로 표시된다
  3) 복구      : 와이파이를 다시 켜고 검색 → 성공, 2)에서 못 올린 로그까지 DB 에 동기화

실행 (프로젝트 루트에서):
  python -X utf8 scripts/network_drop_test.py              # 실제로 와이파이를 끄고 켜며 진행
  python -X utf8 scripts/network_drop_test.py --simulate   # 코드로 네트워크를 막아 흉내 (재현용)
  python -X utf8 scripts/network_drop_test.py --keyword 자격증   # LLM 수집 경로로 시험 (OpenAI 비용 발생)

주의: 키워드 없는 검색은 Supabase 에서 정책을 읽을 때 네트워크를 쓴다.
     STORE_BACKEND=file 이면 키워드 없는 검색은 네트워크를 쓰지 않아 끊겨도 실패하지 않는다.
"""

import argparse
import os
import socket
import sys
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from dotenv import load_dotenv  # noqa: E402

load_dotenv()

from orchestrator.graphs.search_graph import run_search  # noqa: E402
from orchestrator import run_log  # noqa: E402

GUEST = {"user_type": "guest", "region": "서울특별시 은평구", "employment": ["미취업자"]}
LINE = "=" * 100

# ---------------------------------------------------------------
# --simulate: 와이파이를 끈 것처럼 소켓 연결을 막는다
# ---------------------------------------------------------------
_real_getaddrinfo = socket.getaddrinfo
_real_connect = socket.socket.connect
_offline = {"on": False}


def _fake_getaddrinfo(*args, **kwargs):
    if _offline["on"]:
        raise socket.gaierror(8, "nodename nor servname provided, or not known (simulated wifi off)")
    return _real_getaddrinfo(*args, **kwargs)


def _fake_connect(self, *args, **kwargs):
    if _offline["on"]:
        raise OSError(51, "Network is unreachable (simulated wifi off)")
    return _real_connect(self, *args, **kwargs)


def install_simulator():
    socket.getaddrinfo = _fake_getaddrinfo
    socket.socket.connect = _fake_connect


@contextmanager
def offline(simulate: bool):
    _offline["on"] = simulate
    try:
        yield
    finally:
        _offline["on"] = False


def reset_db_connection():
    """끊긴 동안 만들어진 연결을 버리고 다시 연결하게 한다."""
    from src.agents_gayeong import policy_store
    policy_store._agent_client = None


# ---------------------------------------------------------------

def run(title: str, keyword: str, pause_hook=None):
    print()
    print(LINE)
    print(title)
    print(LINE)
    result = run_search(GUEST, keyword=keyword, mode="fast", on_progress=pause_hook)
    print(f"→ 화면에 보이는 결과: status={result['status']}")
    print(f"→ 화면에 보이는 문구: {result['message']}")
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--simulate", action="store_true", help="와이파이를 끄는 대신 코드로 네트워크 차단")
    parser.add_argument("--keyword", default="", help="키워드 (넣으면 LLM 수집 경로)")
    args = parser.parse_args()

    backend = os.getenv("STORE_BACKEND", "supabase")
    if backend == "file" and not args.keyword:
        print("STORE_BACKEND=file 이고 키워드가 없으면 네트워크를 쓰지 않습니다. "
              "--keyword 를 넣거나 STORE_BACKEND=supabase 로 실행하세요.")
        return 1
    if args.simulate:
        install_simulator()
    os.environ.setdefault("ORCH_NET_BACKOFF", "2")

    results = []

    # 1) 정상
    results.append(("정상", run("[1/3] 정상 — 연결된 상태로 검색", args.keyword)))

    # 2) 실행 도중 끊김: collect 노드가 시작되는 순간 멈춰서 와이파이를 끄게 한다
    state = {"paused": False}

    def pause_at_collect(row):
        if state["paused"] or row.get("stage") != "node_start" or row.get("node") != "collect":
            return
        state["paused"] = True
        if args.simulate:
            _offline["on"] = True
            print("   ⚡ [시뮬레이션] 지금 와이파이가 끊겼습니다 (소켓 연결 차단)")
        else:
            input("\n   ⚡ 실행이 시작됐습니다. 지금 와이파이를 끄고 Enter 를 누르세요... ")
        reset_db_connection()

    with offline(False):
        results.append(("끊김", run("[2/3] 끊김 — 실행 도중 와이파이 OFF", args.keyword, pause_at_collect)))
    _offline["on"] = False

    # 3) 복구
    if not args.simulate:
        input("\n   🔌 이제 와이파이를 다시 켜고 Enter 를 누르세요... ")
    else:
        print("\n   🔌 [시뮬레이션] 연결을 다시 엽니다")
    reset_db_connection()
    results.append(("복구", run("[3/3] 복구 — 다시 연결된 상태로 검색", args.keyword)))

    # 요약
    print()
    print(LINE)
    print("요약")
    print(LINE)
    for name, result in results:
        data = result.get("data") or {}
        print(f"  {name:<4} run_id={data.get('run_id', '-'):<12} status={result['status']:<22} "
              f"{result['message'][:70]}")
    pending = [r["run"]["run_id"] for r in run_log.load_local_runs() if not r["run"]["synced"]]
    print(f"\n  로컬 로그: {run_log.log_dir().resolve()}")
    print(f"  DB 미전송 실행: {len(pending)}건 {pending[:5]}")
    print("  모니터링 화면: streamlit run app.py → /모니터링")
    return 0


if __name__ == "__main__":
    sys.exit(main())
