import re
import base64
import hashlib
import json
from datetime import date, datetime
from pathlib import Path
from html import escape, unescape
from urllib.parse import urlparse
from orchestrator.detail import get_detail_summary

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from src.database import get_policies as _load_policies_from_db
from src.agent_search_bridge import run_ai_policy_search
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

@st.cache_data(ttl=60 * 60, show_spinner=False)
def _policies_of_day(day):
    return _load_policies_from_db()


def get_policies():
    """그날 정책 목록을 기억한다.
    - 날짜가 바뀌면(00:00 수집 다음 날) 새로 불러옴
    - 같은 날이라도 1시간마다 한 번은 새로 확인 (수집이 늦게 끝난 경우 대비)"""
    return _policies_of_day(date.today().isoformat())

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
    margin: 45px 0 55px;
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

/* 관심분야 선택 */

[class*="st-key-interest_box_"] button {
    width: 100% !important;
    min-height: 70px !important;

    padding: 7px 4px !important;

    background: #FFFFFF !important;
    border: 1px solid #536B85 !important;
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
    background: #FDECEB !important;
    border: 2px solid #F4403D !important;
}

[class*="st-key-interest_box_"]
button[kind="primary"] p {
    color: #F4403D !important;
    -webkit-text-fill-color: #F4403D !important;
}

[class*="st-key-interest_box_"] button:hover {
    border-color: #F4403D !important;
}


/* 분홍색 필터 패널 */

.st-key-policy-filter-panel {
    position: relative;

    background: #DFE9F1 !important;
    border: none !important;
    border-radius: 17px !important;

    padding: 12px !important;
    margin-top: 13px !important;
    margin-bottom: 10px !important;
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
    color: #F4403D !important;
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
    background: #FDECEB !important;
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
    border-color: #F4403D !important;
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
    color: #F4403D !important;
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

    background: #FDECEB;
    border-radius: 9px;

    color: #F4403D;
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
    border: 1.5px solid #F4403D !important;
}

[class*="st-key-filter_chip_"]
button[kind="primary"] p {
    color: #F4403D !important;
    -webkit-text-fill-color: #F4403D !important;
}


/* 접수 중 정책 체크 */

.st-key-policy-deadline-box {
    background: #F8F8F7 !important;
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
    border-color: #F4403D !important;
}

.st-key-policy-main-area
[data-testid="stCheckbox"]
label:has(input:checked)
> div:first-of-type svg,
.st-key-policy-main-area
[data-testid="stCheckbox"]
label:has(input:checked)
> div:first-of-type svg path {
    stroke: #F4403D !important;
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

    background: #F4403D !important;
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
    border: 1.5px solid #F4403D !important;
    border-radius: 999px !important;

    box-shadow: none !important;
}

.st-key-policy_reset button p {
    color: #222222 !important;
    -webkit-text-fill-color: #222222 !important;

    font-size: 13px !important;
    font-weight: 800 !important;
}



/* 검색창: 입력창과 돋보기 버튼 통합 */

/* 두 요소를 감싸는 영역 */
.st-key-policy_search_combined {
    position: relative !important;
    width: 80% !important;
    margin: 0 auto !important;
}

/* 검색창 바깥 테두리 */
.st-key-policy_search_combined
[data-testid="stTextInputRootElement"] {
    height: 46px !important;
    min-height: 46px !important;
    background: #FFFFFF !important;
    border: 1px solid #DFE9F1 !important;
    border-radius: 999px !important;
    box-shadow: none !important;
}

/* 텍스트 입력칸 */
.st-key-policy_search_combined
[data-testid="stTextInput"] input {
    height: 44px !important;
    min-height: 44px !important;
    width: 100% !important;
    padding: 0 60px 0 18px !important;
    background: #FFFFFF !important;
    border: none !important;
    border-radius: 999px !important;
    box-shadow: none !important;
    outline: none !important;
    font-size: 13px !important;
}

/* 검색창을 클릭했을 때 회청색 테두리 */
.st-key-policy_search_combined
[data-testid="stTextInputRootElement"]:focus-within {
    border-color: #536B85 !important;
    box-shadow: none !important;
    outline: none !important;
}

/* 돋보기 버튼을 검색창 오른쪽 안으로 이동 */
.st-key-policy_search_combined
[data-testid="stElementContainer"]:has(
    [data-testid="stButton"]
) {
    position: absolute !important;
    top: 5px !important;
    right: 6px !important;
    width: 36px !important;
    z-index: 5 !important;
}

/* 돋보기 버튼: 빨간색 원형 */
.st-key-policy_search_combined button {
    width: 36px !important;
    min-width: 36px !important;
    height: 36px !important;
    min-height: 36px !important;

    padding: 0 !important;
    margin: 0 !important;

    background: #F4403D !important;
    border: none !important;
    border-radius: 50% !important;
    box-shadow: none !important;

    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
}

/* 돋보기 기호를 원의 중앙에 정렬 */
.st-key-policy_search_combined button p {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;

    font-size: 25px !important;
    line-height: 1 !important;

    margin: 0 !important;
    padding: 0 !important;
    text-align: center !important;
}

/* 마우스를 올렸을 때 */
.st-key-policy_search_combined button:hover {
    background: #D73836 !important;
    border: none !important;
    box-shadow: none !important;
}

/* 검색 결과 헤더 */

.policy-count {
    color: #191919;
    font-size: 14px;
    font-weight: 850;
}

.policy-count span {
    color: #F4403D;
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
    color: #F4403D;
    background: #FDECEB;
}

.status-close {
    color: #777777;
    background: #EEEEEE;
}

.status-soon {
    color: #F4403D;
    background: #FDECEB;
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

    border: 1.5px solid #F4403D !important;
    border-radius: 10px !important;

    box-shadow: none !important;
}

[class*="st-key-policy_detail_btn_"] button p {
    color: #F4403D !important;
    -webkit-text-fill-color: #F4403D !important;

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
    background-image: url("data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%20viewBox%3D%220%200%2024%2024%22%3E%3Cpath%20fill%3D%22%23F4403D%22%20stroke%3D%22%23F4403D%22%20stroke-width%3D%222%22%20stroke-linecap%3D%22round%22%20stroke-linejoin%3D%22round%22%20d%3D%22M19%2021l-7-4-7%204V5a2%202%200%200%201%202-2h10a2%202%200%200%201%202%202z%22%2F%3E%3C%2Fsvg%3E") !important;
}

