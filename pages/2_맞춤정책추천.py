import re
import hashlib
from datetime import date, datetime
from pathlib import Path
from html import escape
from urllib.parse import urlparse

import pandas as pd
import streamlit as st

from src.database import get_policies
from src.user_preferences import (
    save_user_preferences,
    get_current_user_id,
    get_user_preferences,
    preferences_to_search_filters,
)

from src.application_status import review_application_status
from src.navbar import render_navbar

from src.recommendation_engine import (
    CATEGORIES,
    check_age,
    check_region,
)

from src.scrap_store import (
    is_logged_in,
    get_selected_ids,
    set_selected,
    save_selected,
)

# 1. 페이지 설정
st.set_page_config(
    page_title="청년정책 통합검색 | Catch-Up Letter",
    page_icon="💌",
    layout="wide",
    initial_sidebar_state="collapsed",
)

ROOT = Path(__file__).resolve().parents[1]
CSS_PATH = ROOT / "css" / "style.css"

if CSS_PATH.exists():
    st.html(
        f"<style>{CSS_PATH.read_text(encoding='utf-8')}</style>"
    )

# 2. 페이지 전용 CSS
PAGE_CSS = """
<style>

/* 기본 화면 */
.stApp {
    background: #FFFFFF !important;
    color: #1B1B1B !important;
}

[data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"] {
    display: none !important;
}

/* 콘텐츠 영역 */
.block-container {
    max-width: 1120px !important;
    padding-top: 70px !important;
    padding-bottom: 35px !important;
}

.st-key-policy-main-area {
    max-width: 1050px !important;
    margin: 0 auto !important;
}

.st-key-policy-main-area
[data-testid="stVerticalBlock"] {
    gap: 0.42rem;
}

/* 메인 제목 */

.policy-title-wrap {
    text-align: center;
    margin: 0 0 15px;
}

.policy-main-title {
    display: inline-block;
    position: relative;

    color: #171717 !important;
    -webkit-text-fill-color: #171717 !important;

    font-size: 34px;
    font-weight: 900;
    letter-spacing: -1.4px;
    line-height: 1.3;
}

.policy-main-title::before {
    content: "";
    position: absolute;
    width: 13px;
    height: 4px;
    background: #E9282D;
    top: -5px;
    right: -15px;
    transform: rotate(-65deg);
    border-radius: 3px;
}

.policy-main-title::after {
    content: "";
    position: absolute;
    width: 15px;
    height: 4px;
    background: #E9282D;
    top: 7px;
    right: -24px;
    transform: rotate(-15deg);
    border-radius: 3px;
}


/* 관심분야 선택 */

[class*="st-key-interest_box_"] button {
    width: 100% !important;
    min-height: 70px !important;

    padding: 7px 4px !important;

    background: #FFFFFF !important;
    border: 1px solid #E2E2E2 !important;
    border-radius: 13px !important;

    box-shadow: none !important;
}

[class*="st-key-interest_box_"] button p {
    color: #222222 !important;
    -webkit-text-fill-color: #222222 !important;

    font-size: 12px !important;
    font-weight: 800 !important;
    line-height: 1.28 !important;

    white-space: pre-line !important;
    text-align: center !important;
}

[class*="st-key-interest_box_"]
button[kind="primary"] {
    background: #FFF0F2 !important;
    border-color: #FFD6DC !important;
}

[class*="st-key-interest_box_"]
button[kind="primary"] p {
    color: #E9282D !important;
    -webkit-text-fill-color: #E9282D !important;
}

[class*="st-key-interest_box_"] button:hover {
    border-color: #E9282D !important;
}


/* 분홍색 필터 패널 */

.st-key-policy-filter-panel {
    position: relative;

    background: #FFF1F3 !important;
    border: none !important;
    border-radius: 17px !important;

    padding: 12px !important;
    margin-top: 13px !important;
    margin-bottom: 10px !important;
}

.st-key-policy-filter-panel::before {
    content: "";
    position: absolute;

    width: 17px;
    height: 17px;

    top: -8px;
    left: 50%;

    background: #FFF1F3;
    transform: translateX(-50%) rotate(45deg);
}

.st-key-policy-filter-inner {
    background: #FFFFFF !important;
    border: none !important;
    border-radius: 12px !important;

    padding: 13px 17px !important;
}

.st-key-policy-filter-inner
[data-testid="stVerticalBlock"] {
    gap: 0.32rem !important;
}

.st-key-policy-filter-panel label p {
    color: #191919 !important;
    -webkit-text-fill-color: #191919 !important;

    font-size: 12px !important;
    font-weight: 800 !important;
}

.filter-section-label {
    color: #191919;
    font-size: 12px;
    font-weight: 850;
    margin: 3px 0 5px;
}

.filter-rule {
    width: 100%;
    height: 1px;
    background: #ECECEC;
    margin: 5px 0 8px;
}


/* 드롭다운 흰색 - 지역 / 혼인여부 / 정렬기준 */

.st-key-policy-main-area
[data-testid="stSelectbox"]
[data-baseweb="select"] {
    background: #FFFFFF !important;
}

.st-key-policy-main-area
[data-testid="stSelectbox"]
[data-baseweb="select"] > div {
    background: #FFFFFF !important;
    background-color: #FFFFFF !important;

    border: 1px solid #DDDDDD !important;
    border-radius: 9px !important;

    min-height: 36px !important;
    box-shadow: none !important;

    color: #222222 !important;
    -webkit-text-fill-color: #222222 !important;
}

.st-key-policy-main-area
[data-testid="stSelectbox"]
[data-baseweb="select"] input {
    background: transparent !important;
    color: #222222 !important;
    -webkit-text-fill-color: #222222 !important;
}

.st-key-policy-main-area
[data-testid="stSelectbox"]
[data-baseweb="select"] span {
    color: #222222 !important;
    -webkit-text-fill-color: #222222 !important;
}

.st-key-policy-main-area
[data-testid="stSelectbox"]
[data-baseweb="select"] svg {
    color: #E9282D !important;
}

/* 펼쳐지는 드롭다운 목록 */
[data-baseweb="popover"] [role="listbox"] {
    background: #FFFFFF !important;
    color: #222222 !important;
}

[data-baseweb="popover"] [role="option"] {
    background: #FFFFFF !important;
    color: #222222 !important;
}

[data-baseweb="popover"]
[role="option"]:hover {
    background: #FFF0F2 !important;
}


/* 텍스트 입력창 흰색 */

.st-key-policy-main-area
[data-testid="stTextInput"]
[data-baseweb="input"] {
    background: #FFFFFF !important;
}

.st-key-policy-main-area
[data-testid="stTextInput"] input {
    background: #FFFFFF !important;
    background-color: #FFFFFF !important;

    color: #222222 !important;
    -webkit-text-fill-color: #222222 !important;

    min-height: 36px !important;
    height: 36px !important;

    border: 1px solid #DDDDDD !important;
    border-radius: 9px !important;

    padding: 7px 11px !important;
    font-size: 12px !important;

    box-shadow: none !important;
}

.st-key-policy-main-area
[data-testid="stTextInput"] input::placeholder {
    color: #999999 !important;
    -webkit-text-fill-color: #999999 !important;
}

.st-key-policy-main-area
[data-testid="stTextInput"] input:focus {
    border-color: #E9282D !important;
    box-shadow: none !important;
}


/* 생년월일 달력 흰색 */

.st-key-policy-main-area
[data-testid="stDateInput"]
[data-baseweb="input"] {
    background: #FFFFFF !important;
    background-color: #FFFFFF !important;
}

.st-key-policy-main-area
[data-testid="stDateInput"]
[data-baseweb="input"] > div {
    background: #FFFFFF !important;
    background-color: #FFFFFF !important;
}

.st-key-policy-main-area
[data-testid="stDateInput"] input {
    background: #FFFFFF !important;

    color: #222222 !important;
    -webkit-text-fill-color: #222222 !important;

    min-height: 36px !important;
    height: 36px !important;
    font-size: 12px !important;
}

.st-key-policy-main-area
[data-testid="stDateInput"] svg {
    color: #E9282D !important;
}

[data-baseweb="calendar"] {
    background: #FFFFFF !important;
    color: #222222 !important;
}

.policy-age {
    display: inline-flex;
    justify-content: center;
    align-items: center;

    padding: 6px 12px;
    margin-top: 4px;

    background: #FFF0F2;
    border-radius: 9px;

    color: #E9282D;
    font-size: 12px;
    font-weight: 850;
}


/* 연소득 */

.st-key-policy-income-row
[data-testid="stTextInput"] input {
    text-align: center !important;
}

.income-unit {
    color: #777777;
    font-size: 10px;
    text-align: center;
    margin-top: 1px;
}

.income-wave {
    color: #555555;
    font-size: 16px;
    font-weight: 800;
    text-align: center;
}


/* 학력 / 취업상태 / 특화분야 */

[class*="st-key-filter_chip_"] button {
    width: 100% !important;
    min-height: 29px !important;

    background: #FFFFFF !important;
    border: 1px solid #DDDDDD !important;
    border-radius: 999px !important;

    padding: 3px 6px !important;
    box-shadow: none !important;
}

[class*="st-key-filter_chip_"] button p {
    color: #222222 !important;
    -webkit-text-fill-color: #222222 !important;

    font-size: 11px !important;
    font-weight: 750 !important;

    line-height: 1.15 !important;
    white-space: nowrap !important;
}

[class*="st-key-filter_chip_"]
button[kind="primary"] {
    background: #FFFFFF !important;
    border: 1.5px solid #E9282D !important;
}

[class*="st-key-filter_chip_"]
button[kind="primary"] p {
    color: #E9282D !important;
    -webkit-text-fill-color: #E9282D !important;
}


/* 접수 중 정책 체크 */

.st-key-policy-deadline-box {
    background: #E9F8EA !important;
    border-radius: 9px !important;

    padding: 3px 12px !important;
    margin-top: 5px !important;
}

.st-key-policy-deadline-box
[data-testid="stCheckbox"] label p {
    color: #222222 !important;
    -webkit-text-fill-color: #222222 !important;

    font-size: 12px !important;
    font-weight: 800 !important;
}


/* 체크박스 흰색 - 실제 시각적 사각형 div만 선택 */

.st-key-policy-main-area
[data-testid="stCheckbox"]
label > div:first-of-type:not([data-testid="stWidgetLabel"]) {
    background-color: #FFFFFF !important;
    border: 1.5px solid #B3B3B3 !important;
    border-radius: 4px !important;
    box-shadow: none !important;
}

.st-key-policy-main-area
[data-testid="stCheckbox"]
label:has(input:checked)
> div:first-of-type:not([data-testid="stWidgetLabel"]) {
    background-color: #FFFFFF !important;
    border-color: #E9282D !important;
}

.st-key-policy-main-area
[data-testid="stCheckbox"]
label:has(input:checked)
> div:first-of-type svg,
.st-key-policy-main-area
[data-testid="stCheckbox"]
label:has(input:checked)
> div:first-of-type svg path {
    stroke: #E9282D !important;
    fill: none !important;
}

/* 글씨를 둘러싼 테두리가 생기지 않도록 */
.st-key-policy-main-area
[data-testid="stWidgetLabel"] {
    border: none !important;
    background: transparent !important;
    box-shadow: none !important;
    outline: none !important;
}


/* 저장 / 초기화 버튼 */

.st-key-policy_save_condition button {
    width: 100% !important;
    min-height: 40px !important;

    background: #EF1420 !important;
    border: none !important;
    border-radius: 999px !important;

    box-shadow: none !important;
}

.st-key-policy_save_condition button p {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;

    font-size: 13px !important;
    font-weight: 850 !important;
}

.st-key-policy_reset button {
    width: 100% !important;
    min-height: 40px !important;

    background: #FFFFFF !important;
    border: 1.5px solid #E9282D !important;
    border-radius: 999px !important;

    box-shadow: none !important;
}

.st-key-policy_reset button p {
    color: #222222 !important;
    -webkit-text-fill-color: #222222 !important;

    font-size: 13px !important;
    font-weight: 800 !important;
}


/* 검색창 */

.st-key-policy_search_box
[data-testid="stTextInput"] input {
    min-height: 43px !important;
    height: 43px !important;

    background: #FFFFFF !important;
    border: 1.5px solid #E9282D !important;
    border-radius: 999px !important;

    padding: 8px 18px !important;
    font-size: 13px !important;
}

.st-key-policy_search_icon button {
    min-height: 41px !important;

    background: #E9282D !important;
    border: none !important;
    border-radius: 999px !important;
}

.st-key-policy_search_icon button p {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;

    font-size: 19px !important;
    font-weight: 900 !important;
}


/* 검색 결과 헤더 */

.policy-count {
    color: #191919;
    font-size: 14px;
    font-weight: 850;
}

.policy-count span {
    color: #E9282D;
}


/* 정책 카드 */

[class*="st-key-policy_card_"] {
    background: #FFFFFF !important;
    border: 1px solid #E4E4E4 !important;
    border-radius: 13px !important;

    padding: 12px !important;
    min-height: 265px !important;

    box-shadow: none !important;
}

.policy-card-title {
    color: #191919;

    font-size: 14px;
    font-weight: 900;
    line-height: 1.45;

    margin: 5px 0 8px;

    overflow: hidden;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
}

.policy-card-summary {
    color: #444444;

    font-size: 12px;
    line-height: 1.6;

    min-height: 50px;

    overflow: hidden;
    display: -webkit-box;
    -webkit-line-clamp: 3;
    -webkit-box-orient: vertical;
}

.policy-card-tags {
    display: flex;
    gap: 5px;
    flex-wrap: wrap;

    margin: 5px 0;
}

.policy-tag {
    display: inline-block;

    padding: 3px 9px;

    background: #F3F3F3;
    border-radius: 999px;

    color: #444444;
    font-size: 10px;
    font-weight: 700;
}

.policy-status {
    display: inline-block;

    padding: 3px 10px;
    border-radius: 999px;

    font-size: 11px;
    font-weight: 850;
}

.status-open {
    color: #E9282D;
    background: #FFE9EB;
}

.status-close {
    color: #777777;
    background: #EEEEEE;
}

.status-soon {
    color: #E9282D;
    background: #FFF0F2;
}

.policy-period {
    color: #222222;

    font-size: 11px;
    font-weight: 800;

    margin: 8px 0;
}

.policy-period span {
    color: #555555;
    font-weight: 600;
}

/* AI 요약 버튼 */
[class*="st-key-policy_detail_btn_"] button {
    width: 100% !important;
    min-height: 36px !important;

    background: #FFFFFF !important;

    border: 1.5px solid #E9282D !important;
    border-radius: 10px !important;

    box-shadow: none !important;
}

[class*="st-key-policy_detail_btn_"] button p {
    color: #E9282D !important;
    -webkit-text-fill-color: #E9282D !important;

    font-size: 11px !important;
    font-weight: 850 !important;
}


/* 카드 스크랩 북마크 버튼 */

/* 스크랩 버튼을 카드 오른쪽에 배치 */
[class*="st-key-policy_scrap_"] {
    display: flex !important;
    justify-content: flex-end !important;
    align-items: center !important;
}

[class*="st-key-policy_scrap_"]
[data-testid="stButton"] {
    width: 100% !important;
    display: flex !important;
    justify-content: flex-end !important;
}

/* 기존 버튼 테두리 및 배경 제거 */
[class*="st-key-policy_scrap_"] button {
    width: 36px !important;
    min-width: 36px !important;
    height: 36px !important;
    min-height: 36px !important;
    padding: 5px !important;
    margin: 0 !important;

    background: transparent !important;
    border: none !important;
    border-radius: 8px !important;
    box-shadow: none !important;

    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
}

/* 스크랩 텍스트 숨기기 */
[class*="st-key-policy_scrap_"] button p {
    font-size: 0 !important;
    line-height: 0 !important;
}

/* 기본: 테두리만 있는 북마크 */
[class*="st-key-policy_scrap_"] button::before {
    content: "" !important;

    display: block !important;
    width: 24px !important;
    height: 28px !important;
    flex-shrink: 0 !important;

    background-image: url("data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%20viewBox%3D%220%200%2024%2024%22%3E%3Cpath%20fill%3D%22none%22%20stroke%3D%22%23999999%22%20stroke-width%3D%222%22%20stroke-linecap%3D%22round%22%20stroke-linejoin%3D%22round%22%20d%3D%22M19%2021l-7-4-7%204V5a2%202%200%200%201%202-2h10a2%202%200%200%201%202%202z%22%2F%3E%3C%2Fsvg%3E") !important;
    background-repeat: no-repeat !important;
    background-position: center !important;
    background-size: contain !important;

    transition: transform 0.15s ease !important;
}

/* 선택: 빨간색 북마크 */
[class*="st-key-policy_scrap_"]
button[kind="primary"]::before,
[class*="st-key-policy_scrap_"]
button[data-testid="stBaseButton-primary"]::before {
    background-image: url("data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%20viewBox%3D%220%200%2024%2024%22%3E%3Cpath%20fill%3D%22%23E9282D%22%20stroke%3D%22%23E9282D%22%20stroke-width%3D%222%22%20stroke-linecap%3D%22round%22%20stroke-linejoin%3D%22round%22%20d%3D%22M19%2021l-7-4-7%204V5a2%202%200%200%201%202-2h10a2%202%200%200%201%202%202z%22%2F%3E%3C%2Fsvg%3E") !important;
}

/* 마우스를 올렸을 때 */
[class*="st-key-policy_scrap_"] button:hover {
    background: #FFF1F3 !important;
}

[class*="st-key-policy_scrap_"] button:hover::before {
    transform: scale(1.08);
}

/* 로그인하지 않은 경우 */
[class*="st-key-policy_scrap_"] button:disabled {
    opacity: 0.45 !important;
    cursor: not-allowed !important;
}


/* 하단 모아보기*/

.st-key-policy_my_scraps button {
    width: 100% !important;
    min-height: 52px !important;

    background: #EF101C !important;
    border: none !important;
    border-radius: 999px !important;

    box-shadow: none !important;
}

.st-key-policy_my_scraps button p {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;

    font-size: 17px !important;
    font-weight: 900 !important;
}

.st-key-policy_load_more button {
    background: #FFFFFF !important;
    border: 1px solid #E9282D !important;
    border-radius: 10px !important;
}

.st-key-policy_load_more button p {
    color: #E9282D !important;
}


/* 모바일 */

@media (max-width: 768px) {

    .block-container {
        padding-top: 65px !important;
    }

    .policy-main-title {
        font-size: 27px;
    }

    [class*="st-key-interest_box_"] button {
        min-height: 60px !important;
    }

    [class*="st-key-interest_box_"] button p {
        font-size: 10px !important;
    }

    .st-key-policy-filter-panel {
        padding: 8px !important;
    }

    .st-key-policy-filter-inner {
        padding: 10px !important;
    }

    [class*="st-key-filter_chip_"] button p {
        font-size: 10px !important;
    }

    .st-key-policy_my_scraps button p {
        font-size: 14px !important;
    }
}

</style>
"""

