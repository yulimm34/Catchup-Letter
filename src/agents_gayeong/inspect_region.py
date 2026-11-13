"""정책 지역 코드 확인 도구 (담당: 이가영)

온통청년 캐시에 저장된 정책의 '원본 지역 코드'를 시·도별로 정리해서
어느 시·도가 전체 / 일부 / 없음인지, 일부라면 어떤 구·군이 빠졌는지 보여 준다.
에이전트 동작과는 관계없는 확인용 도구다.

실행 (프로젝트 최상위 폴더에서):
  python -X utf8 -m src.agents_gayeong.inspect_region                 # 기본 3개 정책
  python -X utf8 -m src.agents_gayeong.inspect_region 정책번호 정책번호  # 원하는 정책
"""

import sys

from src.agents_gayeong import region_names, youth_source

DEFAULT_IDS = [
    "20260928005400113610",   # 무대기술인턴십 지원
    "20260918005400113430",   # 오프라인 지역 청년지원센터 활성화
    "20260406005400112497",   # 직업계고-전문대학 교육과정 연계
]
DETAIL_URL = "https://www.youthcenter.go.kr/youthPolicy/ythPlcyTotalSearch/ythPlcyDetail/{}"


def inspect(policy):
    table = region_names.load_table()
    children, leaves_by_sido = region_names._structure()
    codes = {code[:5] for code in youth_source.split_list(policy.get("region"))}

    print(f"\n■ {policy.get('policy_name')}")
    print(f"  정책번호: {policy['policy_id']}")
    print(f"  온통청년 페이지: {DETAIL_URL.format(policy['policy_id'])}")
    print(f"  원본 지역 코드 수: {len(codes)}개")
    print(f"  변환 결과: {region_names.codes_to_names(codes)}")

    legacy = sorted(code for code in codes if code not in table)
    legacy_sidos = {region_names.MERGED_SIDO_PREFIX.get(c[:2], c[:2]) for c in legacy}

    print("  [시·도별 확인]")
    for prefix in sorted(leaves_by_sido, key=lambda p: region_names.sido_name(p) or p):
        name = region_names.sido_name(prefix) or prefix
        leaves = leaves_by_sido[prefix]
        mine = {code for code in codes if code[:2] == prefix}
        expanded = set(mine)
        for code in mine:
            expanded |= children.get(code, set())
        covered = leaves & expanded
        if prefix in legacy_sidos:
            print(f"   - {name}: 예전 코드 포함 → 시·도 전체로 간주 (현재 코드 {len(covered)}/{len(leaves)})")
        elif any(code[2:] == "000" for code in mine) or covered == leaves:
            print(f"   - {name}: 전체 ({len(leaves)}/{len(leaves)})")
        elif covered:
            missing = sorted(table[code].replace(name + " ", "") for code in leaves - covered)
            print(f"   - {name}: 일부 ({len(covered)}/{len(leaves)}) · 빠진 곳: {', '.join(missing)}")
        else:
            print(f"   - {name}: 없음 (코드 0개)")

    if legacy:
        print("  [법정동 파일에 없는 예전 코드]")
        for code in legacy:
            target = region_names.MERGED_SIDO_PREFIX.get(code[:2], code[:2])
            print(f"   - {code} → {region_names.sido_name(target) or '알 수 없음'} 로 간주")


def main(ids):
    cache = {policy["policy_id"]: policy for policy in youth_source.load_cache()}
    for policy_id in ids:
        policy = cache.get(policy_id)
        if policy is None:
            print(f"\n■ {policy_id}: 캐시에 없는 정책번호입니다.")
            continue
        inspect(policy)


if __name__ == "__main__":
    main(sys.argv[1:] or DEFAULT_IDS)