/* 마우스를 올렸을 때 */
[class*="st-key-policy_scrap_"] button:hover {
    background: #FDECEB !important;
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

    background: #F4403D !important;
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
    border: 1px solid #F4403D !important;
    border-radius: 10px !important;
}

.st-key-policy_load_more button p {
    color: #F4403D !important;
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


/* CATCHUP_AI_STYLE_FIX_V1 */

/* AI 조건 매칭 실행 버튼 */
.st-key-policy_agent_match_button button {
    background: #F4403D !important;
    background-color: #F4403D !important;
    border: 1px solid #F4403D !important;
    border-radius: 12px !important;
    min-height: 44px !important;
    box-shadow: none !important;
}

.st-key-policy_agent_match_button button p,
.st-key-policy_agent_match_button button span {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    font-weight: 850 !important;
}

.st-key-policy_agent_match_button button:hover {
    background: #D73836 !important;
    border-color: #D73836 !important;
}

/* 정책 카드 펼침 영역 */
[class*="st-key-policy_card_"]
[data-testid="stExpander"] {
    background: #FFFFFF !important;
    border: 1px solid #E5E5E5 !important;
    border-radius: 10px !important;
    overflow: hidden;
}

[class*="st-key-policy_card_"]
[data-testid="stExpander"] details {
    background: #FFFFFF !important;
    color: #222222 !important;
}

[class*="st-key-policy_card_"]
[data-testid="stExpander"] summary {
    background: #FFFFFF !important;
    background-color: #FFFFFF !important;
    color: #222222 !important;
    -webkit-text-fill-color: #222222 !important;
}

[class*="st-key-policy_card_"]
[data-testid="stExpander"] summary:hover {
    background: #FDECEB !important;
}

[class*="st-key-policy_card_"]
[data-testid="stExpander"] summary p,
[class*="st-key-policy_card_"]
[data-testid="stExpander"] summary span,
[class*="st-key-policy_card_"]
[data-testid="stExpander"] summary svg {
    color: #222222 !important;
    -webkit-text-fill-color: #222222 !important;
}

[class*="st-key-policy_card_"]
[data-testid="stExpander"] [data-testid="stExpanderDetails"] {
    background: #FFFFFF !important;
    color: #222222 !important;
}

[class*="st-key-policy_card_"]
[data-testid="stExpander"] [data-testid="stExpanderDetails"] p {
    color: #333333 !important;
    -webkit-text-fill-color: #333333 !important;
}


/* ===== 정책 검색 결과: 참고 이미지형 컴팩트 카드 ===== */
[class*="st-key-policy_card_"] {
    padding: 15px !important;
    min-height: 235px !important;
    border: 1px solid #E1DEDA !important;
    border-radius: 9px !important;
}
.compact-meta { display:flex; align-items:center; gap:6px; min-height:25px; }

/* 정책 카드 신청 상태: 알약형 배지 */
.compact-status {
    display: inline-flex;
    align-items: center;
    justify-content: center;

    min-height: 24px;
    padding: 4px 12px;

    border-radius: 999px;
    font-size: 13px;
    font-weight: 800;
    line-height: 1.2;
    white-space: nowrap;

    color: #FFFFFF !important;
    background: #F4403D !important;
}

/* 상시 · D-Day · D-00 · 접수 중 */
.compact-status.status-open {
    background: #F4403D !important;
    color: #FFFFFF !important;
}

/* 예정 · 확인 필요 */
.compact-status.status-soon {
    background: #536B85 !important;
    color: #FFFFFF !important;
}

/* 마감 */
.compact-status.status-close {
    background: #9A9A9A !important;
    color: #FFFFFF !important;
}


/* 정책 카드 분야: 아이콘만 표시 */
.compact-category {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    background: transparent;
    padding: 0;
    border: none;
    flex-shrink: 0;
}

.compact-category img {
    display: block;
    width: 18px;
    height: 18px;
}
.compact-policy-title { color:#242424; font-weight:850; font-size:16px; line-height:1.4; margin:10px 0 9px; min-height:45px; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
.compact-policy-desc { color:#888; font-size:12px; line-height:1.55; min-height:55px; display:-webkit-box; -webkit-line-clamp:3; -webkit-box-orient:vertical; overflow:hidden; }
.compact-policy-period { color:#292929; font-size:14px; font-weight:800; margin:12px 0 10px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.compact-policy-period span { color:#515151; font-weight:500; font-size:14px; }

/* AI 요약 / 원문 버튼: 청회색 디자인 */
[class*="st-key-policy_compact_ai_"] button,
[class*="st-key-policy_compact_source_"] a,
[class*="st-key-policy_compact_source_"] button {
    width: 100% !important;
    min-height: 37px !important;
    background: #DFE9F1 !important;
    border: 1px solid #536B85 !important;
    border-radius: 8px !important;
    color: #536B85 !important;
    font-weight: 800 !important;
    box-shadow: none !important;
    font-size: 12px !important;
}

/* AI 요약 / 원문 글자: 청회색 + 볼드 */
[class*="st-key-policy_compact_ai_"] button p,
[class*="st-key-policy_compact_source_"] button p,
[class*="st-key-policy_compact_source_"] a p {
    color: #536B85 !important;
    -webkit-text-fill-color: #536B85 !important;
    font-size: 13px !important;
    font-weight: 800 !important;
}

/* 마우스를 올렸을 때 */
[class*="st-key-policy_compact_ai_"] button:hover,
[class*="st-key-policy_compact_source_"] a:hover,
[class*="st-key-policy_compact_source_"] button:hover {
    border-color: #536B85 !important;
    background: #C9D9E6 !important;
}

/* 판정 펼치기를 작은 보조 줄로 취급 */
[class*="st-key-policy_card_"] [data-testid="stExpander"] { border:0 !important; margin:0 0 5px !important; }
[class*="st-key-policy_card_"] [data-testid="stExpander"] summary { padding:4px 0 !important; min-height:26px !important; }
[class*="st-key-policy_card_"] [data-testid="stExpander"] summary p { font-size:11px !important; color:#777 !important; }

/* ===== 검색 조건 영역: 마이페이지 '나의 조건 설정'과 같은 색 ===== */

/* 바깥 회청색 상자 */
.st-key-policy-main-area .st-key-policy-filter-panel {
    background: #DFE9F1 !important;
    border: 1px solid #DFE9F1 !important;
    border-radius: 24px !important;
    padding: 18px !important;
    box-shadow: none !important;
}

/* 안쪽 흰 상자 */
.st-key-policy-main-area .st-key-policy-filter-inner {
    background: #FFFFFF !important;
    border: 1px solid #E3E9EF !important;
    border-radius: 18px !important;
    padding: 22px !important;
    box-shadow: none !important;
}

/* 항목 이름(지역, 학력 등) */
.st-key-policy-main-area .st-key-policy-filter-panel label p,
.st-key-policy-main-area .st-key-policy-filter-panel .filter-section-label {
    color: #1F1A19 !important;
    -webkit-text-fill-color: #1F1A19 !important;
    font-weight: 800 !important;
}

/* 선택창 (지역, 혼인여부) */
.st-key-policy-main-area .st-key-policy-filter-panel [data-baseweb="select"] > div {
    background: #F8F8F7 !important;
    border: 1px solid #E3E9EF !important;
    border-radius: 8px !important;
    box-shadow: none !important;
}

.st-key-policy-main-area .st-key-policy-filter-panel [data-baseweb="select"] svg {
    color: #5E5553 !important;
    fill: #5E5553 !important;
}

/* 입력칸 (생년월일, 연소득): 바깥 테두리 한 줄만 */
.st-key-policy-main-area .st-key-policy-filter-panel [data-baseweb="input"] {
    background: #F8F8F7 !important;
    border: 1px solid #E3E9EF !important;
    border-radius: 8px !important;
    box-shadow: none !important;
}

.st-key-policy-main-area .st-key-policy-filter-panel [data-baseweb="input"] > div,
.st-key-policy-main-area .st-key-policy-filter-panel [data-baseweb="input"] input {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
}

.st-key-policy-main-area .st-key-policy-filter-panel [data-testid="stDateInput"] svg {
    color: #5E5553 !important;
}

/* 나이 안내 (만 OO세) */
.st-key-policy-main-area .policy-age {
    background: #DFE9F1 !important;
    color: #536B85 !important;
}

/* 학력 · 취업상태 · 특화분야 칩 */
.st-key-policy-main-area [class*="st-key-filter_chip_"] button {
    background: #FFFFFF !important;
    border: 1px solid #DFE9F1 !important;
    box-shadow: none !important;
}

.st-key-policy-main-area [class*="st-key-filter_chip_"] button p {
    color: #1F1A19 !important;
    -webkit-text-fill-color: #1F1A19 !important;
    font-weight: 600 !important;
}

.st-key-policy-main-area [class*="st-key-filter_chip_"] button:hover {
    border-color: #536B85 !important;
}

/* 선택된 칩: 회청 바탕 + 회청 테두리 */
/* 학력 · 취업상태 · 특화분야: 선택 시 빨간색 */
.st-key-policy-main-area [class*="st-key-filter_chip_"] button[kind="primary"] {
    background: #FDECEB !important;
    border: 1px solid #F4403D !important;
}

.st-key-policy-main-area [class*="st-key-filter_chip_"] button[kind="primary"] p {
    color: #F4403D !important;
    -webkit-text-fill-color: #F4403D !important;
    font-weight: 700 !important;
}

/* 마감임박 체크 줄 */
.st-key-policy-main-area .st-key-policy-deadline-box {
    background: transparent !important;
    padding: 3px 0 !important;
}

.st-key-policy-main-area .st-key-policy-deadline-box [data-testid="stCheckbox"] label p {
    color: #1F1A19 !important;
    -webkit-text-fill-color: #1F1A19 !important;
}

/* 내 조건 저장하기: 회청 알약 버튼 */
.st-key-policy_save_condition button {
    background: #536B85 !important;
    border: none !important;
    border-radius: 999px !important;
    min-height: 50px !important;
    box-shadow: none !important;
}

.st-key-policy_save_condition button p {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    font-weight: 800 !important;
}

.st-key-policy_save_condition button:hover {
    background: #455A71 !important;
}

/* 초기화: 흰 바탕 + 회청 테두리 */
.st-key-policy_reset button {
    background: #FFFFFF !important;
    border: 1px solid #536B85 !important;
    border-radius: 999px !important;
    min-height: 50px !important;
    box-shadow: none !important;
}

.st-key-policy_reset button p {
    color: #536B85 !important;
    -webkit-text-fill-color: #536B85 !important;
    font-weight: 800 !important;
}

.st-key-policy_reset button:hover {
    background: #EEF3F7 !important;
}


/* ===== 칸 모양 통일: 지역 · 혼인여부 · 생년월일 · 연소득 ===== */

/* 1. 선택창 높이와 테두리 */
.st-key-policy-main-area .st-key-policy-filter-panel
[data-baseweb="select"] > div {
    min-height: 42px !important;
    height: 42px !important;
    background: #FFFFFF !important;
    border: 1px solid #E3E9EF !important;
    border-radius: 8px !important;
    box-shadow: none !important;
}

/* 2. 생년월일과 연소득: 바깥 상자에만 테두리 */
.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stDateInput"] [data-baseweb="input"],

.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stTextInput"] [data-baseweb="input"] {
    height: 42px !important;
    min-height: 42px !important;
    background: #FFFFFF !important;
    border: 1px solid #E3E9EF !important;
    border-radius: 8px !important;
    box-shadow: none !important;
    outline: none !important;
    overflow: hidden !important;
}

/* 3. 실제 입력칸의 중복 테두리 제거 */
.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stTextInput"] input,

.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stDateInput"] input {
    height: 40px !important;
    min-height: 40px !important;
    background: transparent !important;
    border: none !important;
    border-radius: 0 !important;
    box-shadow: none !important;
    outline: none !important;
}


/* 4. 생년월일 입력 영역과 바깥 배경 흰색 통일 */

/* 날짜 입력 영역을 감싸는 모든 부모 div */
.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stDateInput"] div:has(
    [role="group"][aria-label="생년월일"]
) {
    background-color: #FFFFFF !important;
}

/* yyyy-mm-dd 표시 영역 */
.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stDateInput"]
[role="group"][aria-label="생년월일"] {
    background-color: #FFFFFF !important;
}


/* 연도·월·일 각각의 입력 부분 */
.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stDateInput"] [role="spinbutton"] {
    background: transparent !important;
}

/* 5. 달력 아이콘 영역만 연회색 + 정중앙 배치 */
.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stDateInput"] button:has(svg) {
    background: #F8F8F7 !important;
    background-color: #F8F8F7 !important;

    width: 42px !important;
    min-width: 42px !important;
    height: 100% !important;
    min-height: 40px !important;

    display: flex !important;
    align-items: center !important;
    justify-content: center !important;

    padding: 0 !important;
    margin: 0 !important;

    border: none !important;
    border-radius: 0 !important;
    box-shadow: none !important;
}