st.html(PAGE_CSS)

# 3. 검색 옵션
REGIONS = [
    "전체", "서울", "경기", "인천", "부산",
    "대구", "대전", "광주", "울산", "세종",
    "강원", "충북", "충남", "전북", "전남",
    "경북", "경남", "제주",
]

INTERESTS = ["전체"] + list(CATEGORIES.keys())

MARRIAGE_OPTIONS = [
    "전체", "미혼", "기혼",
]

EDUCATION_OPTIONS = [
    "제한없음", "고졸 이하", "고교 재학",
    "고졸", "대학 재학", "대학 휴학",
    "대학 졸업", "대학원 재학",
    "대학원 졸업", "기타",
]

EMPLOYMENT_OPTIONS = [
    "제한없음", "재직자", "자영업자",
    "미취업자", "프리랜서", "일용근로자",
    "예비창업자", "단기근로자",
    "농업종사자", "기타",
]

SPECIAL_OPTIONS = [
    "제한없음", "중소기업", "여성",
    "기초생활수급자", "한부모가정",
    "장애인", "농업인", "군인",
    "지역인재", "기타",
]

SORT_OPTIONS = [
    "최신순", "마감임박순", "관련도순",
]

# 4. 자격 관련 키워드
QUALIFICATION_KEYWORDS = {
    "marriage": {
        "미혼": ["미혼", "비혼"],
        "기혼": ["기혼", "혼인", "신혼"],
    },
    "education": {
        "고졸 이하": ["고졸", "고등학교"],
        "고교 재학": ["고등학교 재학", "고교 재학"],
        "고졸": ["고졸", "고등학교 졸업"],
        "대학 재학": ["재학생", "대학 재학"],
        "대학 휴학": ["휴학"],
        "대학 졸업": ["대졸", "대학 졸업"],
        "대학원 재학": ["대학원생", "대학원 재학"],
        "대학원 졸업": ["대학원 졸업"],
    },
    "employment": {
        "재직자": ["재직", "근로자", "직장인"],
        "자영업자": ["자영업", "소상공인"],
        "미취업자": ["미취업", "구직", "실업"],
        "프리랜서": ["프리랜서"],
        "일용근로자": ["일용근로", "일용직"],
        "예비창업자": ["예비창업", "창업 준비"],
        "단기근로자": ["단기근로", "단시간"],
        "농업종사자": ["농업종사", "농업인"],
        "기타": ["기타"],
    },
    "special": {
        "중소기업": ["중소기업"],
        "여성": ["여성"],
        "기초생활수급자": ["기초생활수급", "수급자"],
        "한부모가정": ["한부모"],
        "장애인": ["장애인"],
        "농업인": ["농업인", "농업"],
        "군인": ["군인", "장병", "군 복무"],
        "지역인재": ["지역인재"],
        "기타": ["기타"],
    },
}

