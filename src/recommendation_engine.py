
"""
Catch-Up Letter - 청년정책 맞춤 추천 엔진

[파일 역할]
SQLite에 저장된 청년지원정책을 조회하고,
사용자의 나이, 거주 지역, 관심 분야와 비교하여
맞춤형 정책 추천 후보를 선별한다.

[주요 기능]
1. SQLite에 저장된 청년지원정책 조회
2. 사용자 나이와 정책 연령 조건 비교
3. 검증된 지역 코드 매핑을 이용한 지역 조건 검토
4. 정책 대분류·중분류 기반 관심 분야 비교
5. 추천 상태를 세 가지로 구분
   - 조건 일치
   - 추가 확인 필요
   - 조건 불일치

[관련 파일]
- src/database.py
    SQLite 정책 정보 조회

- src/region_mapping.py
    공식적으로 검증된 지역 코드 매핑을 통한 지역 검토

- data/region_code_map.json
    검증된 지역 코드와 지역명 매핑 정보

- pages/2_맞춤정책추천.py
    추천 결과를 사용자에게 보여주는 Streamlit 화면

[주의사항]
공식 지역 코드 매핑이 없는 경우 지역 조건은 미확인으로 처리한다.
추천 결과는 사용자가 입력한 조건에 대한 사전 검토이며,
실제 신청 자격을 최종 확정하는 것은 아니다.
"""

# ============================================================
# 1. 라이브러리 및 프로젝트 내부 모듈 불러오기
# ============================================================

# 정책 추천 결과를 DataFrame으로 변환하고 정렬하기 위한 라이브러리
import pandas as pd

# SQLite에 저장된 청년정책 전체 목록을 가져오는 함수
from src.database import get_policies

# 검증된 지역 코드 매핑을 이용하여 지역 조건을 비교하는 함수
from src.region_mapping import review_region


# ============================================================
# 2. 사용자 관심 분야 및 관련 키워드 정의
# ============================================================

# 사용자에게 제공할 관심 분야 목록
# 각 관심 분야와 관련된 정책 키워드를 연결한다.
CATEGORIES = {
    "일자리": ["일자리", "취업", "창업"],
    "주거": ["주거", "주택", "월세", "전세"],
    "교육·직업훈련": ["교육", "직업훈련", "미래역량강화"],
    "금융·복지·문화": ["금융", "복지", "문화"],
    "참여·기반": ["참여", "기반"],
}


# ============================================================
# 3. 연령 조건 검토
# ============================================================

def check_age(policy, age):
    """
    사용자 나이와 정책의 최소·최대 연령을 비교한다.

    Parameters
    ----------
    policy : dict
        하나의 청년지원정책 정보

    age : int
        사용자가 입력한 나이

    Returns
    -------
    str
        일치 / 불일치 / 미확인
    """

    # 정책에 등록된 최소·최대 연령 조회
    lo = policy.get("min_age")
    hi = policy.get("max_age")

    # 연령 정보가 누락된 경우 임의로 판단하지 않는다.
    if pd.isna(lo) or pd.isna(hi):
        return "미확인"

    try:
        # 연령을 정수로 변환
        lo = int(lo)
        hi = int(hi)

    except (ValueError, TypeError):
        return "미확인"

    # 유효하지 않은 연령 범위는 검토하지 않는다.
    if lo <= 0 or hi <= 0 or lo > hi:
        return "미확인"

    # 사용자의 나이가 정책 대상 연령에 포함되는 경우
    if lo <= age <= hi:
        return "일치"

    return "불일치"


# ============================================================
# 4. 지역 조건 검토
# ============================================================

def check_region(policy, region):
    """
    사용자 거주 지역과 정책 적용 지역을 비교한다.

    지역 코드 해석은 src/region_mapping.py에 위임한다.

    해당 모듈에서는 data/region_code_map.json에 등록된
    검증된 매핑 정보를 이용한다.

    공식적으로 확인하지 않은 지역 코드는
    지역명을 임의로 추측하지 않고 '미확인'으로 처리한다.

    Parameters
    ----------
    policy : dict
        하나의 청년지원정책 정보

    region : str
        사용자가 입력한 거주 지역

    Returns
    -------
    str
        일치 / 불일치 / 미확인
    """

    # 정책 데이터에서 지역 코드 원문 가져오기
    policy_region = policy.get("region")

    # 지역 코드 매핑 모듈을 통해 실제 지역 조건 검토
    return review_region(
        policy_region,
        region
    )