/* 달력 SVG 중앙 정렬 */
.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stDateInput"] button:has(svg) svg {
    display: block !important;
    margin: auto !important;
}

/* 지역·혼인여부 화살표 영역 크기 통일 */
.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stSelectbox"] button[aria-label="Open"] {
    width: 40px !important;
    min-width: 40px !important;
    height: 40px !important;
    min-height: 40px !important;

    display: flex !important;
    align-items: center !important;
    justify-content: center !important;

    background: #F8F8F7 !important;
    border: none !important;
    border-radius: 0 !important;
    padding: 0 !important;
    margin: 0 !important;
    box-shadow: none !important;
}

/* 화살표 아이콘 중앙 정렬 */
.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stSelectbox"] button[aria-label="Open"] svg {
    display: block !important;
    margin: auto !important;
}

/* 6. 검색 조건 입력칸 테두리 통일 */

/* 지역 · 혼인여부: 기본 상태 */
.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stSelectbox"] [role="group"] {
    border: 1px solid #DFE9F1 !important;
    box-shadow: none !important;
    outline: none !important;
}

/* 지역 · 혼인여부: 선택 중 */
.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stSelectbox"] [role="group"]:focus-within {
    border: 1px solid #536B85 !important;
    box-shadow: none !important;
    outline: none !important;
}