# 5. 세션 상태
DEFAULTS = {
    "policy_interest": ["전체"],
    "policy_region": "전체",
    "policy_marriage": "전체",
    "policy_birthdate": None,
    "policy_education": "제한없음",
    "policy_employment": ["제한없음"],
    "policy_special": ["제한없음"],
    "policy_income_min_text": "",
    "policy_income_max_text": "",
    "policy_search_text": "",
    "policy_exclude_closed": False,
    "policy_sort": "최신순",
}

for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = (
            value.copy() if isinstance(value, list)
            else value
        )


# ============================================================
# Supabase에 저장한 나의 조건 자동 불러오기
# ============================================================

def sync_saved_policy_preferences():
    """
    마이페이지에서 저장한 조건을
    현재 맞춤정책 검색 필터에 적용한다.

    주의:
    - DB 조회만 수행한다.
    - 검색 화면에서 값을 바꿔도 DB에 저장하지 않는다.
    - 동일한 저장 버전은 반복 적용하지 않는다.
    """

    try:
        current_user = get_current_user_id()

    except Exception:
        current_user = None

    previous_user = st.session_state.get(
        "policy_preferences_synced_owner"
    )

    # ----------------------------------------
    # 로그아웃 또는 다른 사용자 로그인
    # ----------------------------------------

    if previous_user != current_user:

        # 이전 계정의 필터를 유지하지 않는다.
        for key, default_value in DEFAULTS.items():

            st.session_state[key] = (
                default_value.copy()
                if isinstance(default_value, list)
                else default_value
            )

        st.session_state.pop(
            "policy_submitted_filters",
            None,
        )

        st.session_state.pop(
            "policy_saved_conditions",
            None,
        )

        st.session_state[
            "policy_preferences_synced_owner"
        ] = current_user

        st.session_state.pop(
            "policy_preferences_synced_version",
            None,
        )

    # 로그아웃 상태는 기본 필터 사용
    if current_user is None:
        return

    # ----------------------------------------
    # 저장된 사용자 조건 조회
    # ----------------------------------------

    try:
        preferences = get_user_preferences()

    except Exception:
        st.warning(
            "저장된 나의 조건을 불러오지 못했습니다. "
            "로그인 상태와 DB 연결을 확인해 주세요."
        )
        return

    if not preferences:
        return

    # Supabase 저장 시각으로 변경 여부 확인
    version = (
        str(current_user),
        str(preferences.get("updated_at") or ""),
    )

    previous_version = st.session_state.get(
        "policy_preferences_synced_version"
    )

    # 변경되지 않았다면 사용자가 검색 화면에서
    # 일시적으로 수정한 필터를 그대로 유지
    if previous_version == version:
        return

    # ----------------------------------------
    # DB 값을 기존 검색 페이지 세션 키로 변환
    # ----------------------------------------

    saved_filters = preferences_to_search_filters(
        preferences
    )

    # 기존 검색 페이지의 선택지와 비교
    single_options = {
        "policy_region": REGIONS,
        "policy_marriage": MARRIAGE_OPTIONS,
        "policy_education": EDUCATION_OPTIONS,
    }

    for key, options in single_options.items():

        value = saved_filters.get(key)

        if value in options:
            st.session_state[key] = value

    # 생년월일
    birthdate = saved_filters.get(
        "policy_birthdate"
    )

    if (
        birthdate is None
        or (
            isinstance(birthdate, date)
            and date(1970, 1, 1)
            <= birthdate <= date.today()
        )
    ):
        st.session_state[
            "policy_birthdate"
        ] = birthdate

    # 연소득
    for key in [
        "policy_income_min_text",
        "policy_income_max_text",
    ]:
        st.session_state[key] = (
            saved_filters.get(key) or ""
        )

    # 복수 선택 항목
    multi_options = {
        "policy_employment": (
            EMPLOYMENT_OPTIONS,
            "제한없음",
        ),
        "policy_special": (
            SPECIAL_OPTIONS,
            "제한없음",
        ),
        "policy_interest": (
            INTERESTS,
            "전체",
        ),
    }

    for key, (options, default) in multi_options.items():

        values = saved_filters.get(key) or []

        if isinstance(values, str):
            values = [values]

        valid_values = [
            value
            for value in values
            if value in options
        ]

        # '전체', '제한없음'과 다른 옵션이
        # 동시에 선택되지 않도록 정리
        if (
            default in valid_values
            and len(valid_values) > 1
        ):
            valid_values.remove(default)

        st.session_state[key] = (
            valid_values or [default]
        )

    # 기존에 실행했던 검색 조건은 초기화하여
    # 새로운 저장 조건이 실제 검색에 반영되도록 한다.
    st.session_state.pop(
        "policy_submitted_filters",
        None,
    )

    st.session_state[
        "policy_visible_count"
    ] = 12

    # 현재 적용한 저장 버전 기록
    st.session_state[
        "policy_preferences_synced_version"
    ] = version


