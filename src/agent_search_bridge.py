"""
CATCH UP - Orchestrator 검색 연결 모듈

- 기존 검색 조건을 Agent 형식으로 변환
- Supabase policies 읽기
- Orchestrator fast 검색 실행
- 정책 매칭 결과 반환
"""

from supabase import create_client

from src.agent_search_adapter import make_agent_conditions
from src.agents_gayeong import policy_store
from orchestrator.graphs.search_graph import run_search


REGION_NAMES = {
    "서울": "서울특별시",
    "경기": "경기도",
    "인천": "인천광역시",
    "부산": "부산광역시",
    "대구": "대구광역시",
    "대전": "대전광역시",
    "광주": "광주광역시",
    "울산": "울산광역시",
    "세종": "세종특별자치시",
    "강원": "강원특별자치도",
    "충북": "충청북도",
    "충남": "충청남도",
    "전북": "전북특별자치도",
    "전남": "전라남도",
    "경북": "경상북도",
    "경남": "경상남도",
    "제주": "제주특별자치도",
}

EDUCATION_ALIASES = {
    "고졸": "고교 졸업",
    "대학원 졸업": "석·박사",
}

EMPLOYMENT_ALIASES = {
    "예비창업자": "(예비)창업자",
    "농업종사자": "영농종사자",
}

CATEGORY_ALIASES = {
    "교육·자립훈련": "교육·직업·훈련",
}


def convert_conditions(filters, user_id=None):
    """기존 검색 페이지의 build_filters() 결과를 변환."""

    region = filters.get("region")

    region = REGION_NAMES.get(region, region)

    education = filters.get("education")

    education = EDUCATION_ALIASES.get(
        education, education
    )

    employment = [
        EMPLOYMENT_ALIASES.get(item, item)
        for item in filters.get("employment", [])
    ]

    interests = [
        CATEGORY_ALIASES.get(item, item)
        for item in filters.get("interests", [])
    ]

    return make_agent_conditions(
        user_id=user_id,
        region=region,
        birthdate=filters.get("birthdate"),
        marital=filters.get("marriage"),
        income_min=filters.get("income_min"),
        income_max=filters.get("income_max"),
        education=education,
        employment=employment,
        special=filters.get("special"),
        interests=interests,
        open_only=filters.get("exclude_closed", False),
    )


def run_ai_policy_search(
    filters,
    user_id=None,
    on_progress=None,
):
    """
    Orchestrator 전체 검색을 실행한다.

    keyword="" : LLM 키워드 탐색을 사용하지 않음
    mode="fast": 규칙 기반 판정, LLM 사용하지 않음

    DB 변경이나 메일 발송 없음.
    """

    import streamlit as st

    settings = st.secrets["supabase"]

    client = create_client(
        settings["url"],
        settings["key"],
    )

    # 기존 테스트에서 확인한 Supabase 정책 조회 방식.
    # 이 환경변수 변경은 실행 프로세스 내에서 적용됨.
    import os

    os.environ["STORE_BACKEND"] = "supabase"

    # Collector의 policy_store가 사용할 클라이언트
    policy_store._client = client

    conditions = convert_conditions(
        filters, user_id=user_id
    )

    return run_search(
        conditions=conditions,
        keyword=(filters.get("search_text") or "").strip(),
        mode="fast",
        on_progress=on_progress,
    )
