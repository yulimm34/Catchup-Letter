"""매일 밤 12시(한국 시간) 수집 갱신 실행기 (담당: 이가영 · 운영 설정: 이유림)

수집 트리거(refresh.py)를 매일 밤 12시에 실행한다. 추가 설치 없이 표준 라이브러리만 사용한다.

실행 방법 (프로젝트 최상위 폴더에서)
  1) 켜 두는 방식: 이 프로그램을 켜 두면 매일 밤 12시에 갱신
       python -X utf8 -m src.agents_gayeong.scheduler
       python -X utf8 -m src.agents_gayeong.scheduler --now     # 지금 한 번 실행한 뒤 계속 대기
  2) Windows 작업 스케줄러 방식: 밤 12시에 Windows 가 run_refresh.bat 을 실행 (--once 로 한 번만 실행 후 종료)
       python -X utf8 -m src.agents_gayeong.scheduler --once

기록
  data/refresh_log_gayeong.txt  — 실행할 때마다 한 줄씩 결과를 남김 (Git 에 올리지 않음)

실패 시
  온통청년·구청 모두 실패하면 RETRY_MINUTES 뒤에 한 번 더 시도한다.
  일부만 실패하면 다시 시도하지 않는다 (못 받은 출처는 refresh 가 어제 데이터를 유지).
"""

import os
import sys
import time
from datetime import datetime, timedelta

from src.agents_gayeong import refresh, schema

RUN_HOUR, RUN_MINUTE = 0, 0          # 매일 밤 12시 (한국 시간)
RETRY_MINUTES = 30                   # 전부 실패했을 때 다시 시도하기까지 기다리는 시간
LOG_PATH = os.path.join("data", "refresh_log_gayeong.txt")


def now_kst():
    return datetime.now(schema.KST)


def next_run(now=None, hour=RUN_HOUR, minute=RUN_MINUTE):
    """지금 이후 가장 가까운 실행 시각 (한국 시간)."""
    now = now or now_kst()
    target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return target


def write_log(line):
    folder = os.path.dirname(LOG_PATH)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(LOG_PATH, "a", encoding="utf-8") as file:
        file.write(line + "\n")
    print(line)


def run_once():
    """갱신 1회 실행. 전부 실패하면 RETRY_MINUTES 뒤 한 번 더 시도. 성공 여부를 돌려준다."""
    for attempt in (1, 2):
        started = now_kst()
        try:
            result = refresh.refresh(fetch_youth=True)
            d = result["data"]
            sources = ", ".join(f"{name} {info['count']}건{'' if info['complete'] else '(일부)'}"
                                for name, info in d["sources"].items())
            write_log(f"{started:%Y-%m-%d %H:%M} | {result['status']} | 전체 {d['saved']} · 새 {d['new']} · "
                      f"변경 {d['changed']} · 사라짐 {d['removed']} · 요약 필요 {d['needs_summary']} | {sources}")
            if result["status"] != "failed":
                return True
        except Exception as error:      # 예기치 못한 오류도 실행기를 멈추지 않음
            write_log(f"{started:%Y-%m-%d %H:%M} | error | {error}")
        if attempt == 1:
            write_log(f"  → {RETRY_MINUTES}분 뒤 다시 시도합니다.")
            time.sleep(RETRY_MINUTES * 60)
    return False


def wait_until(target):
    """목표 시각까지 기다린다. 컴퓨터가 잠자기에서 깨어나도 바로 알아채도록 최대 60초씩 나눠 기다린다."""
    while True:
        remaining = (target - now_kst()).total_seconds()
        if remaining <= 0:
            return
        time.sleep(min(remaining, 60))


def main(args):
    if "--once" in args:                 # 작업 스케줄러용: 한 번 실행하고 종료
        sys.exit(0 if run_once() else 1)
    if "--now" in args:
        run_once()
    print(f"매일 {RUN_HOUR:02d}:{RUN_MINUTE:02d} (한국 시간) 수집 갱신 대기 중 · 끄려면 Ctrl + C")
    try:
        while True:
            target = next_run()
            print(f"다음 실행: {target:%Y-%m-%d %H:%M}")
            wait_until(target)
            run_once()
    except KeyboardInterrupt:
        print("\n실행기를 종료했습니다.")


if __name__ == "__main__":
    main(sys.argv[1:])