# 페이지의 필터 위젯을 만들기 전에 실행
sync_saved_policy_preferences()


# 6. 기존 값 호환
def parse_birthdate(value):
    if isinstance(value, datetime):
        value = value.date()

    if isinstance(value, date):
        if date(1970, 1, 1) <= value <= date.today():
            return value, None
        return None, "1970년부터 오늘까지 선택할 수 있습니다."

    text = str(value or "").strip()

    if not text:
        return None, None

    digits = re.sub(r"[-./\s]", "", text)

    if not re.fullmatch(r"\d{8}", digits):
        return None, "생년월일 형식이 올바르지 않습니다."

    try:
        birth = date(
            int(digits[:4]),
            int(digits[4:6]),
            int(digits[6:8]),
        )
    except ValueError:
        return None, "존재하지 않는 생년월일입니다."

    if not date(1970, 1, 1) <= birth <= date.today():
        return None, "1970년부터 오늘까지 선택할 수 있습니다."

    return birth, None


old_birth = st.session_state.get(
    "policy_birthdate_text"
)

if (
    st.session_state["policy_birthdate"] is None
    and old_birth
):
    parsed, error = parse_birthdate(old_birth)
    if not error:
        st.session_state["policy_birthdate"] = parsed

if isinstance(st.session_state["policy_birthdate"], str):
    parsed, error = parse_birthdate(
        st.session_state["policy_birthdate"]
    )
    st.session_state["policy_birthdate"] = (
        parsed if not error else None
    )

if (
    st.session_state["policy_birthdate"] is not None
    and (
        st.session_state["policy_birthdate"] < date(1970, 1, 1)
        or st.session_state["policy_birthdate"] > date.today()
    )
):
    st.session_state["policy_birthdate"] = None

education_aliases = {
    "전체": "제한없음",
    "고졸 졸업": "고졸",
}

education = st.session_state["policy_education"]
education = education_aliases.get(
    education,
    education,
)

st.session_state["policy_education"] = (
    education if education in EDUCATION_OPTIONS
    else "제한없음"
)

for old_key, new_key in [
    ("policy_income_min", "policy_income_min_text"),
    ("policy_income_max", "policy_income_max_text"),
]:
    if (
        old_key in st.session_state
        and not st.session_state[new_key]
    ):
        old_value = st.session_state[old_key]
        if old_value is not None:
            st.session_state[new_key] = str(old_value)

if "policy_visible_count" not in st.session_state:
    st.session_state["policy_visible_count"] = 12


# 7. 기본 함수
def text_value(value, default=""):
    if value is None:
        return default

    try:
        if bool(pd.isna(value)):
            return default
    except (TypeError, ValueError):
        pass

    return str(value).strip() or default


def calculate_age(birth):
    if birth is None:
        return None

    today = date.today()

    return (
        today.year - birth.year
        - (
            (today.month, today.day)
            < (birth.month, birth.day)
        )
    )


def parse_optional_int(value, field_name):
    text = str(value or "").strip().replace(",", "")

    if not text:
        return None, None

    if not text.isdigit():
        return None, f"{field_name}에는 숫자만 입력해 주세요."

    result = int(text)

    if result > 1000000:
        return None, f"{field_name} 입력값이 너무 큽니다."

    return result, None


def normalize_interests(values):
    if isinstance(values, str):
        values = [values]

    if not isinstance(values, (list, tuple)):
        return ["전체"]

    selected = list(dict.fromkeys(
        value for value in values
        if value in INTERESTS and value != "전체"
    ))

    return selected or ["전체"]


def normalize_multi(values, options):
    if isinstance(values, str):
        values = [values]

    if not isinstance(values, (list, tuple)):
        return ["제한없음"]

    selected = list(dict.fromkeys(
        value for value in values
        if value in options and value != "제한없음"
    ))

    return selected or ["제한없음"]


def change_interest(value):
    current = normalize_interests(
        st.session_state["policy_interest"]
    )

    if value == "전체":
        st.session_state["policy_interest"] = ["전체"]
        return

    if current == ["전체"]:
        current = []

    if value in current:
        current.remove(value)
    else:
        current.append(value)

    st.session_state["policy_interest"] = (
        current or ["전체"]
    )


def change_multi(key, value, options):
    current = normalize_multi(
        st.session_state[key],
        options,
    )

    if value == "제한없음":
        st.session_state[key] = ["제한없음"]
        return

    if current == ["제한없음"]:
        current = []

    if value in current:
        current.remove(value)
    else:
        current.append(value)

    st.session_state[key] = current or ["제한없음"]


def change_education(value):
    st.session_state["policy_education"] = value


