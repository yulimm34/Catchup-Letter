# 현재 40건 중 어떤 조건이 추천을 제한하는지 정확히 확인

"""
Catch-Up Letter - 추천 조건별 결과 분석

서울 / 26세 / 일자리 조건에서
연령, 지역, 관심 분야별 결과를 집계한다.
"""

from src.recommendation_engine import recommend_policies


def main():
    df = recommend_policies(
        region="서울",
        age=26,
        interest="일자리"
    )

    if df.empty:
        print("등록된 정책이 없습니다.")
        return

    print(f"\n전체 정책: {len(df)}건")

    for column in [
        "연령 검토",
        "지역 검토",
        "분야 검토",
        "추천 상태"
    ]:
        print(f"\n[{column}]")
        print(df[column].value_counts().to_string())

    print("\n[분야 일치 정책 상세]")
    matched = df[df["분야 검토"] == "일치"]

    print(
        matched[
            [
                "policy_name",
                "min_age",
                "max_age",
                "region",
                "연령 검토",
                "지역 검토",
                "추천 상태",
            ]
        ].to_string(index=False)
    )


if __name__ == "__main__":
    main()
