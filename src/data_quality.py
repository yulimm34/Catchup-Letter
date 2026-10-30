# 정책명, 나이, 지역, 분야, 지원 내용, 신청 기간, 출처 URL이 얼마나 잘 수집됐는지 검사

"""
Catch-Up Letter - 정책 데이터 품질 검사

주요 기능
1. SQLite 정책 데이터 조회
2. 주요 컬럼 결측률 계산
3. 연령 범위 오류 검사
4. 정책 ID 중복 여부 검사
5. 추천에 활용할 데이터의 준비 상태 분석
"""

import pandas as pd

from src.database import get_connection, init_database


# 추천 기능에 필요한 주요 데이터
REQUIRED_COLUMNS = [
    "policy_id",
    "policy_name",
    "region",
    "min_age",
    "max_age",
    "category",
    "support_content",
    "application_period_text",
    "eligibility_text",
    "source_url",
]


def load_policy_dataframe():
    """SQLite에 저장된 정책을 DataFrame으로 불러온다."""

    init_database()

    with get_connection() as conn:
        df = pd.read_sql_query(
            "SELECT * FROM policies",
            conn
        )

    return df


def check_missing_values(df):
    """각 컬럼의 결측 건수와 결측률을 계산한다."""

    results = []

    for col in REQUIRED_COLUMNS:

        # 원본 데이터가 없는 경우에도 오류 방지
        if col not in df.columns:
            continue

        # NULL 및 공백 문자열을 결측으로 취급
        values = df[col].replace(r"^\s*$", pd.NA, regex=True)

        missing_count = int(values.isna().sum())

        missing_rate = (
            missing_count / len(df) * 100
            if len(df) > 0 else 0
        )

        results.append({
            "컬럼": col,
            "전체 건수": len(df),
            "결측 건수": missing_count,
            "결측률(%)": round(missing_rate, 2)
        })

    return pd.DataFrame(results)


def check_invalid_age(df):
    """최소 연령이 최대 연령보다 큰 정책을 찾는다."""

    if df.empty:
        return df.copy()

    min_age = pd.to_numeric(df["min_age"], errors="coerce")
    max_age = pd.to_numeric(df["max_age"], errors="coerce")

    # 두 나이가 모두 존재하는 경우에만 범위를 검사한다.
    invalid_mask = (
        min_age.notna()
        & max_age.notna()
        & (min_age > max_age)
    )

    return df.loc[invalid_mask].copy()


def check_duplicate_ids(df):
    """정책 ID 중복 여부를 확인한다."""

    if df.empty:
        return df.copy()

    return df.loc[
        df["policy_id"].duplicated(keep=False)
    ].copy()


def build_quality_report():
    """전체 데이터 품질 검사 결과를 반환한다."""

    df = load_policy_dataframe()

    return {
        "total": len(df),
        "data": df,
        "missing": check_missing_values(df),
        "invalid_age": check_invalid_age(df),
        "duplicates": check_duplicate_ids(df),
    }


if __name__ == "__main__":

    report = build_quality_report()

    print("\n[Catch-Up Letter 데이터 품질 검사]")
    print(f"전체 정책: {report['total']}건")

    print("\n[컬럼별 결측 현황]")
    print(report["missing"].to_string(index=False))

    print("\n[연령 범위 오류]")
    print(f"{len(report['invalid_age'])}건")

    print("\n[정책 ID 중복]")
    print(f"{len(report['duplicates'])}건")