def render_chip_group(
    title,
    options,
    state_key,
    prefix,
    multi=True,
    per_row=6,
):
    st.html(
        f'<div class="filter-section-label">'
        f'{escape(title)}</div>'
    )

    for start in range(0, len(options), per_row):
        batch = options[start:start + per_row]
        cols = st.columns(per_row, gap="small")

        for index, option in enumerate(batch):
            with cols[index]:

                if multi:
                    selected = option in normalize_multi(
                        st.session_state[state_key],
                        options,
                    )
                else:
                    selected = (
                        st.session_state[state_key] == option
                    )

                label = (
                    f"✓ {option}" if selected else option
                )

                with st.container(
                    key=f"filter_chip_{prefix}_{start + index}"
                ):
                    if multi:
                        st.button(
                            label,
                            key=f"chip_{prefix}_{start + index}",
                            type=(
                                "primary" if selected
                                else "secondary"
                            ),
                            on_click=change_multi,
                            args=(state_key, option, options),
                            use_container_width=True,
                        )
                    else:
                        st.button(
                            label,
                            key=f"chip_{prefix}_{start + index}",
                            type=(
                                "primary" if selected
                                else "secondary"
                            ),
                            on_click=change_education,
                            args=(option,),
                            use_container_width=True,
                        )


def reset_filters():
    for key, value in DEFAULTS.items():
        st.session_state[key] = (
            value.copy() if isinstance(value, list)
            else value
        )

    st.session_state["policy_visible_count"] = 12
    st.session_state.pop(
        "policy_submitted_filters",
        None,
    )


def fill_my_profile():
    if not is_logged_in():
        st.session_state["profile_message"] = (
            "로그인 후 내 정보를 자동입력할 수 있습니다."
        )
        return

    profile = st.session_state.get(
        "user_profile", {}
    )

    if not isinstance(profile, dict) or not profile:
        st.session_state["profile_message"] = (
            "저장된 프로필이 없습니다."
        )
        return

    for field, key, options in [
        ("region", "policy_region", REGIONS),
        ("marriage", "policy_marriage", MARRIAGE_OPTIONS),
        ("education", "policy_education", EDUCATION_OPTIONS),
    ]:
        value = profile.get(field)
        if value in options:
            st.session_state[key] = value

    for field, key, options in [
        ("employment", "policy_employment", EMPLOYMENT_OPTIONS),
        ("special", "policy_special", SPECIAL_OPTIONS),
    ]:
        value = profile.get(field)
        if value is not None:
            st.session_state[key] = normalize_multi(
                value, options
            )

    birth, error = parse_birthdate(
        profile.get("birthdate")
    )

    if birth and not error:
        st.session_state["policy_birthdate"] = birth

    interests = profile.get(
        "interests", profile.get("interest")
    )

    if interests is not None:
        st.session_state["policy_interest"] = (
            normalize_interests(interests)
        )

    for field, key in [
        ("income_min", "policy_income_min_text"),
        ("income_max", "policy_income_max_text"),
    ]:
        value = profile.get(field)
        if value is not None:
            st.session_state[key] = str(value)

    st.session_state["profile_message"] = (
        "저장된 내 정보를 입력했습니다."
    )


def safe_url(value):
    if not isinstance(value, str):
        return None

    try:
        parsed = urlparse(value.strip())
        if (
            parsed.scheme in ("http", "https")
            and parsed.netloc
        ):
            return value.strip()
    except ValueError:
        pass

    return None

# 8. 날짜 처리
def parse_date(value):
    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    value = text_value(value)

    if not value:
        return None

    pattern = (
        r"(?<!\d)(20\d{2})\s*[년./-]\s*"
        r"(\d{1,2})\s*[월./-]\s*"
        r"(\d{1,2})\s*일?"
    )

    match = re.search(pattern, value)

    if match:
        try:
            return date(*map(int, match.groups()))
        except ValueError:
            pass

    match = re.search(
        r"(?<!\d)(20\d{6})(?!\d)",
        value,
    )

    if match:
        try:
            return datetime.strptime(
                match.group(1), "%Y%m%d"
            ).date()
        except ValueError:
            pass

    return None


def extract_dates(value):
    pattern = (
        r"(?<!\d)20\d{2}\s*[년./-]\s*"
        r"\d{1,2}\s*[월./-]\s*\d{1,2}\s*일?"
        r"|(?<!\d)20\d{6}(?!\d)"
    )

    found = []

    for match in re.finditer(
        pattern, text_value(value)
    ):
        parsed = parse_date(match.group())
        if parsed:
            found.append(parsed)

    return found


def get_deadline(policy):
    for field in [
        "application_end_date",
        "application_end",
        "apply_end_date",
        "end_date",
        "deadline",
    ]:
        parsed = parse_date(policy.get(field))
        if parsed:
            return parsed

    period = text_value(
        policy.get("application_period_text")
    )

    if "상시" in period or "예산 소진" in period:
        return None

    dates = extract_dates(period)

    if len(dates) >= 2:
        return dates[-1]

    return None


def get_published_date(policy):
    for field in [
        "published_at",
        "registered_at",
        "updated_at",
        "modified_at",
        "created_at",
        "reg_date",
        "created_date",
    ]:
        parsed = parse_date(policy.get(field))
        if parsed:
            return parsed

    return None


# 9. 분야 및 자격 관련성 분석
def get_category_terms(interest):
    terms = [interest]
    value = CATEGORIES.get(interest, [])

    if isinstance(value, str):
        terms.append(value)

    elif isinstance(value, (list, tuple, set)):
        terms.extend(map(str, value))

    elif isinstance(value, dict):
        for key, item in value.items():
            terms.append(str(key))

            if isinstance(item, str):
                terms.append(item)

            elif isinstance(item, (list, tuple, set)):
                terms.extend(map(str, item))

    return [
        str(term).strip().lower()
        for term in terms
        if str(term).strip()
    ]


def category_result(policy, interests):
    if interests == ["전체"]:
        return "전체"

    combined = (
        text_value(policy.get("category"))
        + " "
        + text_value(policy.get("category_detail"))
    ).lower()

    if not combined.strip():
        return "미확인"

    for interest in interests:
        terms = get_category_terms(interest)

        if any(
            term in combined for term in terms
        ):
            return "일치"

    return "불일치"


def group_qualification(policy, selected, group):
    if selected == ["제한없음"]:
        return "선택 안 함"

    raw = " ".join(
        text_value(policy.get(field))
        for field in [
            "eligibility_text",
            "support_content",
            "policy_name",
        ]
    ).lower()

    words = []

    for value in selected:
        words.extend(
            QUALIFICATION_KEYWORDS.get(
                group, {}
            ).get(value, [])
        )

    if any(word.lower() in raw for word in words):
        return "관련 언급 있음"

    return "정보 미확인"


def single_qualification(policy, selected, group):
    if selected in ("전체", "제한없음"):
        return "선택 안 함"

    raw = text_value(
        policy.get("eligibility_text")
    ).lower()

    words = QUALIFICATION_KEYWORDS.get(
        group, {}
    ).get(selected, [])

    if any(word.lower() in raw for word in words):
        return "관련 언급 있음"

    return "정보 미확인"


def numeric_value(value):
    if value is None or isinstance(value, bool):
        return None

    try:
        result = float(
            str(value).replace(",", "")
        )
        if pd.notna(result):
            return result
    except (TypeError, ValueError):
        pass

    return None


def income_review(policy, income_min, income_max):
    if income_min is None and income_max is None:
        return "선택 안 함"

    policy_min = None
    policy_max = None

    for field in [
        "annual_income_min_manwon",
        "income_min_manwon",
    ]:
        value = numeric_value(policy.get(field))
        if value is not None:
            policy_min = value
            break

    for field in [
        "annual_income_max_manwon",
        "income_max_manwon",
    ]:
        value = numeric_value(policy.get(field))
        if value is not None:
            policy_max = value
            break

    if policy_min is None and policy_max is None:
        return "정보 미확인"

    if (
        income_min is not None
        and policy_max is not None
        and policy_max < income_min
    ):
        return "불일치"

    if (
        income_max is not None
        and policy_min is not None
        and policy_min > income_max
    ):
        return "불일치"

    return "범위 겹침 (자격 확인 필요)"


