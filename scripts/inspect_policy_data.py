# 추천 엔진을 수정하기 전에 DB에 저장된 region, category 값이 어떤 형태인지 확인하려고 만든 진단 파일
"""
Catch-Up Letter - 실제 정책 데이터 분석

목적:
1. 지역 코드의 실제 저장 형태 확인
2. 정책 분야의 실제 분류값 확인
3. 연령 데이터 누락 현황 확인
4. 향후 추천 엔진 개선 기준 마련

API 키나 사용자 개인정보는 출력하지 않는다.
"""

import pandas as pd

from src.database import get_connection, init_database


def main():
    init_database()

    with get_connection() as conn:
        df = pd.read_sql_query("""
            SELECT
                policy_id,
                policy_name,
                region,
                min_age,
                max_age,
                category,
                application_period_text
            FROM policies
        """, conn)

    print("\n========== 정책 데이터 현황 ==========")
    print(f"전체 정책: {len(df)}건")

    if df.empty:
        print("분석할 정책이 없습니다.")
        return

    print("\n[1. 지역 코드별 정책 수]")
    print(
        df["region"]
        .fillna("(NULL)")
        .value_counts()
        .head(30)
        .to_string()
    )

    print("\n[2. 관심 분야별 정책 수]")
    print(
        df["category"]
        .fillna("(NULL)")
        .value_counts()
        .to_string()
    )

    print("\n[3. 연령 정보]")
    print(
        "최소 연령 누락:",
        int(df["min_age"].isna().sum()),
        "건"
    )
    print(
        "최대 연령 누락:",
        int(df["max_age"].isna().sum()),
        "건"
    )

    print("\n[4. 정책 데이터 예시 - 최대 10건]")
    print(
        df[
            [
                "policy_name",
                "region",
                "category",
                "min_age",
                "max_age"
            ]
        ]
        .head(10)
        .to_string(index=False)
    )

    print("\n[5. 신청 기간 누락]")
    print(
        df["application_period_text"]
        .isna()
        .sum(),
        "건"
    )


if __name__ == "__main__":
    main()
