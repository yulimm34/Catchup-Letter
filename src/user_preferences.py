
"""
CATCH UP - 사용자별 맞춤정책 조건 관리

Supabase 테이블:
    public.user_policy_preferences

기능:
    - 현재 로그인 사용자 확인
    - 사용자 조건 조회
    - 사용자 조건 저장 및 수정

기존 Streamlit 검색 페이지의 세션 키와
Supabase 컬럼명을 연결한다.
"""

import logging
from datetime import date, datetime

import streamlit as st

from src.supabase_client import get_supabase


logger = logging.getLogger(__name__)

TABLE_NAME = "user_policy_preferences"

# 1. 로그인 사용자 확인
def get_current_user_id():
    """현재 로그인한 Supabase 사용자 UUID."""

    if st.session_state.get("cu_logged_in") is not True:
        return None

    user_id = st.session_state.get("cu_user_id")

    if not user_id:
        return None

    supabase = get_supabase()
    session = supabase.auth.get_session()

    if session is None or session.user is None:
        return None

    if str(session.user.id) != str(user_id):
        return None

    return str(user_id)

# 2. 데이터 변환
def parse_date(value):
    """저장된 생년월일을 date 객체로 변환."""

    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    if not value:
        return None

    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def parse_int(value):
    """연소득 입력값을 정수 또는 None으로 변환."""

    if value is None or value == "":
        return None

    if isinstance(value, bool):
        raise ValueError(
            "연소득에는 숫자를 입력해야 합니다."
        )

    text = str(value).strip().replace(",", "")

    if not text:
        return None

    if not text.isdigit():
        raise ValueError(
            "연소득에는 0 이상의 숫자만 입력해 주세요."
        )

    return int(text)


def parse_list(value, default):
    """복수 선택 항목을 문자열 리스트로 변환."""

    if isinstance(value, list):
        return [
            str(item)
            for item in value
            if str(item).strip()
        ] or default.copy()

    if isinstance(value, tuple):
        return parse_list(list(value), default)

    if isinstance(value, str) and value.strip():
        return [value.strip()]

    return default.copy()

# 3. 사용자 조건 조회
def get_user_preferences():
    """
    로그인한 사용자의 조건 조회.

    반환:
        dict : 저장된 조건이 있을 때
        None : 저장된 조건이 없을 때

    조회 실패 시 예외를 발생시켜 빈 조건과 DB 오류를 구분한다.
    """

    user_id = get_current_user_id()

    if user_id is None:
        raise PermissionError(
            "로그인 후 이용할 수 있습니다."
        )

    supabase = get_supabase()

    response = (
        supabase
        .table(TABLE_NAME)
        .select("*")
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )

    rows = response.data or []

    if not rows:
        return None

    return rows[0]

# 4. 조건 저장 및 수정
def save_user_preferences(values):
    """
    사용자 조건을 Supabase에 저장한다.

    user_id가 이미 존재하면 수정하고 없으면 새로 저장한다.
    """

    user_id = get_current_user_id()

    if user_id is None:
        raise PermissionError(
            "로그인 후 조건을 저장할 수 있습니다."
        )

    income_min = parse_int(
        values.get("income_min")
    )

    income_max = parse_int(
        values.get("income_max")
    )

    if (
        income_min is not None
        and income_max is not None
        and income_min > income_max
    ):
        raise ValueError(
            "연소득 최소값은 최대값보다 클 수 없습니다."
        )

    birthdate = parse_date(
        values.get("birthdate")
    )

    data = {
        "user_id": user_id,

        "region": (
            values.get("region") or "전체"
        ),

        # 시·군·구 (예: "고양시"). 시·도 전체면 None
        "sigungu": (
            values.get("sigungu") or None
        ),

        "birthdate": (
            birthdate.isoformat()
            if birthdate else None
        ),

        "marital": (
            values.get("marital") or "전체"
        ),

        "income_min": income_min,
        "income_max": income_max,

        "education": (
            values.get("education") or "제한없음"
        ),

        "employment": parse_list(
            values.get("employment"),
            ["제한없음"],
        ),

        "special": parse_list(
            values.get("special"),
            ["제한없음"],
        ),

        "interests": parse_list(
            values.get("interests"),
            ["전체"],
        ),

        "updated_at": (
            datetime.now().astimezone().isoformat()
        ),
    }

    supabase = get_supabase()

    response = (
        supabase
        .table(TABLE_NAME)
        .upsert(
            data,
            on_conflict="user_id",
        )
        .execute()
    )

    if not response.data:
        raise RuntimeError(
            "조건 저장 결과를 확인하지 못했습니다."
        )

    logger.info(
        "사용자 맞춤정책 조건 저장 완료"
    )

    return response.data[0]

# 5. DB 조건을 검색 페이지 형식으로 변환
def preferences_to_search_filters(preferences):
    """
    Supabase에 저장된 조건을 맞춤정책 페이지의 세션 키 형식으로 변환.

    이 함수는 변환만 하며 session_state를 직접 수정하지 않는다.
    """

    if not preferences:
        return {}

    birthdate = parse_date(
        preferences.get("birthdate")
    )

    income_min = preferences.get("income_min")
    income_max = preferences.get("income_max")

    return {
        "policy_region": (
            preferences.get("region") or "전체"
        ),

        "policy_birthdate": birthdate,

        "policy_marriage": (
            preferences.get("marital") or "전체"
        ),

        "policy_income_min_text": (
            str(income_min)
            if income_min is not None else ""
        ),

        "policy_income_max_text": (
            str(income_max)
            if income_max is not None else ""
        ),

        "policy_education": (
            preferences.get("education")
            or "제한없음"
        ),

        "policy_employment": parse_list(
            preferences.get("employment"),
            ["제한없음"],
        ),

        "policy_special": parse_list(
            preferences.get("special"),
            ["제한없음"],
        ),

        "policy_interest": parse_list(
            preferences.get("interests"),
            ["전체"],
        ),
    }