# 10. 실제 DB 정책 검색
def search_policies(filters):
    raw_policies = get_policies()

    if isinstance(raw_policies, pd.DataFrame):
        policies = raw_policies.to_dict(
            orient="records"
        )
    else:
        policies = list(raw_policies or [])

    diagnostics = {
        "db_total": len(policies),
        "keyword_total": 0,
        "field_total": 0,
        "final_total": 0,
    }

    if not policies:
        return pd.DataFrame(), diagnostics

    today = date.today()

    interests = normalize_interests(
        filters["interests"]
    )

    rows = []

    for policy in policies:
        field_status = category_result(
            policy, interests
        )

        # 연령
        try:
            age_status = (
                check_age(policy, filters["age"])
                if filters["age"] is not None
                else "미확인"
            )
        except (TypeError, ValueError, KeyError):
            age_status = "미확인"

        # 지역
        try:
            region_status = (
                check_region(
                    policy, filters["region"]
                )
                if filters["region"] != "전체"
                else "미확인"
            )
        except (TypeError, ValueError, KeyError):
            region_status = "미확인"

        # 신청 상태
        try:
            review = review_application_status(
                policy, today=today
            )
            apply_status = review.get(
                "status", "확인 필요"
            )
        except (TypeError, ValueError, KeyError):
            apply_status = "확인 필요"

        employment_status = group_qualification(
            policy,
            filters["employment"],
            "employment",
        )

        special_status = group_qualification(
            policy,
            filters["special"],
            "special",
        )

        marriage_status = single_qualification(
            policy,
            filters["marriage"],
            "marriage",
        )

        education_status = single_qualification(
            policy,
            filters["education"],
            "education",
        )

        income_status = income_review(
            policy,
            filters["income_min"],
            filters["income_max"],
        )

        checks = []

        if filters["age"] is not None:
            checks.append(age_status)

        if filters["region"] != "전체":
            checks.append(region_status)

        if interests != ["전체"]:
            checks.append(field_status)

        if income_status == "불일치":
            checks.append("불일치")

        if "불일치" in checks:
            recommendation = "조건 불일치"

        elif checks and all(
            value == "일치" for value in checks
        ):
            recommendation = "조건 일치"

        else:
            recommendation = "추가 확인 필요"

        # 관련도 점수
        score = 0

        if field_status == "일치":
            score += 10
        if age_status == "일치":
            score += 4
        if region_status == "일치":
            score += 4

        if field_status == "불일치":
            score -= 8
        if age_status == "불일치":
            score -= 4
        if region_status == "불일치":
            score -= 4

        for result in [
            employment_status,
            special_status,
            marriage_status,
            education_status,
        ]:
            if result == "관련 언급 있음":
                score += 3

        if income_status.startswith("범위 겹침"):
            score += 2

        if income_status == "불일치":
            score -= 4

        rows.append({
            **policy,
            "분야 검토": field_status,
            "연령 검토": age_status,
            "지역 검토": region_status,
            "취업 정보": employment_status,
            "특화 정보": special_status,
            "혼인 정보": marriage_status,
            "학력 정보": education_status,
            "연소득 검토": income_status,
            "신청 상태": apply_status,
            "추천 상태": recommendation,
            "_score": score,
            "_deadline": get_deadline(policy),
            "_published": get_published_date(policy),
        })

    df = pd.DataFrame(rows)

    # 키워드 검색
    query = filters["search_text"].strip()

    if query:
        mask = pd.Series(
            False, index=df.index
        )

        for field in [
            "policy_name",
            "support_content",
            "eligibility_text",
            "category",
            "category_detail",
        ]:
            if field in df.columns:
                mask = mask | (
                    df[field]
                    .fillna("")
                    .astype(str)
                    .str.contains(
                        query,
                        case=False,
                        regex=False,
                    )
                )

        df = df[mask].copy()

    diagnostics["keyword_total"] = len(df)

    if df.empty:
        return df, diagnostics

    # 관심분야 OR 필터
    if interests != ["전체"]:
        related = df[
            df["분야 검토"].isin(
                ["일치", "미확인"]
            )
        ].copy()

        if not related.empty:
            df = related

    diagnostics["field_total"] = len(df)

    # 모집 종료 제외
    if filters["exclude_closed"]:
        df = df[
            ~df["신청 상태"].isin(
                ["모집 종료", "마감", "종료"]
            )
        ].copy()

        df = df[
            df["_deadline"].apply(
                lambda value: (
                    not isinstance(value, date)
                    or value >= today
                )
            )
        ].copy()

    diagnostics["final_total"] = len(df)

    if df.empty:
        return df, diagnostics

    # 최신순 기준값
    df["_latest_rank"] = df["_published"].apply(
        lambda value: (
            -value.toordinal()
            if isinstance(value, date)
            else float("inf")
        )
    )

    # 마감임박순 기준값
    df["_deadline_rank"] = df["_deadline"].apply(
        lambda value: (
            value.toordinal()
            if (
                isinstance(value, date)
                and value >= today
            )
            else float("inf")
        )
    )

    if "policy_name" not in df.columns:
        df["policy_name"] = "정책명 확인 필요"

    sort = filters["sort"]

    if sort == "최신순":
        df = df.sort_values(
            [
                "_latest_rank",
                "_score",
                "policy_name",
            ],
            ascending=[True, False, True],
        )

    elif sort == "마감임박순":
        df = df.sort_values(
            [
                "_deadline_rank",
                "_score",
                "policy_name",
            ],
            ascending=[True, False, True],
        )

    else:
        df = df.sort_values(
            [
                "_score",
                "_latest_rank",
                "policy_name",
            ],
            ascending=[False, True, True],
        )

    return (
        df.reset_index(drop=True),
        diagnostics,
    )

# 11. 입력 조건 만들기
def build_filters():
    birth = st.session_state["policy_birthdate"]

    income_min, min_error = parse_optional_int(
        st.session_state["policy_income_min_text"],
        "연소득 최소값",
    )

    income_max, max_error = parse_optional_int(
        st.session_state["policy_income_max_text"],
        "연소득 최대값",
    )

    if min_error:
        return None, min_error

    if max_error:
        return None, max_error

    if (
        income_min is not None
        and income_max is not None
        and income_min > income_max
    ):
        return (
            None,
            "연소득 최소값은 최대값보다 클 수 없습니다.",
        )

    return {
        "interests": normalize_interests(
            st.session_state["policy_interest"]
        ),
        "region": st.session_state["policy_region"],
        "birthdate": birth,
        "age": calculate_age(birth),

        "marriage": st.session_state["policy_marriage"],
        "education": st.session_state["policy_education"],

        "employment": normalize_multi(
            st.session_state["policy_employment"],
            EMPLOYMENT_OPTIONS,
        ),

        "special": normalize_multi(
            st.session_state["policy_special"],
            SPECIAL_OPTIONS,
        ),

        "income_min": income_min,
        "income_max": income_max,

        "search_text": st.session_state[
            "policy_search_text"
        ],

        "exclude_closed": st.session_state[
            "policy_exclude_closed"
        ],

        "sort": st.session_state["policy_sort"],
    }, None

# 12. 검색 조건 저장

def save_conditions():
    """
    SEARCH_PREFERENCES_SUPABASE_SAVE_V1

    기존 검색 조건 저장 버튼을 처리한다.

    로그인 상태:
        Supabase에 사용자 조건 영구 저장

    로그아웃 상태:
        기존처럼 세션의 검색 조건만 저장
    """

    filters, error = build_filters()

    if error:
        st.session_state["filter_message"] = error
        return

    # 기존 검색 페이지 상태는 유지한다.
    # DB 저장이 성공한 뒤 최종 확정한다.
    saved_filters = filters.copy()

    if is_logged_in():
        try:
            # 기존 build_filters()의 키 이름을
            # Supabase 저장 함수의 입력 형식으로 변환
            values = {
                "region": filters["region"],
                "birthdate": filters["birthdate"],
                "marital": filters["marriage"],
                "income_min": filters["income_min"],
                "income_max": filters["income_max"],
                "education": filters["education"],
                "employment": filters["employment"],
                "special": filters["special"],
                "interests": filters["interests"],
            }

            result = save_user_preferences(values)

            # 이번에 저장한 버전을 동기화 기록에 반영
            # 현재 화면의 입력값을 불필요하게 덮어쓰지 않음
            user_id = get_current_user_id()

            st.session_state[
                "policy_preferences_synced_owner"
            ] = user_id

            st.session_state[
                "policy_preferences_synced_version"
            ] = (
                str(user_id),
                str(result.get("updated_at") or ""),
            )

            st.session_state["filter_message"] = (
                "나의 조건이 저장되었습니다. "
                "마이페이지와 맞춤정책 검색에서 "
                "동일하게 사용할 수 있어요."
            )

        except Exception as exc:
            st.session_state["filter_message"] = (
                f"조건 저장 실패: {exc}"
            )
            return

    else:
        # 로그인하지 않은 경우 기존 동작 유지
        st.session_state["filter_message"] = (
            "현재 검색 조건을 임시 저장했어요. "
            "계정에 영구 저장하려면 로그인해 주세요."
        )

    st.session_state[
        "policy_submitted_filters"
    ] = saved_filters

    st.session_state[
        "policy_saved_conditions"
    ] = saved_filters.copy()

    st.session_state[
        "policy_visible_count"
    ] = 12