/* 생년월일: 기존 바깥 테두리 색상만 변경 */
.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stDateInput"] div:focus-within {
    border-color: #536B85 !important;
}

/* 생년월일: 연도·월·일 내부 포커스 선 제거 */
.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stDateInput"] [role="group"],
.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stDateInput"] [role="spinbutton"] {
    border: none !important;
    outline: none !important;
    box-shadow: none !important;
}


/* 연소득: 기본 상태 */
.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stTextInput"] [data-baseweb="input"],
.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stTextInput"] [data-testid="stTextInputRootElement"] {
    border: 1px solid #DFE9F1 !important;
    box-shadow: none !important;
    outline: none !important;
}

/* 연소득: 입력 중 */
.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stTextInput"]:focus-within [data-baseweb="input"],
.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stTextInput"]:focus-within [data-testid="stTextInputRootElement"] {
    border-color: #536B85 !important;
    box-shadow: none !important;
    outline: none !important;
}

/* 연소득: 입력창 안쪽 중복 테두리 제거 */
.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stTextInput"] input {
    border: none !important;
    outline: none !important;
    box-shadow: none !important;
}


/* ===== 생년월일 · 연소득 마지막 디자인 정리 ===== */

/* 1. 생년월일 기본 테두리: 연한 회청 */
.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stDateInput"] div:has(
    [role="group"][aria-label="생년월일"]
) {
    border-color: #DFE9F1 !important;
}

/* 생년월일 선택 중: 진한 회청 */
.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stDateInput"] div:focus-within {
    border-color: #536B85 !important;
}

/* 2. 연소득 입력칸 배경 흰색 */
.st-key-policy-main-area .st-key-policy-income-row
[data-testid="stTextInputRootElement"],
.st-key-policy-main-area .st-key-policy-income-row
[data-baseweb="input"],
.st-key-policy-main-area .st-key-policy-income-row
[data-testid="stTextInput"] input {
    background: #FFFFFF !important;
    background-color: #FFFFFF !important;
}

/* 3. 연소득의 Press Enter to apply 안내 숨기기 */
.st-key-policy-income-row
[data-testid="InputInstructions"] {
    display: none !important;
}


/* 4. 연소득 제목 높이 및 여백 통일 */
.st-key-policy-main-area .st-key-policy-filter-panel
.filter-section-label {
    height: auto !important;
    min-height: 0 !important;

    margin: 0 0 2px !important;
    padding: 0 !important;

    line-height: 20px !important;
}

/* 5. 지역 · 혼인여부 · 생년월일 · 연소득 높이 통일 */
.st-key-policy-main-area .st-key-policy-filter-panel
[data-baseweb="select"] > div,

.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stDateInput"] [data-baseweb="input"],

.st-key-policy-main-area .st-key-policy-filter-panel
[data-testid="stTextInput"] [data-baseweb="input"] {
    height: 42px !important;
    min-height: 42px !important;
    box-sizing: border-box !important;
}

/* AI 요약 펼침: 항목 이름 + 내용 표 형식 */
.ai-section {
    margin: 6px 0 4px;
    color: #1F1A19;
    font-size: 13px;
    font-weight: 800;
}

.ai-row {
    display: flex;
    gap: 10px;
    padding: 6px 0;
    border-bottom: 1px solid #EEF1F4;
    font-size: 12px;
    line-height: 1.55;
}

.ai-label {
    flex: 0 0 56px;
    color: #536B85;
    font-weight: 700;
}

