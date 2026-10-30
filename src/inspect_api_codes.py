
"""
Catch-Up Letter - 공식 API 코드 분석

목적:
1. 신청 기간 구분 코드별 정책 수 확인
2. 신청 기간 원문과 구분 코드의 관계 확인
3. 지역 코드별 정책 수 확인
4. 정책 대분류와 중분류 확인

API 키나 개인정보는 출력하지 않는다.
"""

import json
from collections import Counter, defaultdict

from src.database import get_connection


def clean(value):
    """None 또는 공백을 보기 편하게 변환한다."""
    if value is None:
        return "(없음)"

    text = str(value).strip()
    return text if text else "(없음)"


def main():
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT raw_json FROM policy_raw_data"
        ).fetchall()

    if not rows:
        print("저장된 API 원본 데이터가 없습니다.")
        return

    policies = [
        json.loads(raw_json)
        for (raw_json,) in rows
    ]

    print("=" * 50)
    print(f"분석 대상 정책: {len(policies)}건")
    print("=" * 50)

    # 1. 신청 기간 구분 코드 분석
    print("\n[1. 신청 기간 구분 코드]")

    period_counts = Counter(
        clean(item.get("aplyPrdSeCd"))
        for item in policies
    )

    for code, count in period_counts.most_common():
        print(f"코드 {code}: {count}건")

    # 2. 코드별 신청 기간 원문 예시
    print("\n[2. 신청 기간 코드별 원문 예시]")

    examples = defaultdict(list)

    for item in policies:
        code = clean(item.get("aplyPrdSeCd"))

        if len(examples[code]) < 3:
            examples[code].append((
                clean(item.get("plcyNm")),
                clean(item.get("aplyYmd")),
            ))

    for code, items in examples.items():
        print(f"\n코드: {code}")

        for name, period in items:
            print(f"  정책명: {name}")
            print(f"  신청 기간: {period}")

    # 3. 지역 코드 분석
    print("\n[3. 지역 코드별 정책 수]")

    region_counts = Counter()

    for item in policies:
        raw_region = clean(item.get("zipCd"))

        if raw_region == "(없음)":
            continue

        # 쉼표로 연결된 복수 지역 코드를 분리
        codes = {
            code.strip()
            for code in raw_region.split(",")
            if code.strip()
        }

        for code in codes:
            region_counts[code] += 1

    for code, count in region_counts.most_common(30):
        print(f"{code}: {count}건")

    # 4. 정책 대분류
    print("\n[4. 정책 대분류]")

    large_counts = Counter(
        clean(item.get("lclsfNm"))
        for item in policies
    )

    for category, count in large_counts.most_common():
        print(f"{category}: {count}건")

    # 5. 정책 중분류
    print("\n[5. 정책 중분류]")

    middle_counts = Counter(
        clean(item.get("mclsfNm"))
        for item in policies
    )

    for category, count in middle_counts.most_common():
        print(f"{category}: {count}건")

    print("\n분석 완료")


if __name__ == "__main__":
    main()