# 13. 스크랩

def update_scrap(policy_id):
    """
    북마크 클릭 시 Supabase 스크랩 상태를 변경한다.
    """

    if not is_logged_in():
        return

    policy_id = str(policy_id)

    saved_ids = set(get_selected_ids())

    is_saved = policy_id in saved_ids

    success = set_selected(
        policy_id,
        selected=not is_saved,
    )

    if not success:
        st.session_state[
            "bookmark_save_error"
        ] = (
            "스크랩 저장에 실패했습니다. "
            "Supabase 연결을 확인해 주세요."
        )


# 14. 정책 카드
def show_policy_card(policy, card_key):
    data = policy.to_dict()

    policy_id = text_value(
        data.get("policy_id")
    )

    name = text_value(
        data.get("policy_name"),
        "정책명 확인 필요",
    )

    category = text_value(
        data.get("category"),
        "분야 미확인",
    )

    support = text_value(
        data.get("support_content"),
        "지원 내용 확인 필요",
    )

    status = text_value(
        data.get("신청 상태"),
        "확인 필요",
    )

    period = text_value(
        data.get("application_period_text"),
        "공식 공고 확인 필요",
    )

    deadline = data.get("_deadline")

    if status == "모집 중":
        status_class = "status-open"
        status_name = (
            "상시" if "상시" in period
            else "접수 중"
        )

    elif status == "모집 예정":
        status_class = "status-soon"
        status_name = "예정"

    elif status in ["모집 종료", "마감", "종료"]:
        status_class = "status-close"
        status_name = "종료"

    else:
        status_class = "status-soon"
        status_name = "확인 필요"

    with st.container(
        key=f"policy_card_{card_key}",
        border=False,
    ):

        status_col, scrap_col = st.columns(
            [2, 1.1],
            vertical_alignment="center",
        )

        with status_col:
            st.html(f"""
            <span class="policy-status {status_class}">
                {escape(status_name)}
            </span>
            """)

        with scrap_col:
            if policy_id:
                hashed = hashlib.sha256(
                    policy_id.encode("utf-8")
                ).hexdigest()[:20]

                saved_ids = set(get_selected_ids())

                is_saved = policy_id in saved_ids

                with st.container(
                    key=f"policy_scrap_{card_key}"
                ):
                    st.button(
                        "북마크",
                        key=f"policy_bookmark_{hashed}",
                        type=(
                            "primary" if is_saved
                            else "secondary"
                        ),
                        disabled=not is_logged_in(),
                        on_click=update_scrap,
                        args=(policy_id,),
                    )

        st.html(f"""
        <div class="policy-card-tags">
            <span class="policy-tag">
                {escape(category)}
            </span>
        </div>
        """)

        st.html(f"""
        <div class="policy-card-title">
            {escape(name)}
        </div>
        """)

        preview = support[:100]

        if len(support) > 100:
            preview += "..."

        st.html(f"""
        <div class="policy-card-summary">
            {escape(preview)}
        </div>
        """)

        if isinstance(deadline, date):
            period_label = f"~ {deadline.isoformat()}"
        elif "상시" in period:
            period_label = "상시"
        else:
            period_label = (
                period[:22] + "..."
                if len(period) > 22
                else period
            )

        st.html(f"""
        <div class="policy-period">
            신청기간
            <span>{escape(period_label)}</span>
        </div>
        """)

        with st.expander("정책 상세정보"):
            st.markdown("**지원 내용**")
            st.write(support)

            st.markdown("**지원 자격**")
            st.write(
                text_value(
                    data.get("eligibility_text"),
                    "공식 공고 확인 필요",
                )
            )

            st.markdown("**신청 기간**")
            st.write(period)

            st.caption(
                f"연령: {data.get('연령 검토', '미확인')} · "
                f"지역: {data.get('지역 검토', '미확인')}"
            )

            for field in [
                "취업 정보",
                "특화 정보",
                "연소득 검토",
            ]:
                value = data.get(field)

                if value and value != "선택 안 함":
                    st.caption(f"{field}: {value}")

            official_url = safe_url(
                data.get("source_url")
            )

            if official_url:
                st.link_button(
                    "공식 공고 보기",
                    official_url,
                    use_container_width=True,
                )

        with st.container(
            key=f"policy_detail_btn_{card_key}"
        ):
            if st.button(
                "▤ AI 요약 / 원문",
                key=f"summary_button_{card_key}",
                use_container_width=True,
            ):
                if policy_id:
                    st.session_state[
                        "selected_summary_policy_id"
                    ] = policy_id

                    st.switch_page(
                        "pages/3_AI정책요약.py"
                    )
                else:
                    st.warning(
                        "정책 식별정보를 확인할 수 없습니다."
                    )

# 14-1. 메인 화면과 같은 배경 · 너비 · 상단바 위치
st.html("""
<style>
html body .stApp {
    background: #FFFFFF !important;
}

html body .stApp .block-container {
    max-width: 100% !important;
    padding-left: 8vw !important;
    padding-right: 8vw !important;
    padding-top: 0px !important;
}

[data-testid="stElementContainer"]:has(style),
.element-container:has(style) {
    display: none !important;
}
</style>
""")

# 15. 기존 공통 상단바
render_navbar()

