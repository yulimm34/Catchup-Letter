# 온통청년 API가 사용하는 지역 코드 체계와 공식 지역명 간 대응 관계를 검증
"""
Catch-Up Letter - 지역 코드 진단

목적:
1. 정책별 지역 코드 분리
2. 지역 코드 접두어별 정책 수 분석
3. 지역별 대표 정책 예시 확인

주의:
지역 코드의 실제 명칭을 임의로 확정하지 않는다.
"""

from collections import defaultdict

from src.database import get_policies


def main():

    policies = get_policies()

    # 지역 접두어별 정책 ID와 정책명을 보관
    region_groups = defaultdict(dict)

    for policy in policies:

        raw = str(policy.get("region") or "")

        # 쉼표로 구분된 지역 코드 분리
        codes = {
            code.strip()
            for code in raw.split(",")
            if code.strip()
        }

        # 정책 하나가 동일 접두어에 여러 번
        # 집계되지 않도록 정책 ID를 기준으로 저장
        for prefix in {code[:2] for code in codes}:

            region_groups[prefix][
                policy["policy_id"]
            ] = policy["policy_name"]

    print(f"\n전체 정책: {len(policies)}건")

    print("\n[지역 코드 접두어별 정책 수]")

    for prefix, group in sorted(region_groups.items()):

        print(f"\n지역 코드: {prefix}")
        print(f"해당 정책: {len(group)}건")

        # 대표 정책 최대 3개 출력
        for name in list(group.values())[:3]:
            print(f"  - {name}")

    print("\n지역 코드는 공식 코드표 검증 후 매핑합니다.")


if __name__ == "__main__":
    main()