# ============================================================
# 5. 관심 분야 조건 검토
# ============================================================

def check_category(policy, interest):
    """
    사용자 관심 분야와 정책 대분류·중분류를 비교한다.

    정책 데이터:
    - category: 대분류
    - category_detail: 중분류

    Returns
    -------
    str
        일치 / 불일치 / 미확인
    """

    # 정책 대분류
    large = str(policy.get("category") or "").strip()

    # 정책 중분류
    middle = str(policy.get("category_detail") or "").strip()

    # 분류 정보가 모두 없는 경우
    if not large and not middle:
        return "미확인"

    # 사용자 관심 분야와 연결할 키워드 목록
    keywords = {
        **CATEGORIES,

        # 이전 UI 또는 테스트에서 사용할 수 있는 관심 분야 표현
        "취업·일자리": ["일자리", "취업", "창업"],
        "교육": ["교육", "직업훈련", "미래역량강화"],
        "문화·참여": ["문화", "참여", "예술"],
    }

    # 선택된 관심 분야에 대응하는 키워드
    target = keywords.get(interest)

    # 알 수 없는 관심 분야가 들어오면 판단하지 않는다.
    if not target:
        return "미확인"

    # 대분류와 중분류를 합쳐 검색
    combined = f"{large} {middle}"

    # 사용자 관심 키워드가 정책 분류에 포함되어 있는지 확인
    if any(word in combined for word in target):
        return "일치"

    return "불일치"


# ============================================================
# 6. 개별 정책 추천 조건 검토
# ============================================================

def review_policy(policy, region, age, interest):
    """
    청년지원정책 하나에 대해 세 가지 조건을 검토한다.

    검토 항목
    1. 연령
    2. 지역
    3. 관심 분야

    [추천 상태 기준]

    조건 불일치:
        검토 항목 중 하나라도 불일치한 경우

    조건 일치:
        모든 검토 항목이 일치한 경우

    추가 확인 필요:
        명확한 불일치는 없으나
        일부 데이터가 누락되거나 미확인인 경우
    """

    # 1. 연령 검토
    age_result = check_age(policy, age)

    # 2. 지역 검토
    region_result = check_region(policy, region)

    # 3. 관심 분야 검토
    category_result = check_category(policy, interest)

    # 전체 검토 결과를 리스트로 구성
    checks = [
        age_result,
        region_result,
        category_result,
    ]

    # 하나라도 불일치하면 조건 불일치
    if "불일치" in checks:
        status = "조건 불일치"

    # 세 가지가 모두 일치하면 조건 일치
    elif all(result == "일치" for result in checks):
        status = "조건 일치"

    # 정보 부족 등으로 판단하지 못한 경우
    else:
        status = "추가 확인 필요"

    # 기존 정책 데이터에 검토 결과 추가
    return {
        **policy,
        "연령 검토": age_result,
        "지역 검토": region_result,
        "분야 검토": category_result,
        "추천 상태": status,
    }


# ============================================================
# 7. SQLite 전체 정책에 사용자 조건 적용
# ============================================================

def recommend_policies(region, age, interest):
    """
    SQLite에 저장된 정책을 조회하고 사용자 조건을 적용한다.

    Parameters
    ----------
    region : str
        사용자가 선택한 거주 지역

    age : int
        사용자가 입력한 나이

    interest : str
        사용자가 선택한 관심 분야

    Returns
    -------
    pandas.DataFrame
        정책별 검토 결과 및 추천 상태
    """

    # SQLite에서 모든 정책 데이터 불러오기
    policies = get_policies()

    # 각 정책에 대해 개별 추천 검토 실행
    results = [
        review_policy(policy, region, age, interest)
        for policy in policies
    ]

    # 검토 결과를 DataFrame으로 변환
    df = pd.DataFrame(results)

    # 데이터가 없는 경우 빈 DataFrame 반환
    if df.empty:
        return df

    # 검토 상태에 따른 정렬 우선순위
    priority = {
        "조건 일치": 0,
        "추가 확인 필요": 1,
        "조건 불일치": 2,
    }

    # 정렬용 임시 컬럼 생성
    df["_priority"] = df["추천 상태"].map(priority)

    # 추천 상태 우선순위 및 정책명 기준 정렬
    df = df.sort_values(
        ["_priority", "policy_name"]
    ).drop(columns="_priority")

    # DataFrame의 인덱스를 초기화하여 반환
    return df.reset_index(drop=True)