# 16. 메인 페이지
with st.container(key="policy-main-area"):

    # 메인 제목
    st.html("""
    <div class="policy-title-wrap">
        <div class="policy-main-title">
            청년정책 통합검색
        </div>
    </div>
    """)

    # 17. 관심 분야
    ICONS = {
        "전체": "▱",
        "일자리": "♧",
        "주거": "⌂",
        "교육·자립훈련": "◇",
        "금융·복지·문화": "♡",
        "참여·기타": "♧",
    }

    selected_interests = normalize_interests(
        st.session_state["policy_interest"]
    )

    interest_cols = st.columns(
        len(INTERESTS),
        gap="small",
    )

    for index, interest in enumerate(INTERESTS):
        with interest_cols[index]:
            selected = (
                interest in selected_interests
            )

            label = (
                f"{ICONS.get(interest, '◇')}\n"
                f"{interest}"
            )

            with st.container(
                key=f"interest_box_{index}"
            ):
                st.button(
                    label,
                    key=f"select_interest_{index}",
                    type=(
                        "primary" if selected
                        else "secondary"
                    ),
                    on_click=change_interest,
                    args=(interest,),
                    use_container_width=True,
                )

    # 18. 상세 필터 영역
    with st.container(
        key="policy-filter-panel",
        border=False,
    ):

        with st.container(
            key="policy-filter-inner"
        ):

            # 첫 번째 행: 지역 / 혼인여부
            region_col, marriage_col = st.columns(
                2,
                gap="medium",
            )

            with region_col:
                st.selectbox(
                    "지역",
                    REGIONS,
                    key="policy_region",
                )

            with marriage_col:
                st.selectbox(
                    "혼인여부",
                    MARRIAGE_OPTIONS,
                    key="policy_marriage",
                )

            # 두 번째 행: 생년월일 / 연소득
            birth_col, income_col = st.columns(
                2,
                gap="medium",
            )

            with birth_col:
                st.date_input(
                    "생년월일",
                    value=None,
                    min_value=date(1970, 1, 1),
                    max_value=date.today(),
                    format="YYYY-MM-DD",
                    key="policy_birthdate",
                )

                birth = st.session_state[
                    "policy_birthdate"
                ]

                age = calculate_age(birth)

                age_text = (
                    f"만 {age}세"
                    if age is not None
                    else "생년월일을 선택하세요"
                )

                st.html(f"""
                <div class="policy-age">
                    {escape(age_text)}
                </div>
                """)

            with income_col:
                st.html("""
                <div class="filter-section-label">
                    연소득 (만원)
                </div>
                """)

                with st.container(
                    key="policy-income-row"
                ):
                    min_col, wave_col, max_col = st.columns(
                        [1, 0.15, 1],
                        gap="small",
                        vertical_alignment="center",
                    )

                    with min_col:
                        st.text_input(
                            "최소 연소득",
                            key="policy_income_min_text",
                            placeholder="최소",
                            label_visibility="collapsed",
                        )

                        st.html("""
                        <div class="income-unit">
                            만원 이상
                        </div>
                        """)

                    with wave_col:
                        st.html("""
                        <div class="income-wave">~</div>
                        """)

                    with max_col:
                        st.text_input(
                            "최대 연소득",
                            key="policy_income_max_text",
                            placeholder="최대",
                            label_visibility="collapsed",
                        )

                        st.html("""
                        <div class="income-unit">
                            만원 이하
                        </div>
                        """)

            # 학력
            st.html('<div class="filter-rule"></div>')

            render_chip_group(
                title="학력",
                options=EDUCATION_OPTIONS,
                state_key="policy_education",
                prefix="education",
                multi=False,
                per_row=6,
            )

            # 취업상태
            st.html('<div class="filter-rule"></div>')

            render_chip_group(
                title="취업상태",
                options=EMPLOYMENT_OPTIONS,
                state_key="policy_employment",
                prefix="employment",
                multi=True,
                per_row=5,
            )

            # 특화분야
            st.html('<div class="filter-rule"></div>')

            render_chip_group(
                title="특화분야",
                options=SPECIAL_OPTIONS,
                state_key="policy_special",
                prefix="special",
                multi=True,
                per_row=5,
            )

            # 접수 중 정책
            with st.container(
                key="policy-deadline-box"
            ):
                st.checkbox(
                    "마감임박 (접수 중인 정책만 보기)",
                    key="policy_exclude_closed",
                    help=(
                        "모집 종료로 확인된 정책을 제외합니다. "
                        "마감일을 확인할 수 없는 정책은 유지합니다."
                    ),
                )

        # 필터 하단 버튼
        left, save_col, reset_col, right = st.columns(
            [1.1, 2.3, 1.3, 1.1],
            gap="small",
        )

        with save_col:
            with st.container(
                key="policy_save_condition"
            ):
                st.button(
                    "내 조건 저장하기 ↓",
                    key="save_condition_button",
                    on_click=save_conditions,
                    use_container_width=True,
                )

        with reset_col:
            with st.container(
                key="policy_reset"
            ):
                st.button(
                    "⟳ 초기화",
                    key="reset_filter_button",
                    on_click=reset_filters,
                    use_container_width=True,
                )

    message = st.session_state.pop(
        "filter_message", None
    )

    if message:
        if "저장" in message:
            st.success(message)
        else:
            st.warning(message)

    # 19. 키워드 검색
    search_col, icon_col = st.columns(
        [10, 1],
        gap="small",
        vertical_alignment="bottom",
    )

    with search_col:
        with st.container(
            key="policy_search_box"
        ):
            st.text_input(
                "정책명 또는 키워드",
                key="policy_search_text",
                placeholder="정책명, 키워드로 검색해보세요.",
                label_visibility="collapsed",
            )

    with icon_col:
        with st.container(
            key="policy_search_icon"
        ):
            search_clicked = st.button(
                "⌕",
                key="policy_search_button",
                use_container_width=True,
            )

    # 20. 검색 결과 헤더 / 정렬
    result_col, sort_col = st.columns(
        [4, 1],
        gap="medium",
        vertical_alignment="bottom",
    )

    with sort_col:
        st.selectbox(
            "정렬기준",
            SORT_OPTIONS,
            key="policy_sort",
        )

    # 21. 검색 실행
    if search_clicked:
        filters, filter_error = build_filters()

        if filter_error:
            st.warning(filter_error)
            st.session_state.pop(
                "policy_submitted_filters",
                None,
            )
        else:
            st.session_state[
                "policy_submitted_filters"
            ] = filters.copy()

            st.session_state[
                "policy_visible_count"
            ] = 12

    filters = st.session_state.get(
        "policy_submitted_filters"
    )

    filter_error = None

    if not isinstance(filters, dict):
        filters, filter_error = build_filters()

    if filters is not None:
        filters = filters.copy()
        filters["sort"] = st.session_state[
            "policy_sort"
        ]

        try:
            result_df, diagnostics = search_policies(
                filters
            )
        except Exception as error:
            st.error(
                "정책 데이터를 불러오지 못했습니다. "
                "DB 연결과 데이터 구조를 확인해 주세요."
            )
            st.caption(str(error))

            result_df = pd.DataFrame()
            diagnostics = {
                "db_total": 0,
                "keyword_total": 0,
                "field_total": 0,
                "final_total": 0,
            }
    else:
        result_df = pd.DataFrame()
        diagnostics = {
            "db_total": 0,
            "keyword_total": 0,
            "field_total": 0,
            "final_total": 0,
        }

    with result_col:
        st.html(f"""
        <div class="policy-count">
            총 <span>{len(result_df)}</span>개
            정책정보가 있습니다.
        </div>
        """)

    # 22. 정책 카드
    if result_df.empty:
        if filter_error:
            st.warning(filter_error)
        else:
            st.info(
                "조건에 맞는 정책이 없습니다. "
                "검색어 또는 필터 조건을 변경해 주세요."
            )

    else:
        visible_count = st.session_state[
            "policy_visible_count"
        ]

        visible_df = result_df.head(
            visible_count
        )

        for start in range(
            0, len(visible_df), 3
        ):
            cols = st.columns(
                3, gap="medium"
            )

            batch = visible_df.iloc[
                start:start + 3
            ]

            for col, (index, policy) in zip(
                cols,
                batch.iterrows(),
            ):
                with col:
                    show_policy_card(
                        policy,
                        card_key=f"{start}_{index}",
                    )

        if visible_count < len(result_df):
            with st.container(
                key="policy_load_more"
            ):
                if st.button(
                    "더 많은 정책 보기 ↓",
                    use_container_width=True,
                ):
                    st.session_state[
                        "policy_visible_count"
                    ] += 12

                    st.rerun()

        st.caption(
            f"총 {len(result_df)}건 중 "
            f"{min(visible_count, len(result_df))}건 표시"
        )

    # 23. 내가 선택한 정책들 모아보기
    st.markdown("")

    left, center, right = st.columns(
        [1, 3, 1],
        gap="small",
    )

    with center:
        with st.container(
            key="policy_my_scraps"
        ):
            selected_count = (
                len(get_selected_ids())
                if is_logged_in()
                else 0
            )

            if st.button(
                (
                    "내가 선택한 정책들 모아보기 "
                    f"({selected_count}건) →"
                ),
                key="go_policy_mypage",
                use_container_width=True,
            ):
                if not is_logged_in():
                    st.warning(
                        "로그인 후 정책을 스크랩할 수 있습니다. "
                        "상단 로그인 버튼을 이용해 주세요."
                    )
                else:
                    saved = save_selected()

                    if saved:
                        st.switch_page(
                            "pages/6_마이페이지.py"
                        )

    st.caption(
        "정책별 최종 신청 자격과 모집 일정은 "
        "공식 공고를 확인해 주세요."
    )