.ai-value {
    flex: 1;
    color: #1F1A19;
    word-break: keep-all;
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

# Supabase에 저장한 나의 조건 자동 불러오기
def sync_saved_policy_preferences():
    """
    마이페이지에서 저장한 조건을 현재 맞춤정책 검색 필터에 적용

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

    # 로그아웃 또는 다른 사용자 로그인
    if previous_user != current_user:

        # 이전 계정의 필터를 유지하지 않음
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

    # 저장된 사용자 조건 조회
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

    # 변경되지 않았다면 사용자가 검색 화면에서 일시적으로 수정한 필터를 그대로 유지
    if previous_version == version:
        return

    # DB 값을 기존 검색 페이지 세션 키로 변환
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

        # '전체', '제한없음'과 다른 옵션이 동시에 선택되지 않도록 정리
        if (
            default in valid_values
            and len(valid_values) > 1
        ):
            valid_values.remove(default)

        st.session_state[key] = (
            valid_values or [default]
        )

    # 기존에 실행했던 검색 조건은 초기화하여 새로운 저장 조건이 실제 검색에 반영되도록 함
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

                label = option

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

    # 기존 검색 페이지 상태는 유지 - DB 저장이 성공한 뒤 최종 확정
    saved_filters = filters.copy()

    if is_logged_in():
        try:
            # 기존 build_filters()의 키 이름을 Supabase 저장 함수의 입력 형식으로 변환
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

            # 이번에 저장한 버전을 동기화 기록에 반영 - 현재 화면의 입력값을 불필요하게 덮어쓰지 않음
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

        st.toast(
        st.session_state["bookmark_save_error"],
        icon="⚠️"
        )

    else:
        # 추가: 성공하면 이전 오류 메시지 삭제
        st.session_state.pop("bookmark_save_error", None)

# Summary Agent가 Supabase에 저장한 결과 조회

@st.cache_data(ttl=300, show_spinner=False)
def load_policy_ai_summary(policy_id):
    """
    policies.summary 조회.

    카드와 상세정보가 같은 데이터를 사용한다.
    5분간 조회 결과를 캐시하여 반복 호출을 줄인다.

    읽기 전용이므로 요약을 새로 생성하거나
    DB에 저장하지 않는다.
    """

    if not policy_id:
        return {}

    from src.supabase_client import get_supabase

    try:
        response = (
            get_supabase()
            .table("policies")
            .select("summary")
            .eq("policy_id", str(policy_id))
            .limit(1)
            .execute()
        )

        rows = response.data or []

        if not rows:
            return {}

        summary = rows[0].get("summary") or {}

        # Supabase 컬럼이 text로 저장된 JSON인 경우도 처리
        if isinstance(summary, str):
            try:
                summary = json.loads(summary)
            except (ValueError, TypeError):
                return {}

        return summary if isinstance(summary, dict) else {}

    except Exception:
        # 요약 조회에 실패하더라도 기존 정책 카드와 상세정보는 정상 표시
        return {}

def summary_display_text(value):
    """문자열 외 데이터가 그대로 JSON으로 출력되지 않도록 한다."""

    if value is None:
        return ""

    if isinstance(value, str):
        return value.strip()

    if isinstance(value, (list, tuple)):
        return ", ".join(
            str(item).strip()
            for item in value
            if item is not None and str(item).strip()
        )

    if isinstance(value, dict):
        return ", ".join(
            f"{key}: {summary_display_text(item)}"
            for key, item in value.items()
            if summary_display_text(item)
        )

    return str(value).strip()


# 14. 정책 카드 (간결형 2버튼 레이아웃)
def policy_source_url(data):
    """정책 레코드에 존재하는 공식 원문 URL만 사용한다."""
    fields = (
        "source_url", "original_url", "official_url", "policy_url",
        "detail_url", "reference_url", "source_link", "detail_link",
        "policy_link", "url", "link", "application_url", "apply_url",
        "사이트링크", "참고사이트", "원문URL", "원문링크", "상세URL",
    )
    for key in fields:
        value = safe_url(data.get(key))
        if value:
            return value
    return None

def card_period_and_badge(data):
    """카드 배지(5가지)와 신청기간 문구. 수집 에이전트가 정리한 apply_type 과 신청 시작·마감일로 계산한다.
    배지: 마감 / 상시 / D-N(당일 D-DAY) / 예정 / 확인필요"""
    kind = text_value(data.get("apply_type")) or None
    start = text_value(data.get("application_start"))[:10] or None
    end = text_value(data.get("application_end"))[:10] or None
    today_text = date.today().isoformat()

    if kind == "마감" or (end and end < today_text):
        badge = "마감"
    elif kind == "상시":
        badge = "상시"
    elif kind == "예정" or (start and start > today_text):
        badge = "예정"
    elif end:
        try:
            days = (date.fromisoformat(end) - date.today()).days
            badge = "D-DAY" if days == 0 else f"D-{days}"
        except ValueError:
            badge = "확인필요"
    elif kind == "기간":
        badge = "상시"                      # 시작일만 있고 마감일 없이 접수 중
    else:
        badge = "확인필요"                  # 운영중(운영기간만 있음) 포함

    dot = lambda value: value.replace("-", ".")
    if kind == "상시":
        label = "상시"
    elif end:
        label = f"~ {dot(end)}"
    elif start:
        label = f"{dot(start)} ~"
    elif kind == "예정":
        label = "모집 예정"
    elif kind == "운영중":
        label = "운영 중 · 공고 확인"
    elif kind == "마감":
        label = "마감"
    else:
        label = "공고 확인 필요"
    return badge, label


def show_policy_card(policy, card_key):
    data = policy.to_dict()
    policy_id = text_value(data.get("policy_id"))
    name = text_value(data.get("policy_name"), "정책명 확인 필요")
    category = text_value(data.get("category"), "분야 미확인")
    support = text_value(data.get("support_content"), "지원 내용 확인 필요")
    status = text_value(data.get("신청 상태"), "확인 필요")
    period = text_value(data.get("application_period_text"), "공식 공고 확인 필요")
    deadline = data.get("_deadline")

    # 배지·신청기간: 수집 에이전트가 정리한 신청 유형(apply_type)과 날짜로 계산
    status_name, period_label = card_period_and_badge(data)

    if status_name in ("상시", "D-DAY") or re.fullmatch(r"D-\d+", status_name):
        status_class = "status-open"
    elif status_name == "마감":
        status_class = "status-close"
    else:
        status_class = "status-soon"

    saved_summary = load_policy_ai_summary(policy_id)
    one_liner = summary_display_text(saved_summary.get("한줄요약"))
    # 요약이 없다면 원문 일부만 미리보기로 사용 (AI 생성으로 표시하지 않음)
    preview = one_liner or support
    # HTML 기호(&amp; &middot; 등)를 원래 글자로, 목록 기호(- ▪ ○ • ※ 등)는 지우기
    name = unescape(unescape(name))
    preview = unescape(unescape(preview))
    preview = re.sub(r"(^|\s)(?:[-*▪▫■□◆◇●○◦•※▶▷►]+\s*)+", " ", preview)
    preview = re.sub(r"\s+", " ", preview).strip()
    if len(preview) > 100:
        preview = preview[:100].rstrip() + "…"

    source_url = policy_source_url(data)

    # 기존 관심 분야 아이콘을 정책 카드에서도 사용
    category_icon = interest_icon_key(category)
    category_icon_url = interest_icon_uri(
        INTEREST_ICON_PATHS[category_icon],
        "#536B85",
    )

    with st.container(key=f"policy_card_{card_key}", border=False):
        # 상단: 모집 상태 + 분야 + 북마크
        status_col, scrap_col = st.columns([4, 1], vertical_alignment="center")
        with status_col:
            st.html(
                f'<div class="compact-meta">'
                f'<span class="compact-status {status_class}">{escape(status_name)}</span>'
                f'<span class="compact-category" title="{escape(category, quote=True)}">'
                f'<img src="{category_icon_url}" alt="{escape(category, quote=True)}">'
                f'</span>'
                f'</div>'
            )
        with scrap_col:
            if policy_id:
                hashed = hashlib.sha256(policy_id.encode("utf-8")).hexdigest()[:20]
                saved_ids = set(get_selected_ids())
                with st.container(key=f"policy_scrap_{card_key}"):
                    st.button(
                        "북마크",
                        key=f"policy_bookmark_{hashed}",
                        type="primary" if policy_id in saved_ids else "secondary",
                        disabled=not is_logged_in(),
                        on_click=update_scrap,
                        args=(policy_id,),
                        help="관심 정책 저장" if is_logged_in() else "로그인이 필요합니다",
                    )

        st.html(f'<div class="compact-policy-title">{escape(name)}</div>')
        st.html(f'<div class="compact-policy-desc">{escape(preview)}</div>')
        st.html(
            f'<div class="compact-policy-period">신청기간 '
            f'<span>{escape(period_label)}</span></div>'
        )

        # 하단 2개 버튼: 카드 내부 AI 요약 펼치기 / 공식 원문 링크
        # 정책 ID 기준으로 상태를 유지하므로 정렬/더보기에도 안정적으로 동작
        # 모든 정책 카드가 하나의 열림 상태를 공유
        ai_panel_id = str(policy_id or card_key)
        ai_open = (
            st.session_state.get("policy_open_ai_card") == ai_panel_id
        )

        ai_col, original_col = st.columns(2, gap="small")
        with ai_col:
            with st.container(key=f"policy_compact_ai_{card_key}"):
                if st.button(
                    "AI 요약 ▲" if ai_open else "AI 요약 ▼",
                    key=f"summary_button_{card_key}",
                    use_container_width=True,
                ):
                    st.session_state["policy_open_ai_card"] = (
                        None if ai_open else ai_panel_id
                    )
                    st.rerun()

        with original_col:
            with st.container(key=f"policy_compact_source_{card_key}"):
                if source_url:
                    st.link_button("원문", source_url, use_container_width=True)
                else:
                    st.button(
                        "원문 없음", key=f"no_source_{card_key}",
                        disabled=True, use_container_width=True,
                        help="정책 데이터에 공식 원문 주소가 없습니다.",
                    )

        # 버튼 아래에서만 펼쳐진다 - 별도 페이지로 이동하지 않음
        if st.session_state.get("policy_open_ai_card") == ai_panel_id:

            # 저장된 요약이 없을 때만 Summary Agent 실행
            if policy_id and not saved_summary.get("지원내용"):
                from src.agents_gayeong.summary_agent import summarize_detail

                with st.spinner("AI가 정책 내용을 요약하고 있어요..."):
                    result = summarize_detail(policy_id)
                    

                if result.get("status") == "success":
                    saved_summary = result["data"]["summary"] or {}
                else:
                    st.warning("AI 요약을 생성하지 못했습니다.")

            with st.container(key=f"policy_ai_panel_{card_key}", border=False):
                support_summary = saved_summary.get("지원내용") or {}
                qualification_summary = saved_summary.get("지원자격") or {}
                if not isinstance(support_summary, dict):
                    support_summary = {}
                if not isinstance(qualification_summary, dict):
                    qualification_summary = {}

                def clean(value, limit):
                    value = unescape(unescape(summary_display_text(value)))
                    value = re.sub(r"(^|\s)(?:[-*▪▫■□◆◇●○◦•※▶▷►]+\s*)+", " ", value)
                    value = re.sub(r"\s+", " ", value).strip()
                    return value[:limit].rstrip() + ("…" if len(value) > limit else "")

                def rows(items):
                    return "".join(
                        f'<div class="ai-row"><span class="ai-label">{escape(label)}</span>'
                        f'<span class="ai-value">{escape(value or "공고 확인 필요")}</span></div>'
                        for label, value in items
                    )

                target = clean(support_summary.get("대상"), 200)
                content = clean(support_summary.get("내용"), 200)
                if not content and support != "지원 내용 확인 필요":
                    content = clean(support, 200)

                st.html(
                    '<div class="ai-section">지원내용</div>'
                    + rows([("대상", target), ("내용", content)])
                    + '<div class="ai-section">지원자격</div>'
                    + rows([(label, clean(qualification_summary.get(label), 160))
                            for label in ("연령", "혼인여부", "거주지역", "소득", "취업상태")])
                )
                st.caption("AI 요약은 참고 정보입니다. 지원 조건은 공식 원문에서 최종 확인해 주세요.")

def agent_results_to_dataframe(agent_items, sort_option):
    """
    Matching Agent 결과를 기존 정책 카드에 전달한다.

    정책 선택 및 자격 판정:
        Matching Agent 결과만 사용

    get_policies():
        정책 카드에 표시할 텍스트와 URL 조회용

    기존 search_policies()는 사용하지 않는다.
    """

    if not agent_items:
        return pd.DataFrame()

    raw = get_policies()

    if isinstance(raw, pd.DataFrame):
        raw = raw.to_dict(orient="records")

    policy_lookup = {
        str(policy.get("policy_id")): policy
        for policy in (raw or [])
        if policy.get("policy_id") is not None
    }

    today = date.today()
    rows = []

    for position, item in enumerate(agent_items):

        if not isinstance(item, dict):
            continue

        judgement = str(
            item.get("judgement") or ""
        ).replace(" ", "")

        if judgement not in ("충족", "확인필요"):
            continue

        policy_id = item.get("policy_id")

        if policy_id is None:
            continue

        policy_id = str(policy_id)

        original = policy_lookup.get(policy_id)

        if original is None:
            # Agent에서 검색했지만 카드 데이터가 없는 경우 - 임의의 정책 정보를 만들지 않음
            continue

        policy = original.copy()

        # 카드 디자인이 사용하는 신청 상태 계산
        try:
            status_review = review_application_status(
                policy,
                today=today,
            )

            apply_status = status_review.get(
                "status", "확인 필요"
            )

            apply_badge = status_review.get(
                "badge", "확인필요"
            )

        except Exception:
            apply_status = "확인 필요"

        deadline = get_deadline(policy)
        published = get_published_date(policy)

        policy["신청 상태"] = apply_status
        policy["신청 배지"] = apply_badge
        policy["_deadline"] = deadline
        policy["_published"] = published

        # 자격 판정과 사유는 Agent 결과를 그대로 사용
        policy["_agent_match"] = item
        policy["_agent_priority"] = (
            0 if judgement == "충족" else 1
        )
        policy["_agent_order"] = position

        policy["_latest_rank"] = (
            -published.toordinal()
            if isinstance(published, date)
            else float("inf")
        )

        policy["_deadline_rank"] = (
            deadline.toordinal()
            if (
                isinstance(deadline, date)
                and deadline >= today
            )
            else float("inf")
        )

        rows.append(policy)

    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame(rows)

    # 중복 정책 제거
    df = df.drop_duplicates(
        subset=["policy_id"],
        keep="first",
    )

    # 사용자 정렬 기준 유지 - 판정 결과는 충족 → 확인필요 순서
    if sort_option == "마감임박순":
        sort_columns = [
            "_agent_priority",
            "_deadline_rank",
            "_agent_order",
        ]

    elif sort_option == "최신순":
        sort_columns = [
            "_agent_priority",
            "_latest_rank",
            "_agent_order",
        ]

    else:
        # 관련도순: Matching Agent 반환 순서 우선
        sort_columns = [
            "_agent_priority",
            "_agent_order",
        ]

    df = df.sort_values(
        sort_columns,
        kind="stable",
    )

    return df.reset_index(drop=True)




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
    padding-top: 82px !important;
}

[data-testid="stElementContainer"]:has(style),
.element-container:has(style) {
    display: none !important;
}

/* 상단바를 화면 맨 위에 고정 */
.st-key-policy-original-navbar {
    position: fixed !important;
    top: 0 !important;
    left: 8vw !important;
    right: auto !important;
    width: 84vw !important;
    max-width: 84vw !important;
    box-sizing: border-box !important;
    z-index: 100000 !important;
    background: #FFFFFF !important;
}

/* AI 요약 펼침: 테두리 대신 연한 회색 배경 */
[class*="st-key-policy_ai_panel_"] {
    background: #F8F8F7 !important;
    border-radius: 10px !important;
    padding: 10px 12px !important;
}

/* 마지막 줄은 밑줄 없이 */
[class*="st-key-policy_ai_panel_"] .ai-row:last-child {
    border-bottom: none;
}

/* 안내 메시지(초록 성공·노랑 경고) → 마이페이지 회청 계열 */
.st-key-policy-main-area [data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]),
.st-key-policy-main-area [data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) {
    background: #DFE9F1 !important;
    border-radius: 14px !important;
}

.st-key-policy-main-area [data-testid="stAlertContentSuccess"] p,
.st-key-policy-main-area [data-testid="stAlertContentWarning"] p {
    color: #536B85 !important;
    -webkit-text-fill-color: #536B85 !important;
    font-weight: 700 !important;
}

.st-key-policy-main-area [data-testid="stAlertContentSuccess"] svg,
.st-key-policy-main-area [data-testid="stAlertContentWarning"] svg {
    color: #536B85 !important;
    fill: #536B85 !important;
}

/* 카드 한 줄 요약: 글자만 키우고 상자 높이는 그대로 */
.compact-policy-desc {
    font-size: 15px !important;
    line-height: 1.3 !important;
    height: 58px !important;
    min-height: 58px !important;
    -webkit-line-clamp: 3 !important;
    color: #5E5553 !important;
}

/* ===== 검색창: 돋보기를 입력칸 안으로 ===== */

/* 입력칸과 버튼 사이 간격 없애기 */
[data-testid="stHorizontalBlock"]:has(.st-key-policy_search_box) {
    gap: 0 !important;
    align-items: center !important;
}

/* 버튼 칸을 입력칸 오른쪽 안쪽으로 겹치기 */
[data-testid="stColumn"]:has(.st-key-policy_search_icon) {
    flex: 0 0 48px !important;
    width: 48px !important;
    min-width: 48px !important;
    margin-left: -52px !important;
    position: relative !important;
    z-index: 2 !important;
}

/* 입력칸: 바깥 테두리·그림자 없애고 한 겹만 */
.st-key-policy_search_box [data-baseweb="input"],
.st-key-policy_search_box [data-baseweb="base-input"],
.st-key-policy_search_box [data-testid="stTextInputRootElement"] {
    border: none !important;
    box-shadow: none !important;
    background: transparent !important;
}

.st-key-policy_search_box [data-testid="stTextInput"] input {
    padding-right: 52px !important;
    box-shadow: none !important;
}

/* 돋보기 버튼: 배경 없이 아이콘만 */
.st-key-policy_search_icon button {
    width: 40px !important;
    min-height: 36px !important;
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
}

.st-key-policy_search_icon button p {
    color: #F4403D !important;
    -webkit-text-fill-color: #F4403D !important;
    font-size: 20px !important;
}

.st-key-policy_search_icon button:hover {
    background: #FDECEB !important;
    border-radius: 999px !important;
}

</style>
""")


