# 지역 코드 매핑 기능 구현

"""
Catch-Up Letter - 지역 코드 매핑

공식적으로 확인한 코드만 지역명으로 변환한다.
확인하지 않은 코드는 미확인으로 유지한다.
"""

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
MAP_PATH = BASE_DIR / "data" / "region_code_map.json"


def load_region_map():
    """검증한 지역 코드 매핑 정보를 읽는다."""

    if not MAP_PATH.exists():
        return {}

    with MAP_PATH.open("r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, dict):
        raise ValueError("지역 코드 매핑은 JSON 객체여야 합니다.")

    return data


def split_region_codes(value):
    """API 지역 코드 문자열을 개별 코드로 분리한다."""

    if not value:
        return []

    return list(dict.fromkeys(
        code.strip()
        for code in str(value).split(",")
        if code.strip()
    ))


def review_region(value, user_region):
    """
    사용자 지역과 정책 지역을 비교한다.

    반환값:
    - 일치
    - 불일치
    - 미확인
    """

    codes = split_region_codes(value)
    region_map = load_region_map()

    if not codes:
        return "미확인"

    # 매핑하지 않은 코드가 하나라도 있으면
    # 전체 정책의 적용 범위를 단정하지 않는다.
    unknown_codes = [
        code for code in codes
        if code not in region_map
    ]

    # 확인한 코드 중 사용자 지역이 포함되어 있다면 일치
    # 단, 각 매핑 값은 해당 코드가 실제로 적용되는
    # 광역 지역명을 정확히 나타내야 한다.
    known_regions = [
        region_map[code]
        for code in codes
        if code in region_map
    ]

    if user_region in known_regions:
        return "일치"

    # 미확인 코드가 있다면 불일치로 확정하지 않는다.
    if unknown_codes:
        return "미확인"

    return "불일치"
