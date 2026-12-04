
"""
CATCH UP - 사용자 조건과 Matching Agent 연결

파일:
    src/agent_search_adapter.py

역할:
    1. Supabase에 저장된 사용자 조건 변환
    2. 검색 화면의 세션 조건 변환
    3. Matching Agent 입력 형식으로 통일

주의:
    - Supabase 데이터를 수정하지 않음
    - Streamlit 세션을 직접 수정하지 않음
    - OpenAI API를 호출하지 않음
"""

from datetime import date, datetime
from typing import Any


# --------------------------------------------
# 1. 선택하지 않은 값 처리
# --------------------------------------------

EMPTY_VALUES = {
    "",
    "전체",
    "제한없음",
    "무관",
    "선택하세요",
    "선택해주세요",
}


def clean_value(value: Any):
    """
    전체, 제한없음 등은
    Agent에 전달할 때 None으로 변환.
    """

    if value is None:
        return None

    if isinstance(value, str):
        value = value.strip()

        if value in EMPTY_VALUES:
            return None

    return value


def clean_list(value: Any) -> list:
    """
    단일 문자열과 리스트를
    Agent가 사용하는 리스트 형식으로 변환.
    """

    if value is None:
        return []

    if isinstance(value, (list, tuple, set)):
        items = list(value)
    else:
        items = [value]

    result = []

    for item in items:
        cleaned = clean_value(item)

        if cleaned is not None:
            if cleaned not in result:
                result.append(cleaned)

    return result


def clean_date(value: Any):
    """
    date 또는 datetime 객체를
    YYYY-MM-DD 문자열로 변환.
    """

    if isinstance(value, datetime):
        return value.date().isoformat()

    if isinstance(value, date):
        return value.isoformat()

    value = clean_value(value)

    if value is None:
        return None

    return str(value)[:10]


def clean_income(value: Any):
    """
    소득 값을 정수 또는 None으로 변환.

    단위는 기존 웹서비스와 동일하게 만 원.
    """

    value = clean_value(value)

    if value is None:
        return None

    if isinstance(value, bool):
        raise ValueError(
            "소득은 숫자로 입력해야 합니다."
        )

    text = str(value).replace(",", "").strip()

    if not text.isdigit():
        raise ValueError(
            "소득은 0 이상의 숫자여야 합니다."
        )

    return int(text)


# --------------------------------------------
# 2. 공통 Agent 조건 생성
# --------------------------------------------

def make_agent_conditions(
    region=None,
    birthdate=None,
    marital=None,
    income_min=None,
    income_max=None,
    education=None,
    employment=None,
    special=None,
    interests=None,
    user_id=None,
    open_only=False,
    extra_info=None,
) -> dict:
    """
    CATCH UP 사용자 조건을
    Matching Agent 형식으로 변환한다.
    """

    min_income = clean_income(income_min)
    max_income = clean_income(income_max)

    if (
        min_income is not None
        and max_income is not None
        and min_income > max_income
    ):
        raise ValueError(
            "연소득 최소값이 최대값보다 클 수 없습니다."
        )

    return {
        "user_type": (
            "member" if user_id else "guest"
        ),

        "user_id": (
            str(user_id) if user_id else None
        ),

        "region": clean_value(region),

        "birth_date": clean_date(birthdate),

        "marital": clean_value(marital),

        "income_range": {
            "min": min_income,
            "max": max_income,
        },

        "education": clean_list(education),

        "employment": clean_list(employment),

        "special_target": clean_list(special),

        "categories": clean_list(interests),

        "open_only": bool(open_only),

        "extra_info": dict(extra_info or {}),
    }


# --------------------------------------------
# 3. Supabase 사용자 조건 → Agent
# --------------------------------------------

def preferences_to_agent_conditions(
    preferences: dict | None,
    user_id: str | None = None,
    open_only: bool = False,
) -> dict:
    """
    get_user_preferences() 반환값을 변환.

    이 함수는 DB 조회를 직접 실행하지 않는다.
    """

    data = preferences or {}

    return make_agent_conditions(
        user_id=user_id,
        region=data.get("region"),
        birthdate=data.get("birthdate"),
        marital=data.get("marital"),
        income_min=data.get("income_min"),
        income_max=data.get("income_max"),
        education=data.get("education"),
        employment=data.get("employment"),
        special=data.get("special"),
        interests=data.get("interests"),
        open_only=open_only,
    )


# --------------------------------------------
# 4. 검색 페이지 세션 조건 → Agent
# --------------------------------------------

def search_filters_to_agent_conditions(
    filters: dict,
    user_id: str | None = None,
    open_only: bool = False,
) -> dict:
    """
    청년정책 통합검색 페이지의
    st.session_state 조건을 변환.

    로그인 여부와 관계없이
    현재 화면에서 선택한 조건을 우선 사용한다.
    """

    return make_agent_conditions(
        user_id=user_id,

        region=filters.get(
            "policy_region"
        ),

        birthdate=filters.get(
            "policy_birthdate"
        ),

        marital=filters.get(
            "policy_marriage"
        ),

        income_min=filters.get(
            "policy_income_min_text"
        ),

        income_max=filters.get(
            "policy_income_max_text"
        ),

        education=filters.get(
            "policy_education"
        ),

        employment=filters.get(
            "policy_employment"
        ),

        special=filters.get(
            "policy_special"
        ),

        interests=filters.get(
            "policy_interest"
        ),

        open_only=open_only,
    )


# --------------------------------------------
# 5. 간단한 변환 테스트
# --------------------------------------------

if __name__ == "__main__":

    import json

    sample = {
        "region": "서울특별시",
        "birthdate": "2000-05-10",
        "marital": "전체",
        "income_min": None,
        "income_max": None,
        "education": "대학 졸업",
        "employment": ["미취업자"],
        "special": ["제한없음"],
        "interests": ["일자리"],
    }

    result = preferences_to_agent_conditions(
        sample,
        user_id="test-user",
    )

    print(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=2,
        )
    )
