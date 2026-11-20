
"""
CATCH UP - Matching Agent 빠른 검색 테스트

- 기존 Supabase 정책 데이터 조회
- 정책 10건 조건 매칭
- fast 모드 사용 (LLM 호출 없음)
- DB 수정 및 이메일 발송 없음
"""

import os
import tomllib
from pathlib import Path

from supabase import create_client

from src.agents_gayeong import policy_store
from src.agents_matching import matching_agent


def main():

    # 1. 기존 Streamlit Supabase 설정
    secrets_path = Path(".streamlit/secrets.toml")

    with secrets_path.open("rb") as file:
        secrets = tomllib.load(file)

    settings = secrets["supabase"]

    client = create_client(
        settings["url"],
        settings["key"],
    )

    # 2. 현재 테스트 프로세스에서만 Supabase 사용
    os.environ["STORE_BACKEND"] = "supabase"
    policy_store._client = client

    # 3. 기존 정책 데이터 읽기
    store = policy_store.load_store()
    policies = store.get("policies") or []

    print("전체 정책 수:", len(policies))

    if not policies:
        print("정책 데이터가 없습니다.")
        return

    # 4. 테스트용 검색 조건
    # 실제 사용자의 개인정보를 사용하지 않음
    conditions = {
        "user_type": "guest",
        "region": "서울특별시",
        "employment": ["미취업자"],
        "education": [],
        "special_target": [],
        "categories": [],
        "open_only": False,
        "extra_info": {},
    }

    # 5. 우선 정책 10건만 테스트
    test_policies = policies[:10]

    result = matching_agent.match(
        conditions=conditions,
        policies=test_policies,
        mode="fast",
        include_excluded=True,
    )

    print()
    print("=== Matching Agent 테스트 결과 ===")
    print("상태:", result.get("status"))
    print("메시지:", result.get("message"))

    data = result.get("data") or {}
    results = data.get("results") or []

    print("판정한 정책 수:", len(results))
    print("처리 건수:", data.get("counts"))

    print()
    print("=== 정책별 판정 ===")

    for item in results[:10]:
        print()
        print("정책:", item.get("title"))
        print("판정:", item.get("judgement"))
        print("신청 상태:", item.get("apply_status"))
        print("사유:", item.get("reasons"))

    print()
    print("읽기 전용 매칭 테스트 종료")


if __name__ == "__main__":
    main()
