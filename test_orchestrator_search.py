
"""
CATCH UP - Orchestrator 전체 검색 테스트

테스트 흐름:
    Supabase 정책 조회
    → Collector
    → Matching Agent
    → Orchestrator 검색 결과

안전 설정:
    - 키워드 없음
    - fast 모드
    - OpenAI API 호출 없음
    - DB 저장/삭제 없음
    - 이메일 발송 없음
"""

import os
import tomllib
from pathlib import Path

from supabase import create_client

from src.agents_gayeong import policy_store
from src.agent_search_adapter import (
    preferences_to_agent_conditions,
)
from orchestrator.graphs.search_graph import run_search


def main():

    # 1. 기존 Supabase 설정 읽기
    secrets_path = Path(
        ".streamlit/secrets.toml"
    )

    with secrets_path.open("rb") as file:
        secrets = tomllib.load(file)

    settings = secrets["supabase"]

    client = create_client(
        settings["url"],
        settings["key"],
    )

    # 이 실행 프로세스에서만 Supabase 사용
    os.environ["STORE_BACKEND"] = "supabase"

    policy_store._client = client

    # 2. 테스트용 사용자 조건
    # 실제 회원 개인정보는 사용하지 않음
    test_preferences = {
        "region": "서울특별시",
        "birthdate": "2000-05-10",
        "marital": "전체",
        "income_min": None,
        "income_max": None,
        "education": "대학 졸업",
        "employment": ["미취업자"],
        "special": ["제한없음"],
        "interests": ["전체"],
    }

    conditions = (
        preferences_to_agent_conditions(
            test_preferences
        )
    )

    # 3. 검색 진행 상태 표시
    def show_progress(event):
        if isinstance(event, dict):
            message = event.get("message", "")
            if message:
                print("[진행]", message)

    # 4. Orchestrator 전체 검색 실행
    print()
    print("=== Orchestrator 검색 시작 ===")

    result = run_search(
        conditions=conditions,
        keyword="",
        mode="fast",
        on_progress=show_progress,
    )

    # 5. 결과 출력
    print()
    print("=== Orchestrator 검색 결과 ===")

    print("상태:", result.get("status"))
    print("메시지:", result.get("message"))

    data = result.get("data") or {}

    results = data.get("results") or []

    print("검색 결과 수:", len(results))
    print(
        "조회 출처:",
        data.get("searched_sources")
    )

    # 판정별 건수
    counts = {}

    for item in results:
        judgement = item.get(
            "judgement",
            "알 수 없음"
        )

        counts[judgement] = (
            counts.get(judgement, 0) + 1
        )

    print("판정별 건수:", counts)

    print()
    print("=== 검색 결과 샘플 ===")

    for item in results[:5]:
        print()
        print("정책명:", item.get("title"))
        print("판정:", item.get("judgement"))
        print(
            "신청 상태:",
            item.get("apply_status")
        )

    print()
    print("읽기 전용 전체 검색 테스트 종료")


if __name__ == "__main__":
    main()