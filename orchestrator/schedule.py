"""수집 트리거 — 매일 00:00 에 수집 그래프를 실행한다.

실행:
  python -m orchestrator.schedule            # 매일 00:00 대기하며 실행
  python -m orchestrator.schedule --once     # 지금 한 번만 실행 (시연·테스트용)
  python -m orchestrator.schedule --once --use-cache   # 온통청년 재수집 없이

'매일 0시'는 바깥에서 때를 알려 주는 일이고, 무엇을 어떤 순서로 돌릴지는
수집 그래프가 정한다. 그래서 스케줄러는 그래프를 부르기만 한다.
"""

import argparse
import sys
import time
from datetime import datetime, timedelta

from src.agents_gayeong import schema
from orchestrator.graphs.collect_graph import run_daily_collect

RUN_AT = (0, 0)  # 매일 00:00 (KST)


def show(event: dict) -> None:
    print(f"  [{event['agent']}] {event.get('message', '')}")


def run_once(use_cache: bool = False, summary_limit: int = None) -> dict:
    started = datetime.now(schema.KST)
    print(f"[{started:%Y-%m-%d %H:%M:%S}] 수집 그래프 실행")
    # 진행 문구는 실행 로그(run_log)가 시각·레벨과 함께 콘솔에 찍는다
    result = run_daily_collect(fetch_youth=not use_cache, summary_limit=summary_limit)
    print(f"  결과: {result['status']} · {result['message']}")
    return result


def seconds_until_next_run() -> float:
    now = datetime.now(schema.KST)
    nxt = now.replace(hour=RUN_AT[0], minute=RUN_AT[1], second=0, microsecond=0)
    if nxt <= now:
        nxt += timedelta(days=1)
    return (nxt - now).total_seconds()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true", help="지금 한 번만 실행")
    parser.add_argument("--use-cache", action="store_true", help="온통청년 재수집 없이 캐시 사용")
    parser.add_argument("--limit", type=int, default=None, help="요약을 앞 N건만")
    args = parser.parse_args()

    if args.once:
        result = run_once(args.use_cache, args.limit)
        return 0 if result["status"] != "failed" else 1

    print("매일 00:00 에 수집합니다. 멈추려면 Ctrl+C.")
    while True:
        wait = seconds_until_next_run()
        print(f"다음 실행까지 {wait / 3600:.1f}시간 대기")
        time.sleep(wait)
        try:
            run_once(args.use_cache, args.limit)
        except Exception as error:  # 하루 실패가 다음 날 실행을 막지 않도록
            print(f"  실행 중 오류: {error}")
        try:  # 밤사이 끊겨서 못 올린 로그가 있으면 올린다
            from orchestrator.run_log import sync_pending
            sync_pending()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
