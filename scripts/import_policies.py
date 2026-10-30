
"""
Catch-Up Letter - 온통청년 정책 데이터 수집

기능:
1. 공식 API에서 정책 목록 수집
2. 기존 정책 ID 기준 저장 및 업데이트
3. 페이지 중복 및 빈 응답 감지
4. 수집 후 자동 정규화
5. 수집 성공/실패 결과 표시

주의:
기존 DB 데이터를 삭제하지 않는다.
"""

import time

from src.database import (
    init_database,
    save_policies,
    count_policies,
)

from src.youth_api import fetch_policies
from src.normalize_policy_data import normalize_database


# 수집 설정
PAGE_SIZE = 20
MAX_PAGES = 10


def main():

    # SQLite 테이블 준비
    init_database()

    before_count = count_policies()

    print("=" * 50)
    print("Catch-Up Letter 정책 데이터 수집")
    print(f"수집 전 등록 정책: {before_count}건")
    print("=" * 50)

    total_processed = 0
    seen_ids = set()
    failed = False

    for page in range(1, MAX_PAGES + 1):

        print(f"\n[{page}/{MAX_PAGES}] API 요청")

        try:
            policies = fetch_policies(
                page=page,
                page_size=PAGE_SIZE
            )

        except Exception as exc:
            print(f"API 요청 실패: {exc}")
            failed = True
            break

        # 정책이 없으면 마지막 페이지로 간주
        if not policies:
            print("더 이상 반환된 정책이 없습니다.")
            break

        # 다른 페이지에서 이미 확인한 ID 제외
        new_policies = []

        for policy in policies:

            policy_id = policy.get("policy_id")

            if not policy_id:
                continue

            if policy_id in seen_ids:
                continue

            seen_ids.add(policy_id)
            new_policies.append(policy)

        # 페이지가 반복되는 경우
        if not new_policies:
            print("중복된 정책만 반환되어 수집을 중단합니다.")
            break

        try:
            # 기존 DB에 있으면 업데이트, 없으면 추가
            saved = save_policies(new_policies)

        except Exception as exc:
            print(f"DB 저장 실패: {exc}")
            failed = True
            break

        total_processed += saved

        print(f"이번 페이지 처리: {saved}건")
        print(f"이번 실행 누적 처리: {total_processed}건")

        # API 요청 간 짧은 간격
        time.sleep(0.3)

    # 수집한 원본 JSON을 기반으로 추가 컬럼 정규화
    try:
        normalized = normalize_database()

    except Exception as exc:
        print(f"데이터 정규화 실패: {exc}")
        failed = True
        normalized = 0

    after_count = count_policies()

    print("\n" + "=" * 50)
    print("수집 결과")
    print("=" * 50)

    print(f"수집 전 정책: {before_count}건")
    print(f"이번 실행 처리 정책: {total_processed}건")
    print(f"새로 등록된 정책 순증가: {after_count - before_count}건")
    print(f"전체 정책: {after_count}건")
    print(f"정규화 처리: {normalized}건")

    if failed:
        print("상태: 일부 작업 실패 - 오류 메시지 확인 필요")
    else:
        print("상태: 수집 작업 정상 종료")

    return not failed


if __name__ == "__main__":
    if not main():
        raise SystemExit(1)