# 15. 기존 공통 상단바 (JS로 화면 맨 위에 고정)
with st.container(key="policy-original-navbar"):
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

    # 17. 관심 분야 (마이페이지와 같은 선형 아이콘)
    INTEREST_ICON_PATHS = {
        "all": '<rect x="3" y="3" width="7" height="7" rx="1.5"></rect>'
               '<rect x="14" y="3" width="7" height="7" rx="1.5"></rect>'
               '<rect x="3" y="14" width="7" height="7" rx="1.5"></rect>'
               '<rect x="14" y="14" width="7" height="7" rx="1.5"></rect>',
        "work": '<rect x="2" y="7" width="20" height="14" rx="2"></rect>'
                '<path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"></path>',
        "house": '<path d="M3 10l9-7 9 7v10a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"></path>',
        "edu": '<path d="M22 10L12 5 2 10l10 5 10-5z"></path>'
               '<path d="M6 12v5c3 3 9 3 12 0v-5"></path>',
        "won": '<circle cx="12" cy="12" r="9"></circle>'
               '<path d="M7.5 8.5l1.8 7 2.7-6 2.7 6 1.8-7M6.8 11.5h10.4"></path>',
        "people": '<circle cx="9" cy="7" r="4"></circle>'
                  '<path d="M3 21v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2"></path>'
                  '<path d="M16 3.1a4 4 0 0 1 0 7.8"></path>'
                  '<path d="M21 21v-2a4 4 0 0 0-3-3.9"></path>',
    }

    def interest_icon_key(name):
        """분야 이름으로 아이콘 고르기 (마이페이지 category_icon 과 같은 기준)"""
        if name == "전체":
            return "all"
        if "일자리" in name:
            return "work"
        if "주거" in name:
            return "house"
        if "교육" in name:
            return "edu"
        if any(word in name for word in ("금융", "복지", "문화")):
            return "won"
        return "people"

    def interest_icon_uri(paths, color):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
            f'fill="none" stroke="{color}" stroke-width="1.8" '
            'stroke-linecap="round" stroke-linejoin="round">'
            f'{paths}</svg>'
        )
        return "data:image/svg+xml;base64," + base64.b64encode(
            svg.encode("utf-8")
        ).decode("ascii")

    # 버튼마다 아이콘 그림을 CSS 로 붙인다 (선택 전 536B85, 선택 후 F4403D)
    icon_css = [
        '[class*="st-key-interest_box_"] button {'
        ' flex-direction: column !important; gap: 6px !important; }',
        '[class*="st-key-interest_box_"] button::before {'
        ' content: ""; display: block; width: 26px; height: 26px;'
        ' margin: 0 auto; background-size: contain;'
        ' background-repeat: no-repeat; background-position: center; }',
    ]

    for index, interest in enumerate(INTERESTS):
        paths = INTEREST_ICON_PATHS[interest_icon_key(interest)]
        icon_css.append(
            f'.st-key-interest_box_{index} button::before '
            f'{{ background-image: url("{interest_icon_uri(paths, "#536B85")}"); }}'
        )
        icon_css.append(
            f'.st-key-interest_box_{index} button[kind="primary"]::before '
            f'{{ background-image: url("{interest_icon_uri(paths, "#F4403D")}"); }}'
        )

    st.html("<style>" + "".join(icon_css) + "</style>")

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

            with st.container(
                key=f"interest_box_{index}"
            ):
                st.button(
                    interest,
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
                    "마감 제외 (접수 중인 정책만 보기)",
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

    # 스크랩 저장 실패 시 화면에 오류 메시지 출력
    bookmark_error = st.session_state.pop(
        "bookmark_save_error", None
    )

    if bookmark_error:
        st.error(bookmark_error, icon="⚠️")



    # 19. 키워드 검색 - 검색창 안에 돋보기 배치
    with st.container(key="policy_search_combined"):

        st.text_input(
            "정책명 또는 키워드",
            key="policy_search_text",
            placeholder="정책명, 키워드로 검색해보세요.",
            label_visibility="collapsed",
        )

        search_clicked = st.button(
            ":material/search:",
            key="policy_search_button",
            help="정책 검색",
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
            label_visibility="collapsed",
        )

    # 21. 검색 실행 - Orchestrator + Matching Agent

    # 검색 버튼을 클릭한 경우에만 새 입력값 확정
    if search_clicked:
        submitted, filter_error = build_filters()

        if filter_error:
            st.warning(filter_error)

        else:
            st.session_state[
                "policy_submitted_filters"
            ] = submitted.copy()

            st.session_state[
                "policy_visible_count"
            ] = 12

    # 첫 방문 또는 저장 조건 자동 불러오기 시 현재 화면의 입력 조건으로 최초 검색
    submitted_filters = st.session_state.get(
        "policy_submitted_filters"
    )

    if not isinstance(submitted_filters, dict):
        submitted_filters, filter_error = build_filters()

        if filter_error:
            submitted_filters = None
            st.warning(filter_error)

        else:
            st.session_state[
                "policy_submitted_filters"
            ] = submitted_filters.copy()

    # 정렬은 Agent 재실행 없이 화면에서만 반영
    sort_option = st.session_state["policy_sort"]

    # 정렬을 제외한 검색 입력값으로 캐시 키 생성
    matching_signature = None

    if submitted_filters is not None:
        matching_input = submitted_filters.copy()
        matching_input.pop("sort", None)

        matching_signature = hashlib.sha256(
            json.dumps(
                {
                    "filters": matching_input,
                    "owner": st.session_state.get(
                        "cu_user_id"
                    ),
                },
                ensure_ascii=False,
                sort_keys=True,
                default=str,
            ).encode("utf-8")
        ).hexdigest()

    matching_cache = st.session_state.get(
        "policy_orchestrator_search_cache"
    )

    # 사용자 / 검색 조건이 달라진 경우에만 재실행
    needs_search = (
        submitted_filters is not None
        and (
            not isinstance(matching_cache, dict)
            or matching_cache.get("signature")
            != matching_signature
        )
    )

    if needs_search:
        with st.spinner(
            "AI Agent가 정책을 검색하고 조건을 확인하고 있어요..."
        ):
            try:
                current_user_id = get_current_user_id()

                response = run_ai_policy_search(
                    submitted_filters,
                    user_id=current_user_id,
                )

                status = response.get(
                    "status", "failed"
                )

                if status == "failed":
                    raise RuntimeError(
                        response.get("message")
                        or "Orchestrator 검색 실패"
                    )

                data = response.get("data") or {}

                matching_cache = {
                    "signature": matching_signature,
                    "status": status,
                    "results": data.get("results") or [],
                    "message": response.get("message") or "",
                }

                st.session_state[
                    "policy_orchestrator_search_cache"
                ] = matching_cache

            except Exception as error:
                matching_cache = {
                    "signature": matching_signature,
                    "status": "failed",
                    "results": [],
                    "message": str(error),
                }

                st.session_state[
                    "policy_orchestrator_search_cache"
                ] = matching_cache

    # Orchestrator 결과만으로 정책 카드 목록 생성
    result_df = pd.DataFrame()
    filter_error = None

    if submitted_filters is not None:

        if (
            isinstance(matching_cache, dict)
            and matching_cache.get("signature")
            == matching_signature
        ):
            if matching_cache.get("status") == "failed":
                st.error(
                    "Agent 검색에 실패했습니다. "
                    + matching_cache.get("message", "")
                )

            else:
                try:
                    result_df = agent_results_to_dataframe(
                        matching_cache.get("results") or [],
                        sort_option,
                    )

                except Exception as error:
                    st.error(
                        "Agent 검색 결과를 카드로 표시하지 "
                        f"못했습니다: {error}"
                    )

    # 결과 헤더·기존 정책 카드·북마크·더보기는 아래 원본 코드를 그대로 사용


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

