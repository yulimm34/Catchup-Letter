import base64
import calendar
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import urlparse

import streamlit as st

from src.navbar import render_navbar
from src.user_preferences import (
    get_current_user_id,
    get_user_preferences,
    save_user_preferences,
)
from src.supabase_client import get_supabase

from src.newsletter_preferences import (
    get_newsletter_preferences,
    save_newsletter_preferences,
    DEFAULT_NEWSLETTER_SETTINGS,
)

from src.database import get_policies
from src.scrap_store import (
    is_logged_in,
    get_saved_ids,
    remove_saved,
)


# 1. 페이지 설정
st.set_page_config(
    page_title="마이페이지 | CATCH UP",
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


# 2. 마이페이지 CSS (확정 시안 기준)
PAGE_CSS = """
<style>

/* 기본 화면 */

.stApp {
    background: #FFFFFF !important;
    color: #1F1A19 !important;
}

[data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"],
[data-testid="stExpandSidebarButton"],
[data-testid="stHeader"],
[data-testid="stDecoration"] {
    display: none !important;
}

/* 본문 너비: 메인페이지(app.py)와 동일하게 상단바를 가로로 꽉 채움 */
.block-container {
    max-width: 100% !important;
    padding-left: 8vw !important;
    padding-right: 8vw !important;
    padding-top: 0px !important;
    padding-bottom: 56px !important;
}

.st-key-catchup_mypage {
    max-width: 1152px;
    margin: 0 auto;
}

/* 마이페이지의 모든 상자·버튼 그림자 제거 */
.st-key-catchup_mypage [data-testid="stVerticalBlockBorderWrapper"],
.st-key-catchup_mypage [data-testid="stVerticalBlock"],
.st-key-catchup_mypage button,
.st-key-catchup_mypage button:hover,
.st-key-catchup_mypage button:focus,
.st-key-catchup_mypage button:active,
.st-key-catchup_mypage [data-baseweb="input"],
.st-key-catchup_mypage [data-baseweb="select"] > div {
    box-shadow: none !important;
}


/* 마이페이지 헤더 + 고양이 */

.mypage-header {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    padding: 24px 0 8px;
}

.mypage-header h1 {
    margin: 0 0 10px;
    color: #1F1A19;
    font-size: 40px;
    font-weight: 900;
    letter-spacing: -1px;
}

.mypage-header p {
    margin: 0;
    color: #5E5553;
    font-size: 16px;
    line-height: 1.6;
}

.mypage-mascot {
    flex-shrink: 0;
    width: 220px;
    max-width: 40vw;
}

.mypage-mascot svg {
    display: block;
    width: 100%;
    height: auto;
}


/* 상단 탭 버튼 */

[class*="st-key-mypage_tab_"] button {
    width: 100% !important;
    min-height: 60px !important;
    background: #FFFFFF !important;
    border: 1px solid #F0E4E1 !important;
    border-radius: 16px !important;
    box-shadow: none !important;
}

[class*="st-key-mypage_tab_"] button p,
[class*="st-key-mypage_tab_"] button [data-testid="stIconMaterial"] {
    color: #1F1A19 !important;
    -webkit-text-fill-color: #1F1A19 !important;
    font-size: 16px !important;
    font-weight: 700 !important;
}

[class*="st-key-mypage_tab_"] button[kind="primary"] {
    background: #FDECEB !important;
    border: 2px solid #F4403D !important;
    box-shadow: none !important;
}

[class*="st-key-mypage_tab_"] button[kind="primary"] p,
[class*="st-key-mypage_tab_"] button[kind="primary"] [data-testid="stIconMaterial"] {
    color: #F4403D !important;
    -webkit-text-fill-color: #F4403D !important;
}

[class*="st-key-mypage_tab_"] button:hover {
    border-color: #F4403D !important;
}


/* 공통 카드 */

.st-key-mypage_scrap_box,
.st-key-mypage_calendar_box,
.st-key-mypage_schedule_box {
    background: #FFFFFF !important;
    border: 1px solid #F0E4E1 !important;
    border-radius: 24px !important;
    padding: 28px !important;
    box-shadow: none;
}

.st-key-mypage_calendar_box,
.st-key-mypage_schedule_box {
    padding: 24px !important;
}

.st-key-mypage_schedule_box {
    margin-top: 8px;
}

.cu-card-title {
    display: flex;
    align-items: center;
    gap: 10px;
    margin: 0;
    color: #1F1A19;
    font-size: 22px;
    font-weight: 900;
}

.cu-card-title.small {
    font-size: 20px;
}

.cu-card-title svg {
    flex-shrink: 0;
}

.cu-count {
    color: #F4403D;
    font-size: 18px;
    font-weight: 700;
}

.cu-card-sub {
    margin: 4px 0 0;
    color: #5E5553;
    font-size: 14px;
}


/* 빈 상태 */

.mypage-empty {
    min-height: 320px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 10px;
    padding: 20px;
    text-align: center;
    background: #FFFDFD;
    border: 1px dashed #F0DDDF;
    border-radius: 18px;
}

.mypage-empty strong {
    color: #1F1A19;
    font-size: 17px;
    font-weight: 700;
}

.mypage-empty p {
    margin: 0;
    color: #5E5553;
    font-size: 14px;
    line-height: 1.7;
}


/* 내 정책함: 정책 한 줄 */

[class*="st-key-mypage_saved_item_"] {
    position: relative;
    background: #FFFFFF !important;
    border: 1.5px solid #F0E4E1 !important;
    border-radius: 18px !important;
    padding: 16px !important;
}

[class*="st-key-mypage_saved_item_"]:hover {
    border-color: #F3B5B8 !important;
}

/* 카드 전체를 덮는 투명 '선택' 버튼 */
[class*="st-key-mypage_pick_"] {
    position: absolute !important;
    inset: 0 !important;
    z-index: 1;
    width: auto !important;
    margin: 0 !important;
}

[class*="st-key-mypage_pick_"] div,
[class*="st-key-mypage_pick_"] button {
    width: 100% !important;
    height: 100% !important;
}

[class*="st-key-mypage_pick_"] button {
    opacity: 0;
    cursor: pointer;
    border: 0 !important;
    background: transparent !important;
}

/* 키보드로 선택할 때 카드에 테두리 표시 */
[class*="st-key-mypage_saved_item_"]:has([class*="st-key-mypage_pick_"] button:focus-visible) {
    outline: 3px solid #F4403D;
    outline-offset: 2px;
}

/* 스크랩 해제·공고 보기 아이콘 버튼 (선택 버튼보다 위) */
[class*="st-key-mypage_actions_"] {
    position: relative;
    z-index: 2;
    gap: 4px !important;
    align-items: center;
}

[class*="st-key-mypage_actions_"] button,
[class*="st-key-mypage_actions_"] a {
    width: 44px !important;
    min-height: 44px !important;
    padding: 0 !important;
    background: transparent !important;
    border: 0 !important;
    border-radius: 12px !important;
    box-shadow: none !important;
}

[class*="st-key-mypage_actions_"] button:hover,
[class*="st-key-mypage_actions_"] a:hover {
    background: #FDECEB !important;
}

[class*="st-key-mypage_remove_"] [data-testid="stIconMaterial"] {
    color: #F4403D !important;
    font-size: 24px !important;
    font-variation-settings: 'FILL' 1;
}

[class*="st-key-mypage_link_"] [data-testid="stIconMaterial"] {
    color: #5E5553 !important;
    font-size: 20px !important;
}

.cu-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 14px 18px;
}

.cu-tile {
    flex: none;
    width: 64px;
    height: 64px;
    border-radius: 16px;
    background: #FDECEB;
    display: flex;
    align-items: center;
    justify-content: center;
}

.cu-text {
    flex: 1 1 220px;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 5px;
}

.cu-chip {
    align-self: flex-start;
    padding: 3px 10px;
    border-radius: 999px;
    background: #FDECEB;
    color: #F4403D;
    font-size: 12px;
    font-weight: 700;
}

.cu-title {
    color: #1F1A19;
    font-size: 17px;
    font-weight: 700;
    line-height: 1.4;
    overflow-wrap: anywhere;
}

.cu-desc {
    color: #5E5553;
    font-size: 14px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.cu-period {
    flex: 0 0 140px;
    display: flex;
    flex-direction: column;
    gap: 6px;
}

.cu-period-label {
    display: flex;
    align-items: center;
    gap: 5px;
    color: #5E5553;
    font-size: 13px;
}

.cu-period-range {
    color: #F4403D;
    font-size: 16px;
    font-weight: 700;
}

.cu-period-range.ended {
    color: #9A9A9A;
}

.cu-period-always {
    color: #F4403D;
    font-size: 16px;
    font-weight: 700;
}

.cu-period-unknown {
    align-self: flex-start;
    display: flex;
    align-items: center;
    gap: 4px;
    padding: 4px 10px;
    border-radius: 999px;
    background: #EEF3F7;
    color: #536B85;
    font-size: 13px;
    font-weight: 700;
}

/* 마감된 정책 표시: 확인 필요와 같은 모양, 회색 */
.cu-period-closed {
    align-self: flex-start;
    display: flex;
    align-items: center;
    gap: 4px;
    padding: 4px 10px;
    border-radius: 999px;
    background: #F1F1F1;
    color: #9A9A9A;
    font-size: 13px;
    font-weight: 700;
}


/* 신청 달력 */

[class*="st-key-mypage_month_"] [data-testid="stButton"] {
    display: flex;
}

.st-key-mypage_month_next [data-testid="stButton"] {
    justify-content: flex-end;
}

[class*="st-key-mypage_month_"] button {
    width: 44px !important;
    min-height: 44px !important;
    height: 44px !important;
    padding: 0 !important;
    background: #FBF4F2 !important;
    border: 0 !important;
    border-radius: 50% !important;
    box-shadow: none !important;
}

[class*="st-key-mypage_month_"] button:hover {
    background: #FDECEB !important;
}

[class*="st-key-mypage_month_"] [data-testid="stIconMaterial"] {
    color: #1F1A19 !important;
}

.cu-month-title {
    text-align: center;
    color: #1F1A19;
    font-size: 17px;
    font-weight: 700;
    line-height: 44px;
}

.cu-cal-week,
.cu-cal-grid {
    display: grid;
    grid-template-columns: repeat(7, minmax(0, 1fr));
}

.cu-cal-week {
    padding-bottom: 6px;
    color: #5E5553;
    font-size: 13px;
    font-weight: 700;
    text-align: center;
}

.cu-cal-week .sun { color: #F4403D; }
.cu-cal-week .sat { color: #2F5BD3; }

.cu-cal-grid {
    row-gap: 6px;
}

.cu-day {
    position: relative;
    height: 44px;
    display: flex;
    align-items: center;
    justify-content: center;
}

.cu-day.in-band {
    background: #FDECEB;
}

.cu-day.band-left {
    border-top-left-radius: 22px;
    border-bottom-left-radius: 22px;
}

.cu-day.band-right {
    border-top-right-radius: 22px;
    border-bottom-right-radius: 22px;
}

.cu-num {
    width: 34px;
    height: 34px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    color: #1F1A19;
    font-size: 14px;
    font-weight: 600;
}

.cu-day.sun .cu-num { color: #F4403D; }
.cu-day.sat .cu-num { color: #2F5BD3; }

.cu-day.muted .cu-num {
    color: #7D7370;
    font-weight: 400;
}

.cu-day.today .cu-num {
    box-shadow: inset 0 0 0 2px #1F1A19;
}

.cu-day.edge .cu-num {
    background: #F4403D;
    color: #FFFFFF;
    box-shadow: none;
}

.cu-dot {
    position: absolute;
    bottom: 1px;
    width: 5px;
    height: 5px;
    border-radius: 50%;
}

.cu-dot.start { background: #536B85; }
.cu-dot.end { background: #F4403D; }

.cu-cal-caption {
    margin-top: 14px;
    padding: 12px 14px;
    border-radius: 14px;
    background: #FBF4F2;
    color: #1F1A19;
    font-size: 14px;
    line-height: 1.5;
}

.cu-cal-caption.note {
    color: #5E5553;
}

.cu-legend {
    display: flex;
    flex-wrap: wrap;
    gap: 8px 16px;
    margin-top: 14px;
    color: #5E5553;
    font-size: 13px;
}

.cu-legend span {
    display: flex;
    align-items: center;
    gap: 6px;
}

.cu-legend i {
    display: inline-block;
}


/* 다가오는 일정 */

.cu-event {
    display: flex;
    flex-direction: column;
    gap: 6px;
    margin-top: 12px;
    padding: 14px 16px;
    border-radius: 16px;
}

.cu-event.start { background: #FFFFFF; border: 1px solid #536B85; }
.cu-event.end { background: #FFFFFF; border: 1px solid #F4403D; }

.cu-event-head {
    display: flex;
    align-items: center;
    gap: 8px;
}

.cu-event-tag {
    padding: 3px 9px;
    border-radius: 999px;
    background: #FDECEB;
    font-size: 12px;
    font-weight: 700;
}

.cu-dday {
    font-size: 14px;
    font-weight: 900;
}

.cu-event.start .cu-event-tag,
.cu-event.start .cu-dday { color: #536B85; }
.cu-event.start .cu-event-tag { background: #EEF3F7; }

.cu-event.end .cu-event-tag,
.cu-event.end .cu-dday { color: #F4403D; }

.cu-event-title {
    color: #1F1A19;
    font-size: 16px;
    font-weight: 700;
    overflow-wrap: anywhere;
}

.cu-event-date {
    color: #5E5553;
    font-size: 13px;
}

.cu-schedule-empty {
    margin-top: 12px;
    padding: 24px 12px;
    border-radius: 14px;
    background: #FBF4F2;
    color: #5E5553;
    font-size: 14px;
    line-height: 1.7;
    text-align: center;
}

.cu-footnote {
    margin: 24px 0 0;
    color: #5E5553;
    font-size: 13px;
    text-align: center;
}


/* ===== 레퍼런스 스타일 (탭·설정 페이지 공통) ===== */

/* 탭 아이콘: 536B85 (선택 여부와 관계없이) */
[class*="st-key-mypage_tab_"] button [data-testid="stIconMaterial"] {
    color: #536B85 !important;
    -webkit-text-fill-color: #536B85 !important;
}

.st-key-catchup_mypage [class*="st-key-mypage_tab_"] button[kind="primary"] [data-testid="stIconMaterial"] {
    color: #F4403D !important;
    -webkit-text-fill-color: #F4403D !important;
}

/* 안내 상자(노란색·파란색) → FDECEB */
.st-key-catchup_mypage [data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]),
.st-key-catchup_mypage [data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]),
.st-key-catchup_mypage [data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]) [role="alert"],
.st-key-catchup_mypage [data-testid="stAlert"]:has([data-testid="stAlertContentInfo"]) [role="alert"] {
    background: #FDECEB !important;
    border-radius: 14px !important;
}

.st-key-catchup_mypage [data-testid="stAlertContentWarning"] p,
.st-key-catchup_mypage [data-testid="stAlertContentInfo"] p {
    color: #1F1A19 !important;
    -webkit-text-fill-color: #1F1A19 !important;
}

/* 설정 영역 바깥 패널: 연한 회청색, 안쪽 카드: 흰색 */
.st-key-catchup_mypage .st-key-newsletter_settings_box,
.st-key-catchup_mypage .st-key-mypref_panel_conditions {
    background: #DFE9F1 !important;
    border: 1px solid #DFE9F1 !important;
    border-radius: 24px !important;
    padding: 18px !important;
}

.st-key-catchup_mypage [class*="st-key-newsletter_card_"],
.st-key-catchup_mypage .st-key-mypref_panel_basic,
.st-key-catchup_mypage .st-key-mypref_panel_conditions [data-testid="stForm"] {
    background: #FFFFFF !important;
    border: 1px solid #E3E9EF !important;
    border-radius: 18px !important;
}

.st-key-catchup_mypage .st-key-mypref_panel_conditions [data-testid="stForm"] {
    padding: 22px !important;
}

/* 입력칸·선택창 */
.st-key-catchup_mypage [data-baseweb="input"],
.st-key-catchup_mypage [data-baseweb="select"] > div,
.st-key-catchup_mypage [data-testid="stDateInput"] > div > div {
    background: #FFFFFF !important;
    border: 1px solid #D5DEE7 !important;
    border-radius: 10px !important;
}

/* 여러 개 선택 태그(제한없음·전체 등): 나의 조건 설정 패널만 */
.st-key-mypref_panel_conditions [data-testid="stMultiSelect"] span[data-baseweb="tag"],
.st-key-mypref_panel_conditions [data-testid="stMultiSelect"] [data-baseweb="tag"],
.st-key-mypref_panel_conditions [data-testid="stMultiSelect"] span:has(> span[title]) {
    background: #FDECEB !important;
    background-color: #FDECEB !important;
    border: 1px solid #F4403D !important;
    border-radius: 6px !important;
}

/* 태그 글자와 × 표시 */
.st-key-mypref_panel_conditions [data-testid="stMultiSelect"] [data-baseweb="tag"] span,
.st-key-mypref_panel_conditions [data-testid="stMultiSelect"] [data-baseweb="tag"] svg,
.st-key-mypref_panel_conditions [data-testid="stMultiSelect"] span:has(> span[title]) span,
.st-key-mypref_panel_conditions [data-testid="stMultiSelect"] span:has(> span[title]) svg {
    color: #F4403D !important;
    -webkit-text-fill-color: #F4403D !important;
    fill: #F4403D !important;
}

/* 라디오 → 알약 모양 선택 칩 */
.st-key-catchup_mypage [class*="st-key-newsletter_card_"] [role="radiogroup"] {
    display: flex !important;
    flex-wrap: wrap !important;
    gap: 8px !important;
}

.st-key-catchup_mypage [class*="st-key-newsletter_card_"] [role="radiogroup"] label {
    margin: 0 !important;
    padding: 8px 16px !important;
    background: #FFFFFF !important;
    border: 1px solid #D5DEE7 !important;
    border-radius: 999px !important;
    cursor: pointer;
}

.st-key-catchup_mypage [class*="st-key-newsletter_card_"] [role="radiogroup"] label > div:first-child {
    display: none !important;
}

.st-key-catchup_mypage [class*="st-key-newsletter_card_"] [role="radiogroup"] label:has(input:checked) {
    background: #FDECEB !important;
    border-color: #F4403D !important;
}

.st-key-catchup_mypage [class*="st-key-newsletter_card_"] [role="radiogroup"] label:has(input:checked) p {
    color: #F4403D !important;
    -webkit-text-fill-color: #F4403D !important;
}

.st-key-catchup_mypage [class*="st-key-newsletter_card_"] [role="radiogroup"] label:has(input:checked) p::before {
    content: "✓ ";
}

/* 저장 버튼: 536B85 알약 모양 */
.st-key-catchup_mypage .st-key-newsletter_save button,
.st-key-catchup_mypage [class*="st-key-mypref_panel_"] [data-testid="stFormSubmitButton"] button {
    background: #536B85 !important;
    border: none !important;
    border-radius: 999px !important;
    min-height: 50px !important;
}

.st-key-catchup_mypage .st-key-newsletter_save button p,
.st-key-catchup_mypage [class*="st-key-mypref_panel_"] [data-testid="stFormSubmitButton"] button p {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    font-weight: 800 !important;
}

.st-key-catchup_mypage .st-key-newsletter_save button:hover,
.st-key-catchup_mypage [class*="st-key-mypref_panel_"] [data-testid="stFormSubmitButton"] button:hover {
    background: #455A71 !important;
}

/* 초기화·수정 버튼: 흰색 */
.st-key-catchup_mypage .st-key-newsletter_reset button,
.st-key-catchup_mypage [class*="st-key-mypref_password_edit_btn"] button,
.st-key-catchup_mypage [class*="st-key-mypref_phone_edit_btn"] button {
    background: #FFFFFF !important;
    border: 1px solid #536B85 !important;
    border-radius: 8px !important;
}

.st-key-catchup_mypage .st-key-newsletter_reset button p,
.st-key-catchup_mypage [class*="st-key-mypref_password_edit_btn"] button p,
.st-key-catchup_mypage [class*="st-key-mypref_phone_edit_btn"] button p {
    color: #536B85 !important;
    -webkit-text-fill-color: #536B85 !important;
}

.st-key-catchup_mypage .st-key-newsletter_reset button:hover,
.st-key-catchup_mypage [class*="st-key-mypref_password_edit_btn"] button:hover,
.st-key-catchup_mypage [class*="st-key-mypref_phone_edit_btn"] button:hover {
    background: #EEF3F7 !important;
    border-color: #536B85 !important;
}


/* 열린 탭은 빨간색, 나머지 탭은 536B85 테두리 */
.st-key-catchup_mypage [class*="st-key-mypage_tab_"] button[kind="secondary"] {
    border-color: #536B85 !important;
}

/* 기본정보 입력칸: 바깥 상자 하나에만 테두리 */
.st-key-catchup_mypage .st-key-mypref_panel_basic [data-testid="stTextInputRootElement"] {
    background: #F8F8F7 !important;
    background-color: #F8F8F7 !important;
    border: none !important;
    border-radius: 8px !important;
    box-shadow: none !important;
    overflow: hidden !important;
}

/* 안쪽 요소는 테두리·배경 없이 (두 줄 방지) */
.st-key-catchup_mypage .st-key-mypref_panel_basic [data-testid="stTextInputRootElement"] *,
.st-key-catchup_mypage .st-key-mypref_panel_basic [data-testid="stTextInputRootElement"] input:disabled {
    background: transparent !important;
    background-color: transparent !important;
    border: none !important;
    box-shadow: none !important;
    outline: none !important;
}


/* 비밀번호 수정 / 번호 수정 버튼: 선택창과 같은 아래 화살표 (오른쪽 끝) */
.st-key-mypref_password_edit_btn button,
.st-key-mypref_phone_edit_btn button {
    position: relative !important;
}

.st-key-mypref_password_edit_btn button p::after,
.st-key-mypref_phone_edit_btn button p::after {
    content: "";
    position: absolute;
    right: 14px;
    top: 50%;
    width: 20px;
    height: 20px;
    margin-top: -10px;
    background-color: #536B85;
    -webkit-mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='M16.59 8.59 12 13.17 7.41 8.59 6 10l6 6 6-6z'/%3E%3C/svg%3E") center / contain no-repeat;
    mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='M16.59 8.59 12 13.17 7.41 8.59 6 10l6 6 6-6z'/%3E%3C/svg%3E") center / contain no-repeat;
    transition: transform .15s ease;
}


/* ===== 소식지 설정 탭 ===== */

/* 주기·수신 시간 칩: 체크 표시 삭제 */
.st-key-catchup_mypage [class*="st-key-newsletter_card_"] [role="radiogroup"] label:has(input:checked) p::before {
    content: none !important;
}

/* 선택 안 된 칩 테두리 DFE9F1 */
.st-key-catchup_mypage .st-key-newsletter_settings_box [role="radiogroup"] label {
    border: 1px solid #DFE9F1 !important;
    background: #FFFFFF !important;
}

/* 선택된 칩: 536B85 테두리 + DFE9F1 배경 */
.st-key-catchup_mypage .st-key-newsletter_settings_box [role="radiogroup"] label:has(input:checked) {
    border-color: #536B85 !important;
    background: #DFE9F1 !important;
}

/* 소식지 유형 카드: 선택 안 됨 DFE9F1 테두리 */
.st-key-catchup_mypage .st-key-newsletter_settings_box [class*="st-key-newsletter_layout_"] {
    background: #FFFFFF !important;
    border-color: #DFE9F1 !important;
}

.st-key-catchup_mypage .st-key-newsletter_settings_box [class*="st-key-newsletter_layout_"]:hover {
    border-color: #536B85 !important;
}

/* 선택된 카드: 536B85 테두리 + DFE9F1 배경 */
.st-key-catchup_mypage .st-key-newsletter_settings_box [class*="st-key-newsletter_layout_"]:has(.layout-check.on) {
    background: #DFE9F1 !important;
    border-color: #536B85 !important;
}

/* 초기화 버튼: 설정 저장과 같은 둥근 모서리 */
.st-key-catchup_mypage .st-key-newsletter_settings_box .st-key-newsletter_reset button {
    border-radius: 999px !important;
}

/* 하단 안내 문구: 글자 크기·색 통일 */
.st-key-catchup_mypage .st-key-newsletter_settings_box .newsletter-detail,
.st-key-catchup_mypage .st-key-newsletter_settings_box [data-testid="stCaptionContainer"] p {
    font-size: 14px !important;
}

.st-key-catchup_mypage .st-key-newsletter_settings_box .newsletter-detail {
    color: #ABA6A5 !important;
}


/* ===== 소식지 설정: 선택 동그라미 통일 (18px, 선택 시 F4403D) ===== */

/* 공통 동그라미 (선택 안 됨) */
.st-key-catchup_mypage .st-key-newsletter_settings_box [role="radiogroup"] label > div:first-of-type > div:first-child,
.st-key-catchup_mypage .st-key-newsletter_settings_box [data-testid="stCheckbox"] label > div:not([data-testid="stWidgetLabel"]),
.st-key-catchup_mypage .st-key-newsletter_settings_box .layout-check {
    width: 18px !important;
    height: 18px !important;
    min-width: 18px !important;
    border-radius: 50% !important;
    border: 2px solid #C9D3DD !important;
    background: #FFFFFF !important;
    box-shadow: none !important;
}

/* 공통 동그라미 (선택됨): 빨간 원 + 가운데 흰 점 */
.st-key-catchup_mypage .st-key-newsletter_settings_box [role="radiogroup"] label:has(input:checked) > div:first-of-type > div:first-child,
.st-key-catchup_mypage .st-key-newsletter_settings_box [data-testid="stCheckbox"] label[data-selected="true"] > div:not([data-testid="stWidgetLabel"]),
.st-key-catchup_mypage .st-key-newsletter_settings_box .layout-check.on {
    border-color: #F4403D !important;
    background: radial-gradient(circle, #FFFFFF 0 3px, #F4403D 3.5px) !important;
}

/* 기존 안쪽 점·체크 표시는 숨김 (위의 흰 점으로 대신) */
.st-key-catchup_mypage .st-key-newsletter_settings_box [role="radiogroup"] label > div:first-of-type > div:first-child > *,
.st-key-catchup_mypage .st-key-newsletter_settings_box [data-testid="stCheckbox"] label > div:not([data-testid="stWidgetLabel"]) > svg,
.st-key-catchup_mypage .st-key-newsletter_settings_box .layout-check img {
    display: none !important;
}

/* 주기·수신 시간: 선택된 칩의 글자는 검정 */
.st-key-catchup_mypage .st-key-newsletter_settings_box [role="radiogroup"] label:has(input:checked) p,
.st-key-catchup_mypage .st-key-newsletter_settings_box [role="radiogroup"] label:has(input:checked) [data-testid="stMarkdownContainer"] p {
    color: #1F1A19 !important;
    -webkit-text-fill-color: #1F1A19 !important;
}


/* ===== 내 정책함 탭 ===== */

/* 내 정책함 본문: F4403D는 제목 아이콘·스크랩 아이콘·분야 아이콘만 */
.st-key-catchup_mypage .st-key-mypage_scrap_box .cu-count {
    color: #536B85 !important;
}

.st-key-catchup_mypage .st-key-mypage_scrap_box .cu-chip {
    background: #DFE9F1 !important;
    color: #536B85 !important;
}

.st-key-catchup_mypage .st-key-mypage_scrap_box .cu-period-range,
.st-key-catchup_mypage .st-key-mypage_scrap_box .cu-period-always {
    color: #1F1A19 !important;
}

.st-key-catchup_mypage .st-key-mypage_scrap_box [class*="st-key-mypage_saved_item_"]:hover {
    border-color: #536B85 !important;
}

/* 정책 아이콘: 배경 없이 선형 아이콘만 (선택 전·후 모두) */
.st-key-catchup_mypage .st-key-mypage_scrap_box .cu-tile {
    background: transparent !important;
}

/* 스크랩 아이콘: 채워진 북마크 */
.st-key-catchup_mypage [class*="st-key-mypage_remove_"] [data-testid="stIconMaterial"] {
    color: transparent !important;
    -webkit-text-fill-color: transparent !important;
    background-color: #F4403D !important;
    -webkit-mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='M17 3H7c-1.1 0-2 .9-2 2v16l7-3 7 3V5c0-1.1-.9-2-2-2z'/%3E%3C/svg%3E") center / contain no-repeat;
    mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='M17 3H7c-1.1 0-2 .9-2 2v16l7-3 7 3V5c0-1.1-.9-2-2-2z'/%3E%3C/svg%3E") center / contain no-repeat;
}

/* 신청 달력 겉 박스 테두리 */
.st-key-catchup_mypage .st-key-mypage_calendar_box {
    border-color: #536B85 !important;
}

/* 달력 양쪽 화살표: 배경 없이 화살표만 */
.st-key-catchup_mypage [class*="st-key-mypage_month_"] button,
.st-key-catchup_mypage [class*="st-key-mypage_month_"] button:hover {
    background: transparent !important;
}

/* 신청 기간 띠: DFE9F1 */
.st-key-catchup_mypage .cu-day.in-band {
    background: #DFE9F1 !important;
}

/* 달력 아래 정책 안내 칸: 회색, 테두리 없음 */
.st-key-catchup_mypage .cu-cal-caption {
    background: #F8F8F7 !important;
    border: none !important;
    border-radius: 8px !important;
}

/* 다가오는 일정 박스: 회색, 테두리 없음 */
.st-key-catchup_mypage .st-key-mypage_schedule_box .cu-event.start,
.st-key-catchup_mypage .st-key-mypage_schedule_box .cu-event.end {
    background: #F8F8F7 !important;
    border: none !important;
    border-radius: 18px !important;
}


/* 반응형 */

@media (max-width: 768px) {

    .block-container {
        padding-top: 20px !important;
    }

    .mypage-header h1 {
        font-size: 30px;
    }

    .mypage-header p {
        font-size: 14px;
    }

    .mypage-mascot {
        width: 140px;
    }

    .st-key-mypage_scrap_box {
        padding: 18px !important;
    }

    [class*="st-key-mypage_tab_"] button p {
        font-size: 13px !important;
    }

    .cu-period {
        flex-basis: 100%;
    }
}

</style>
"""

st.html(PAGE_CSS)


# 3. 아이콘 (SVG)

def _as_img(svg_markup, width, height, alt=""):
    """SVG를 이미지로 바꿔 st.html에서도 보이게 한다."""

    svg_markup = svg_markup.strip()

    if "xmlns" not in svg_markup:
        svg_markup = svg_markup.replace(
            "<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1
        )

    data = base64.b64encode(svg_markup.encode("utf-8")).decode("ascii")

    return (
        f'<img src="data:image/svg+xml;base64,{data}" '
        f'width="{width}" height="{height}" alt="{alt}" '
        'style="display:block">'
    )


def _svg(paths, size=30, color="#F4403D", width=1.8):
    svg = (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" stroke-width="{width}" '
        'stroke-linecap="round" stroke-linejoin="round">'
        f'{paths}</svg>'
    )
    return _as_img(svg, size, size)


ICON_PATHS = {
    "house": '<path d="M3 10l9-7 9 7v10a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"></path>',
    "work": '<rect x="2" y="7" width="20" height="14" rx="2"></rect>'
            '<path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"></path>',
    "edu": '<path d="M22 10L12 5 2 10l10 5 10-5z"></path>'
           '<path d="M6 12v5c3 3 9 3 12 0v-5"></path>',
    "won": '<circle cx="12" cy="12" r="9"></circle>'
           '<path d="M7.5 8.5l1.8 7 2.7-6 2.7 6 1.8-7M6.8 11.5h10.4"></path>',
    "heart": '<path d="M19 14c1.5-1.5 3-3.2 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.8 0-3 .5-4.5 2-1.5-1.5-2.7-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4 3 5.5l7 7z"></path>',
    "people": '<circle cx="9" cy="7" r="4"></circle>'
              '<path d="M3 21v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2"></path>'
              '<path d="M16 3.1a4 4 0 0 1 0 7.8"></path>'
              '<path d="M21 21v-2a4 4 0 0 0-3-3.9"></path>',
    "layers": '<path d="M12 3l9 5-9 5-9-5 9-5z"></path>'
              '<path d="M3 13l9 5 9-5"></path>',
    "bookmark": '<path d="M6 3h12v18l-6-4-6 4z"></path>',
    "calendar": '<rect x="3" y="4" width="18" height="18" rx="2"></rect>'
                '<path d="M16 2v4M8 2v4M3 10h18"></path>',
    "clock": '<circle cx="12" cy="12" r="9"></circle><path d="M12 7v5l3 2"></path>',
    "alert": '<circle cx="12" cy="12" r="9"></circle><path d="M12 8v5M12 16.5v.5"></path>',
}


def category_icon(category):
    """정책 분야(일자리·주거·교육·금융·참여기타)에 맞는 선형 아이콘"""

    text = str(category or "")

    if "일자리" in text:
        key = "work"
    elif "주거" in text:
        key = "house"
    elif "교육" in text:
        key = "edu"
    elif any(word in text for word in ("금융", "복지", "문화")):
        key = "won"
    else:
        key = "people"

    return _svg(ICON_PATHS[key])


# 탭별 헤더 그림（아이콘）
CAT_SVG = """
<svg viewBox="0 0 220 152">
<ellipse cx="110" cy="138" rx="62" ry="8" fill="#FFE3E3"></ellipse>
<path d="M64 94 C60 72 62 54 70 42 L68 16 L93 33 C103 30 117 30 127 33 L152 16 L150 42 C158 54 160 72 156 94 C150 112 131 120 110 120 C89 120 70 112 64 94 Z" fill="#FFFFFF" stroke="#F4403D" stroke-width="4" stroke-linejoin="round"></path>
<circle cx="94" cy="72" r="5" fill="#F4403D"></circle>
<circle cx="126" cy="72" r="5" fill="#F4403D"></circle>
<path d="M103 82 q3.5 5 7 0 q3.5 5 7 0" fill="none" stroke="#F4403D" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"></path>
<path d="M152 100 C156 86 170 80 178 88 C185 96 178 108 166 112 C158 114 150 110 152 100 Z" fill="#FFFFFF" stroke="#F4403D" stroke-width="4" stroke-linejoin="round"></path>
<path d="M166 92 l4 -3 M172 98 l4 -1" stroke="#F4403D" stroke-width="2" stroke-linecap="round"></path>
<path d="M172 30 l10 -12" stroke="#FFC23D" stroke-width="5" stroke-linecap="round"></path>
<path d="M180 48 l16 -3" stroke="#FFC23D" stroke-width="5" stroke-linecap="round"></path>
<path d="M46 30 l-8 -9" stroke="#F4403D" stroke-width="4" stroke-linecap="round"></path>
</svg>
"""

MAIL_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 220 152">
<path d="M48 30 l-8 -9 M40 46 l-12 -2" stroke="#F4403D" stroke-width="4" stroke-linecap="round"/>
<path d="M172 28 l8 -10 M180 46 l13 -3" stroke="#F4403D" stroke-width="4" stroke-linecap="round"/>
<path d="M56 64 L110 24 L164 64 Z" fill="#FDECEB" stroke="#F4403D" stroke-width="4" stroke-linejoin="round"/>
<rect x="74" y="16" width="72" height="92" rx="5" fill="#FFFFFF" stroke="#F4403D" stroke-width="4"/>
<rect x="84" y="28" width="10" height="10" rx="2" fill="none" stroke="#F4403D" stroke-width="2.6"/>
<path d="M86 33 l3 3 l5 -6" fill="none" stroke="#F4403D" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
<path d="M101 33 H136" stroke="#F4403D" stroke-width="3" stroke-linecap="round"/>
<rect x="84" y="45" width="10" height="10" rx="2" fill="none" stroke="#F4403D" stroke-width="2.6"/>
<path d="M86 50 l3 3 l5 -6" fill="none" stroke="#F4403D" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
<path d="M101 50 H136" stroke="#F4403D" stroke-width="3" stroke-linecap="round"/>
<rect x="84" y="62" width="10" height="10" rx="2" fill="none" stroke="#F4403D" stroke-width="2.6"/>
<path d="M101 67 H128" stroke="#F4403D" stroke-width="3" stroke-linecap="round"/>
<path d="M56 64 L110 104 L164 64 V134 a6 6 0 0 1 -6 6 H62 a6 6 0 0 1 -6 -6 Z" fill="#FDECEB" stroke="#F4403D" stroke-width="4" stroke-linejoin="round"/>
<path d="M59 136 L96 100 M161 136 L124 100" stroke="#F4403D" stroke-width="4" stroke-linecap="round"/>
</svg>
"""

SECURITY_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 220 152">
<path d="M58 34 l-9 -8 M52 52 l-12 -1" stroke="#F4403D" stroke-width="4" stroke-linecap="round"/>
<path d="M162 34 l9 -8 M168 52 l12 -1" stroke="#F4403D" stroke-width="4" stroke-linecap="round"/>
<path d="M110 10 L156 26 V68 C156 102 136 126 110 140 C84 126 64 102 64 68 V26 Z" fill="#FDECEB" stroke="#F4403D" stroke-width="4" stroke-linejoin="round"/>
<path d="M110 23 L145 35 V68 C145 95 130 114 110 126 C90 114 75 95 75 68 V35 Z" fill="#FFFFFF" stroke="#F4403D" stroke-width="3.5" stroke-linejoin="round"/>
<g transform="translate(0 -9)">
<path d="M97 74 V64 a13 13 0 0 1 26 0 V74" fill="none" stroke="#26252A" stroke-width="4" stroke-linecap="round"/>
<rect x="89" y="74" width="42" height="32" rx="6" fill="#FFFFFF" stroke="#26252A" stroke-width="4"/>
<circle cx="110" cy="87" r="4.5" fill="#26252A"/>
<path d="M110 90 V98" stroke="#26252A" stroke-width="4" stroke-linecap="round"/>
</g>
</svg>
"""

# 내 정책함 탭 고양이 (cat_hello.png)
CAT_HELLO_PNG = (
    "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"
)

CAT_HELLO_IMG = (
    f'<img src="data:image/png;base64,{CAT_HELLO_PNG}" '
    'width="152" height="152" alt="손 흔드는 케첩레터 고양이" '
    'style="display:block;margin-left:auto">'
)


# 소식지 설정 탭 고양이 (cat_w.png, 웃는 고양이)
CAT_W_IMG = (
    '<img src="data:image/jpeg;base64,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+823+dYc/wAM9IkJMNzdxH03KwH6Z/WqUnwtjJ/d6uyj/at8/wDswpqdfrFClh8qa92s0/NX/JHW/wDCS6Ht3f2tZ46f65aZJ4r0GMZbVbY/7r7v5VyP/CrG34/tgbcdfs3P5bqenwsQH59XZh/s2+P/AGY0/aVv5PxM1hcu61//ACVm5ceP/D0H3bqSY+kcTf1ArFvPihCARY6dIx7NO4XH4DP86uQfDLSUIM11dyn0BVR/L+tbFn4N0CyIKadHIw/imJkz+B4qb4iXZf18zVxyik07yn5f1y/meey+IfFPiZzBaiXYeDHaIVUfVuv5mtfRfhtIzLNrMwVevkRHJP1bt+H516NHGkSBI0VEHRVGAKdTWH5neo7kyzf2ceTCU1Bd93/XrchtLS3sbZLe1hSGFBhUQYAqaiiuhJLRHjylKTcpO7YUUUUyQooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKAP/9k=" '
    'width="152" height="152" alt="웃는 케첩레터 고양이" '
    'style="display:block;margin-left:auto">'
)

# 개인정보 설정 탭 고양이 (cat_saying.png, 입 벌린 고양이)
CAT_SAYING_IMG = (
    '<img src="data:image/jpeg;base64,/9j/4AAQSkZJRgABAgAAAQABAAD/wAARCADgAOADACIAAREBAhEB/9sAQwAIBgYHBgUIBwcHCQkICgwUDQwLCwwZEhMPFB0aHx4dGhwcICQuJyAiLCMcHCg3KSwwMTQ0NB8nOT04MjwuMzQy/9sAQwEJCQkMCwwYDQ0YMiEcITIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIy/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMAAAERAhEAPwD3+iiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKo6zqA0rRru+OCYYyyg926AfnigaTbsjmPFfjoaRctYafGkt0v+skflYz6Y7n+Vc1F8QfENtIslwkUkb8hZIdoI9iMf1o8DaQur6vcajfL50dv85D875GPGfXufyr06eK21CBra8gjlibgq4yP/AK1ccXUq+8nZdD6GrHBYG1CpT55W95329P6WltTM8O+LLDxAmxMwXYGWgc8/VT3Fb9eS+KPCtx4auV1PTZJPsocFWB+aFu2T6eh/A+/a+EPFCeILLy5iq38I/eKOA4/vD+voa0p1Xzck9/zOPGYGmqf1nCu8Huuq/r+r7nS0UUV0HkhRRRQAUUVw3jXxkbDfpmmyf6URiWZT/qvYf7X8vr0mc1BczN8Ph6mIqKnTWrNLxH41sdDLW8Q+03o6xqflT/eP9Ov0rif+En8Xa3KzWXn7Afu2kPyr9Tgn8zV/wr4Ga+C6jrIdYW+ZIScNJ7seoH6n+fokZhto1ht4kjiQYVUGAB7AVzL2tXW/Kj2ZfUsA+Tl9rU632X5r+nqtjz3w7431G11NdP1ws8bPsLyLteJvf29c16ZXmnxN01UubPUo1A80GKQjuRyp/LP5V2vhm+Oo+G7C5ZtzmIK5Pdl+Un8xVUZSU3Tk72MMxpUalCGMox5ebRrz/pflpua1FFFdJ4wUUUUAFFFFABRRRQAUUUUAFFFFABXH/Ei5MPhpIQeZ51Uj2ALfzArsK88+KUuI9MhB6mRyPptA/mayru1Ns7ssp+0xlOPnf7tf0NHwDbC38JLLjm4mZ8+w+X/2WukrP8OQ+R4S0tMYzCH/AO+uf61oUqStTRpjpueKqN92vu0/QlxHcwvbzoHjdSrK3Rge1eT63pl34L8RRXVkzCEsXt3POR3Rv5e4NerKjnlVNQa5o8Ou6RLZTYVmG6N8fccdD/ntmlVp+0jputh4DGfVavvawlpJeXf+vQy4/Hmhf2fDcTXOyR1yYFUsynuOBWZP8TtNQkW9jdSe7lU/qarWHwwjADajqDMe6W64H/fR/wAK3rfwJ4etwM2RlYfxSyMf0zj9KiMsRJbJHVUpZVSk3zSlrstvv/4Jhf8AC0of+gVJ/wB/h/hVy1+JmkysFuLa6gz/ABYDAfkc/pW3/wAIloH/AEC7f8jVC7+H2gXKny4JbZv70Uh/k2RTtiFrdMlzymfu8so+f9N/kVPEfjqyg0cHSLlJrmfKqRkeUO7EHkH0/wDrVieB/Ch1CUaxqSloA2Ykf/lq2fvH2z+Z/WVPhnNHrEIe6SXTs5kYfK+B/Dj36ZzXowiWG3WKFAiooVVUYAHoKmMJ1ZXqLRGtXEYbBUHDByvKfXql+j/HrpoRTSbjtHT+dRU5kZeoIptdJ4yVkc98QYRN4RDkcxTI381/rR8N5jL4XZD/AMsrh0H5Bv8A2arfjJN/gm+HoEP5SKayfhg+dIvUx0nBz9VH+Fc8nbER9P8AM9alFSyqrfpL/wCRR3VFFFdR4QUUUUAFFFFABRRRQAUUUUAFFFFABXk3j3URq3iSKxtVMht/3I287pCeQPxwPqK9E8SasNF0K5vAR5oXbED3c8D/AB/CuD+HWjm91OXV7gFktzhC3O6Q9T+AP6iubENytTW7PbyinGlz4yp8MFp5t/1+KPRrKz+zaVaWjEZhhSPj2UCrCxKvQc+pp9FdCikrI8ipUlOTm927hRRRTMwooooAKKKKACiiigAqNoUbtg+1SUUDTaMLxfEzeENQSNSxEYOAOwYEn8hXM/C+7hEd/ZlsTFllCnuvQ4+nH516EyhlKsAVIwQehrx+VW8HeOwVyLeOXI94m7e+AfzFctf3JxqdD3MstiMNVwn2nqvlbT8j2GisTV/GHhzQTt1TW7C1k6+XJOu8/wDAev6Vzj/Gr4exuVPiFSR/dtJyPzCV1HhHfUVQ0bWtO8Q6VBqmlXS3NlOCY5VBGcHB4IBByDwRV+gAooooAKKKKACiiigChrd3d2GhX95YWhvLyC3eSG3HWVwpIXjnk+leHD4k/GK8PmW/gzy4+w/sycZ/76bmvoCigD5d8UfEj4gTLFZ+IvDy2yxHzQPsksRbIwDkkjA56e9dX4F+Onhuw0230vVbC609lJ33CYmQsTyTjDD8Aa3PFqm9+In2VxlTJBEB14IU/wDsxruPEPgPwx4pR/7W0e2llb/l4Rdko/4GuD+fFYU5RnUk7arQ9XFU62HwlKLn7s9bW9Ou73NXSdZ03XbFL3Sr6C8tm6SQuGAPofQ+x5q9Xztr3wq8VfDq+bX/AAHqN1cwJzJAvMwX0ZRxKvtjPt3r2fwNrmo+I/CNnqWrac1hfPuWWBkZcFWIyA3IBxnHv3rc8o6KvONb+OHgrRNRksWurm8liJWRrSLeikdtxIB/DIro/iDJeRfD3X5LAuLlbGQqU+8Bt5I98Zr5U8X+Ol8V6LomnLolpYHTIfLM0PJlOAPQbRxnHPPegD618NeLNF8X6cb7Rb1LmJTtkXBV4z6Mp5H9e1bVfLv7O0t6vxAuYoC32V7FzcDtgMu0/XJ/U19RUAFFFFAHK+LviL4b8E+Wmr3h+0yDcltAu+Ur646Ae5Iz2qn4U+K/hTxhffYNPu5Yb05KQXUexpAOu05IP0zn2rxTxf4+vND13x7oGoaNbXc2p3MkcdzMfnhi27Y8DHOE2svIwTnmvLNLkvItWs5NO3/blnQ2+z73mbhtx75xQB96UUVFcvLHazSQx+ZKqMUQnG5gOBQBg+MPG+i+CNL+2atcYd8iC2j5lmI7KPT1J4H4ivnLxL4o8W/Ey+/tC1sTp+mKfIR0JC9zhpP4jyeAPwrrvC3ww8QeO/Es/iX4hrcRRBxts5Mo0o6hQM/JGMjjqefc16V8QbG2s/CNpb2kEUEEFwixxxqFVV2sMADpUVPgbOnBJvEQim1dpXWj10PPvBvwD0PUdIttT1jVLy6eYFjFBiJAckEEnJPIPPFdvH8EPh6iBW0JpCP4mvJ8n8nAq94E1nToPC0ENxqFrE6SONsk6g43E9Cfeuqt9TsLt9lte20zf3YpVY/oaKcuaCYYykqNedNbJsi0XRNO8O6VDpek2q21nDnZEpJxk5OSSSTk9Sav0UVZzBRRRQAUUUUAFFFFAGJ4h8YeH/CsQk1rVbe0JXcsbNmRx6hBlj+Ary/Wf2kNEtmZNI0e8viOA87iBD7j7x/MCuv8UfCTw74v8TJrmrS37yCNY2gSYLGyr0HTcO/QjrXQ6L4P8OeHUVdJ0aztSv8Ay0SIGQ/Vzlj+JoA+bNT+JPinUvEn9s2/h5YpfMjlSMwyuBtAx0xnoK64/Ff4txfPN4ExGPvH+ybtePqX4ruvidpjbrTVEXIx5Eh9O6/+zfpXUeD9YXWPD0DlszwgRTDPOR0P4jB/OueDjGq4pWb/ABPWxFOtVwVOvKfNGOlrfD816Lfy7nlmg/HvUJtds9J13wtJbyXMqxF4WcMmSBny2XJHfg5+te40hVSwYqCV6EjpS10HkiEBlKsAQRgg968p1r9n/wAJarqUl5bTX2nCUlmgtmXywT/dDKSv0zj0Ar1eigDnPB/gfQ/A+nvaaPbsDKQZp5W3SykdNxwOB6AAdeOTXR0VxOofEKDRPiH/AMI7rcUGn6fNaCe01GeYKkjj7yknhe/U9v8AaFAHbUV8wQ+I7T/heRun8Y6r/wAI/wDbCRemdhGxA3eVnp5e75c4xt9ua9l0j4ixeI/iJNoGiRQ3ul2tp5tzqMT5USZ4VT0I5HPfn0oAk8bfC3w746lS5v0mt75FCi6tmCuyjoGBBDD8M+9UPB/wY8MeENUXU4jc397GcwvdspER9VUADPuc47Yr0WigAooooA8v+J3i7xvpOqWmj+ENDnuDcRBmvhatKFYkjap+4CAMktng15X4k8E/EG7gt7jxfrrD7Qx2Wr3JlKYHJ2L8g69jX1JXkfjS9fXfFiWNr86wkW8eOhcnk/mcfhWNepyQbR6GWYVYnExhLbd/162OY8Pfs9WGqaHbX11rt0kswLbY4FAAyQOpPpn8auXX7NNoUzZeJp45ByPNtQwz+DDFe4WVqllY29rH9yGNYx9AMVPWkb8qvuclfk9rL2fw3dvToeC6X4A+LXhHVrUaRr8N9YCUFo5bpvKC55DI4OARx8mTzXvXbmiiqMgooooAKKKKACiiigAooooAqanp8Gq6dPZXAzHKuCR1B7Ee4PNeT2F5f+BfEkkNwjNEfllQdJU7Mv8AT8R617HWN4i8OWniGz8qb93On+qmA5U/1HtWFak5WlHdHqZdjYUb0a6vTlv5ef8Aw2v3GjY31tqVol1aSrLC44YfyPoasV44ra/4E1IjBETnoctFMP8AH8iK7rRfHmlaoFjuH+xXB/hlPyk+zdPzxRTrqXuy0Y8ZlVSkvaUffp9Gtfv/AM9vTY6mikVgyhlIIPIIPWlrc8oKwvFnhPTPGGiT6dqNtE7tG6wTsgLwORgOp7HOD74rdooA+df7E8bP4OT4dnwTCJRNt/tZlUwBc58zOMB8cbs7sds17f4U8Lad4Q0G20vT4Y18tFE0yoFadwOXb1J/TpW3RQFwooooAKKa7pGheRlVFGSzHAFcZr/xCsrJGg0srdXHTzP+Wafj/F+HHvUynGKvJmtGhUry5KUbsveMvE6aHYGCBwb+dcIB/wAsx/eP9Pf6Vzvw60B5Z21u5U7FysG7+Juhb8OR+fpWZ4f8NX/irUTqOotJ9lZ90kr8GX2X27Z6CvWYYY7eBIYUVIo1CqqjAAHQVzQvWnzv4Vse3XdPLcO8PB3qy+J9l2/rXrpoPooorrPnwooooAKKKKACiiigAooooAKKKKACiiigCK5tYLyBoLmFJYm6o65BriNX+GltOzS6VcfZ2P8Ayxlyyfgeo/Wu8orOdKE/iR1YbG18M70pW8un3f0zx/8As3xf4ZYm3W6WIc5gPmRn3I5H5irlp8StWg+S7tre4x1OCjfpx+leqVVutNsb7/j7s7ef3kjDH9ax9hOPwS+89L+08NX/AN6opvq1o/8AP8TjoPihYsB9o0+5jPfy2V/54q/H8RdBfG5rlOf4ov8AAmrc/gfw7OcnTwh9Y5GX9M4qjJ8N9CfO1rtP92Uf1Bp/7Ql0ZNspqSveUf6+ZY/4WB4d/wCfuT/vy3+FRSfETQEzte4f/di/xxVf/hWWi/8AP1f/APfxP/iKlj+G2hpjc94+P70o5/ICkpYj+Vf18y3QyhLSrJ/1/hKlx8T9PUH7PYXMh7eYyp/LNYt58S9VnOyztbe3B4BIMjf0H6V2UHgbw7AQfsHmN6ySMf0ziti00ywsf+PSzt4D6xxhT+Yp8teW7SIVbKqa92nKT83b8n+h5UNJ8W+KHDXIuWiJzuuD5aD3C/4Cuq0T4dWNkyzalJ9smHPl4xGPw6t+P5V2tFOOGje83dk1s5quLhQiqcfLf7/8kmIqqihVAVQMAAYAFLRRXQeQ227sKKKKBBRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAf//Z" '
    'width="152" height="152" alt="말하는 케첩레터 고양이" '
    'style="display:block;margin-left:auto">'
)


HEADER_ICONS = {
    "내 정책함": CAT_HELLO_IMG,
    "소식지 설정": CAT_W_IMG,
    "개인정보 설정": CAT_SAYING_IMG,
}


# 4. 날짜·정책 데이터 도우미

WEEKDAY_KO = ["월", "화", "수", "목", "금", "토", "일"]


def move_month(year, month, amount):
    """이전 달 또는 다음 달로 이동한다."""

    index = year * 12 + (month - 1) + amount

    return (
        index // 12,
        index % 12 + 1,
    )


def change_month(amount):
    """달력 화살표 버튼 콜백"""

    year, month = move_month(
        st.session_state["mypage_year"],
        st.session_state["mypage_month"],
        amount,
    )

    st.session_state["mypage_year"] = year
    st.session_state["mypage_month"] = month


def parse_calendar_date(value):
    """ISO, YYYYMMDD, 한국어 날짜 문자열을 안전하게 읽는다."""
    from datetime import datetime
    import re

    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if value is None:
        return None

    text = str(value).strip()
    if not text or text.lower() in ("none", "nan", "nat"):
        return None

    # 2026-11-16, 2026.11.16, 2026년 11월 16일
    match = re.search(
        r"(?<!\d)(20\d{2})\s*[년./-]\s*(\d{1,2})\s*[월./-]\s*(\d{1,2})\s*일?(?!\d)",
        text,
    )
    if match:
        try:
            return date(*map(int, match.groups()))
        except ValueError:
            return None

    # 20261116
    match = re.search(r"(?<!\d)(20\d{6})(?!\d)", text)
    if match:
        try:
            return datetime.strptime(match.group(1), "%Y%m%d").date()
        except ValueError:
            return None

    return None


def _first_policy_date(policy, fields):
    for field in fields:
        result = parse_calendar_date(policy.get(field))
        if result is not None:
            return result
    return None


def policy_dates(policy):
    """정책의 신청 시작일·마감일을 여러 DB 필드에서 추출한다."""
    import re

    start = _first_policy_date(policy, (
        "application_start", "application_start_date",
        "apply_start_date", "start_date", "apply_start",
    ))
    end = _first_policy_date(policy, (
        "application_end", "application_end_date",
        "apply_end_date", "end_date", "deadline", "apply_end",
    ))

    # 날짜가 분리 저장되지 않은 경우 신청기간 문자열에서 보충 / 날짜 두 개가 명시돼 있을 때만 시작 및 종료로 사용
    period = str(policy.get("application_period_text") or "")
    date_tokens = re.findall(
        r"(?<!\d)20\d{2}\s*[년./-]\s*\d{1,2}\s*[월./-]\s*\d{1,2}\s*일?"
        r"|(?<!\d)20\d{6}(?!\d)",
        period,
    )
    parsed_dates = [parse_calendar_date(x) for x in date_tokens]
    parsed_dates = [d for d in parsed_dates if d is not None]
    if len(parsed_dates) >= 2:
        if start is None:
            start = parsed_dates[0]
        if end is None:
            end = parsed_dates[-1]

    return start, end


def format_period(start, end):
    """11.16 – 11.27 형식. 올해가 아니면 연도를 붙인다."""

    this_year = date.today().year

    def fmt(day):
        if day.year == this_year:
            return f"{day.month:02d}.{day.day:02d}"
        return f"{day.year % 100:02d}.{day.month:02d}.{day.day:02d}"

    if start and end:
        return f"{fmt(start)} – {fmt(end)}"

    if end:
        return f"~ {fmt(end)}"

    return f"{fmt(start)} ~"


def policy_kind(policy):
    """closed(마감) / always(상시) / range(기간 있음) / unknown(확인 필요)"""

    kind = str(policy.get("apply_type") or "").strip()
    start, end = policy_dates(policy)

    if kind == "마감":
        return "closed"
    if kind == "상시":
        return "always"
    if start or end:
        return "range"

    text = str(policy.get("application_period_text") or "")
    if "상시" in text:
        return "always"

    return "unknown"

def policy_description(policy, limit=48):
    """카드에 보여줄 한 줄 설명. 정책 데이터에 맞는 필드명으로 조정하세요."""

    for key in (
        "short_description",
        "description",
        "summary",
        "support_content",
    ):
        value = policy.get(key)

        if isinstance(value, str) and value.strip():
            text = " ".join(value.split())
            return text if len(text) <= limit else text[:limit] + "…"

    return ""


def calendar_policy_events(policies):
    """스크랩한 정책의 신청 일정을 추출합니다."""

    events = []

    for policy in policies:

        start, end = policy_dates(policy)

        if start is None and end is None:
            continue

        events.append({
            "policy_id": str(policy.get("policy_id")),
            "title": str(
                policy.get("policy_name")
                or "정책명 확인 필요"
            ),
            "start": start,
            "end": end,
        })

    return events


def select_policy(policy_id, start, end):
    """정책 카드 클릭 콜백: 선택 정책을 바꾸고 달력을 그 달로 옮긴다."""

    st.session_state["mypage_selected_policy"] = policy_id

    today = date.today()

    if end and end < today:
        target = today
    elif start and end and start <= today <= end:
        target = today
    else:
        target = start or end

    if target:
        st.session_state["mypage_year"] = target.year
        st.session_state["mypage_month"] = target.month


def ensure_selected_policy(policies):
    """선택된 정책이 목록에 없으면 날짜가 있는 첫 정책을 고른다."""

    ids = [str(p.get("policy_id")) for p in policies]
    current = st.session_state.get("mypage_selected_policy")

    if current in ids:
        return current

    chosen = None

    for policy in policies:
        if policy_kind(policy) == "range":
            chosen = str(policy.get("policy_id"))
            break

    if chosen is None and ids:
        chosen = ids[0]

    st.session_state["mypage_selected_policy"] = chosen

    return chosen


# Supabase - 내가 저장한 정책 조회
def load_my_saved_policies(saved_ids):
    """스크랩 ID 목록을 전체 정책 데이터와 연결한다."""

    if not saved_ids:
        return []

    all_policies = get_policies()
    # get_policies()가 pandas.DataFrame을 반환하는 경우도 지원
    if hasattr(all_policies, "to_dict") and hasattr(all_policies, "columns"):
        rows = all_policies.to_dict(orient="records")
    else:
        rows = list(all_policies or [])

    policy_map = {
        str(policy["policy_id"]): policy
        for policy in rows
        if isinstance(policy, dict) and policy.get("policy_id") is not None
    }

    return [
        policy_map[policy_id]
        for policy_id in saved_ids
        if policy_id in policy_map
    ]


def safe_policy_link(value):
    """http / https 공식 링크만 허용한다."""

    if not isinstance(value, str):
        return None

    value = value.strip()

    try:
        parsed = urlparse(value)

        if (
            parsed.scheme in ("http", "https")
            and parsed.netloc
        ):
            return value

    except ValueError:
        pass

    return None


# 시·군·구 선택지 (나의 조건 설정)
@st.cache_data(show_spinner=False)
def build_sigungu_options(sido_shorts):
    """'경기 고양시' 형식의 시·군·구 목록. 법정동 코드 파일(data 폴더) 기준.
    시 아래 일반구(고양시 덕양구 등)는 시 단위로 합친다. 파일이 없으면 빈 목록."""
    try:
        from src.agents_gayeong import region_names
        table = region_names.load_table()
    except Exception:
        return []

    labels = []
    for short in sido_shorts:
        full = region_names.normalize_name(short)
        prefix = next(
            (code[:2] for code, name in table.items()
             if name == full and code[2:] == "000"),
            None,
        )
        if not prefix:
            continue
        names = set()
        for code, name in table.items():
            if code[:2] != prefix or code[2:] == "000":
                continue
            if code[4] != "0" and (code[:4] + "0") in table:
                continue  # 시 아래 일반구
            names.add(name.split(" ", 1)[1] if " " in name else name)
        labels += [f"{short} {sgg}" for sgg in sorted(names)]
    return labels


# 5. 화면 구성 함수

def render_saved_policies(logged_in, saved_ids, policies, load_failed, selected_id):
    """왼쪽 '내 정책함' 카드"""

    with st.container(key="mypage_scrap_box"):

        count = len(saved_ids)

        st.html(f"""
        <div class="cu-card-title">
            {_svg(ICON_PATHS["bookmark"], size=24, width=2)}
            <span>내 정책함</span>
            <span class="cu-count">{count}</span>
        </div>
        """)

        if not logged_in:
            st.html("""
            <div class="mypage-empty">
                <strong>로그인이 필요해요</strong>
                <p>로그인하면 스크랩한 정책을<br>이곳에서 확인할 수 있어요.</p>
            </div>
            """)
            return

        if st.session_state.get("catchup_scrap_error"):
            st.error(
                "스크랩 목록을 불러오지 못했습니다. "
                "로그인 상태와 DB 연결을 확인해 주세요."
            )
            return

        if load_failed:
            st.error("저장한 정책 정보를 불러오지 못했습니다.")
            return

        if not saved_ids:
            st.html("""
            <div class="mypage-empty">
                <strong>아직 스크랩한 정책이 없어요</strong>
                <p>관심 있는 청년정책을 스크랩하면<br>이곳에서 모아볼 수 있어요.</p>
            </div>
            """)
            return

        if not policies:
            st.info(
                "스크랩 기록은 있지만 현재 조회할 수 있는 "
                "정책 정보가 없습니다."
            )
            return

        st.html(
            '<p class="cu-card-sub">'
            '정책을 누르면 오른쪽 달력에 신청 기간이 표시돼요.'
            '</p>'
        )

        # 선택된 카드 강조
        for index, policy in enumerate(policies):
            if str(policy.get("policy_id")) == selected_id:
                st.html(f"""
                <style>
                .st-key-mypage_saved_item_{index} {{
                    background: #FFFFFF !important;
                    border-color: #536B85 !important;
                }}
                </style>
                """)

        for index, policy in enumerate(policies):

            policy_id = str(policy.get("policy_id", ""))
            start, end = policy_dates(policy)
            kind = policy_kind(policy)

            title_raw = str(policy.get("policy_name") or "정책명 확인 필요")
            title = escape(title_raw)
            category = escape(str(policy.get("category") or "분야 미확인"))
            desc = escape(policy_description(policy))

            if kind == "closed" or (kind == "range" and end is not None and end < date.today()):
                period_html = (
                    '<span class="cu-period-closed">'
                    f'{_svg(ICON_PATHS["alert"], size=14, color="#9A9A9A", width=2.2)}'
                    '마감</span>'
                )
            elif kind == "range":
                period_html = (
                    '<span class="cu-period-range">'
                    f'{escape(format_period(start, end))}</span>'
                )
            elif kind == "always":
                period_html = '<span class="cu-period-always">상시 모집</span>'
            else:
                period_html = (
                    '<span class="cu-period-unknown">'
                    f'{_svg(ICON_PATHS["alert"], size=14, color="#536B85", width=2.2)}'
                    '확인 필요</span>'
                )

            desc_html = f'<span class="cu-desc">{desc}</span>' if desc else ""

            with st.container(key=f"mypage_saved_item_{index}"):

                # 카드 전체 클릭 → 달력에 기간 표시
                st.button(
                    f"{title_raw} 신청 기간 달력에서 보기",
                    key=f"mypage_pick_{index}",
                    on_click=select_policy,
                    args=(policy_id, start, end),
                )

                info_col, action_col = st.columns(
                    [10, 1],
                    vertical_alignment="center",
                    gap="small",
                )

                with info_col:
                    st.html(f"""
                    <div class="cu-row">
                        <span class="cu-tile">{category_icon(policy.get("category"))}</span>
                        <div class="cu-text">
                            <span class="cu-chip">{category}</span>
                            <span class="cu-title">{title}</span>
                            {desc_html}
                        </div>
                        <div class="cu-period">
                            <span class="cu-period-label">
                                {_svg(ICON_PATHS["calendar"], size=14, color="#5E5553", width=2)}
                                신청 기간
                            </span>
                            {period_html}
                        </div>
                    </div>
                    """)

                with action_col:
                    with st.container(key=f"mypage_actions_{index}"):

                        with st.container(key=f"mypage_remove_{index}"):
                            if st.button(
                                "",
                                icon=":material/bookmark:",
                                key=f"remove_policy_{index}",
                                help="스크랩 해제",
                            ):
                                if remove_saved(policy_id):
                                    st.rerun()
                                else:
                                    st.error("스크랩 해제에 실패했습니다.")

                        # 검색 페이지와 동일한 공식 링크 후보를 사용
                        official_url = next(
                            (
                                candidate
                                for field in (
                                    "source_url", "original_url", "official_url",
                                    "policy_url", "detail_url", "reference_url",
                                    "source_link", "detail_link", "policy_link",
                                    "url", "link", "application_url", "apply_url",
                                    "사이트링크", "참고사이트", "원문URL",
                                    "원문링크", "상세URL",
                                )
                                if (candidate := safe_policy_link(policy.get(field)))
                            ),
                            None,
                        )

                        if official_url:
                            with st.container(key=f"mypage_link_{index}"):
                                st.link_button(
                                    "",
                                    official_url,
                                    icon=":material/open_in_new:",
                                    help="정책 공식 공고 보기",
                                )

        missing_count = len(saved_ids) - len(policies)

        if missing_count > 0:
            st.caption(
                f"저장된 정책 중 {missing_count}건은 "
                "현재 정책 DB에서 조회되지 않습니다."
            )


def calendar_html(year, month, events, selected_event):
    """선택 정책의 기간은 띠로, 모든 시작·마감일은 점으로 표시"""

    today = date.today()
    weeks = calendar.Calendar(firstweekday=6).monthdatescalendar(year, month)

    starts = {e["start"] for e in events if e["start"]}
    ends = {e["end"] for e in events if e["end"]}

    sel_start = selected_event["start"] if selected_event else None
    sel_end = selected_event["end"] if selected_event else None
    has_band = sel_start is not None and sel_end is not None and sel_start <= sel_end
    edges = {d for d in (sel_start, sel_end) if d is not None}

    parts = [
        '<div class="cu-cal-week">'
        '<span class="sun">일</span><span>월</span><span>화</span>'
        '<span>수</span><span>목</span><span>금</span><span class="sat">토</span>'
        '</div>',
        '<div class="cu-cal-grid">',
    ]

    for week in weeks:
        for col, day in enumerate(week):

            classes = ["cu-day"]

            if day.month != month:
                classes.append("muted")
            elif col == 0:
                classes.append("sun")
            elif col == 6:
                classes.append("sat")

            if has_band and sel_start <= day <= sel_end:
                classes.append("in-band")
                if day == sel_start or col == 0:
                    classes.append("band-left")
                if day == sel_end or col == 6:
                    classes.append("band-right")

            if day in edges:
                classes.append("edge")

            if day == today:
                classes.append("today")

            if day in ends:
                dot = '<span class="cu-dot end"></span>'
            elif day in starts:
                dot = '<span class="cu-dot start"></span>'
            else:
                dot = ""

            parts.append(
                f'<div class="{" ".join(classes)}">'
                f'<span class="cu-num">{day.day}</span>{dot}</div>'
            )

    parts.append("</div>")

    return "".join(parts)


def render_calendar_box(policies, events, selected_id):
    """오른쪽 '신청 달력' 카드"""

    selected_policy = next(
        (p for p in policies if str(p.get("policy_id")) == selected_id),
        None,
    )
    selected_event = next(
        (e for e in events if e["policy_id"] == selected_id),
        None,
    )

    # 마감된 정책은 달력에 기간을 그리지 않음
    selected_closed = (
        selected_event is not None
        and selected_event["end"] is not None
        and selected_event["end"] < date.today()
    )

    if selected_closed:
        selected_event = None

    with st.container(key="mypage_calendar_box"):

        st.html(f"""
        <div class="cu-card-title small">
            {_svg(ICON_PATHS["calendar"], size=22, width=2)}
            <span>신청 달력</span>
        </div>
        """)

        year = st.session_state["mypage_year"]
        month = st.session_state["mypage_month"]

        prev_col, title_col, next_col = st.columns(
            [1, 3, 1],
            gap="small",
            vertical_alignment="center",
        )

        with prev_col:
            with st.container(key="mypage_month_prev"):
                st.button(
                    "",
                    icon=":material/chevron_left:",
                    key="mypage_prev_button",
                    help="이전 달",
                    on_click=change_month,
                    args=(-1,),
                )

        with title_col:
            st.html(f'<div class="cu-month-title">{year}년 {month}월</div>')

        with next_col:
            with st.container(key="mypage_month_next"):
                st.button(
                    "",
                    icon=":material/chevron_right:",
                    key="mypage_next_button",
                    help="다음 달",
                    on_click=change_month,
                    args=(1,),
                )

        # 달력 아래 안내 문구
        if selected_event:
            caption = (
                '<div class="cu-cal-caption">'
                f'<b>{escape(selected_event["title"])}</b> · '
                f'{escape(format_period(selected_event["start"], selected_event["end"]))}'
                '</div>'
            )
        elif selected_policy is not None:
            name = escape(str(selected_policy.get("policy_name") or "선택한 정책"))
            if selected_closed:
                message = f"{name}은(는) 이미 마감된 정책입니다."
            elif policy_kind(selected_policy) == "always":
                message = f"{name}은(는) 상시 모집이라 달력에 기간이 표시되지 않아요."
            else:
                message = f"{name}은(는) 신청 기간이 확인되지 않았어요. 공식 공고를 확인해 주세요."
            caption = f'<div class="cu-cal-caption note">{message}</div>'
        else:
            caption = (
                '<div class="cu-cal-caption note">'
                '정책을 스크랩하면 신청 일정이 달력에 표시돼요.'
                '</div>'
            )

        st.html(
            calendar_html(year, month, events, selected_event)
            + caption
            + """
            <div class="cu-legend">
                <span><i style="width:8px;height:8px;border-radius:50%;background:#536B85;"></i>신청 시작</span>
                <span><i style="width:8px;height:8px;border-radius:50%;background:#F4403D;"></i>신청 마감</span>
                <span><i style="width:18px;height:8px;border-radius:4px;background:#DFE9F1;"></i>신청 기간</span>
                <span><i style="width:12px;height:12px;border-radius:50%;box-shadow:inset 0 0 0 2px #1F1A19;"></i>오늘</span>
            </div>
            """
        )


def upcoming_policy_events(events, limit=3):
    """오늘 이후의 신청 시작 및 마감 일정"""

    today = date.today()
    result = []

    for event in events:

        if event["start"] is not None and event["start"] >= today:
            result.append({**event, "event_date": event["start"], "type": "start"})

        if event["end"] is not None and event["end"] >= today:
            result.append({**event, "event_date": event["end"], "type": "end"})

    result.sort(key=lambda item: item["event_date"])

    return result[:limit]


def render_upcoming_schedules(events):
    """오른쪽 '다가오는 일정' 카드"""

    with st.container(key="mypage_schedule_box"):

        parts = [f"""
        <div class="cu-card-title small">
            {_svg(ICON_PATHS["clock"], size=22, width=2)}
            <span>다가오는 일정</span>
        </div>
        """]

        schedules = upcoming_policy_events(events)

        if not schedules:
            parts.append("""
            <div class="cu-schedule-empty">
                다가오는 신청 일정이 없어요.<br>
                스크랩한 정책의 모집 일정을 확인해 주세요.
            </div>
            """)

        today = date.today()

        for item in schedules:

            day = item["event_date"]
            remain = (day - today).days
            dday = "D-day" if remain == 0 else f"D-{remain}"
            day_text = f"{day.month}월 {day.day}일({WEEKDAY_KO[day.weekday()]})"

            if item["type"] == "start":
                css, tag, label = "start", "시작 예정", "신청 시작"
            else:
                css = "end"
                tag = "마감 임박" if remain <= 7 else "마감 예정"
                label = "신청 마감"

            parts.append(f"""
            <div class="cu-event {css}">
                <span class="cu-event-head">
                    <span class="cu-event-tag">{tag}</span>
                    <span class="cu-dday">{dday}</span>
                </span>
                <span class="cu-event-title">{escape(item["title"])}</span>
                <span class="cu-event-date">{label}: {day_text}</span>
            </div>
            """)

        st.html("".join(parts))


# 6. 세션 상태
today = date.today()

if "mypage_tab" not in st.session_state:
    st.session_state["mypage_tab"] = "내 정책함"

if "mypage_year" not in st.session_state:
    st.session_state["mypage_year"] = today.year

if "mypage_month" not in st.session_state:
    st.session_state["mypage_month"] = today.month


# 7. 기존 상단 네비게이션
render_navbar()


# 8. 마이페이지 메인
with st.container(key="catchup_mypage"):

    # 상단 소개 + 탭별 아이콘
    header_entry = HEADER_ICONS.get(
        st.session_state["mypage_tab"],
        HEADER_ICONS["내 정책함"],
    )
    header_icon = (
        header_entry
        if isinstance(header_entry, str)
        else _as_img(*header_entry)
    )

    st.html(f"""
    <div class="mypage-header">
        <div>
            <h1>마이페이지</h1>
            <p>나만의 정책을 관리하고, 맞춤형 추천과 소식지 설정을 확인해보세요.</p>
        </div>
        <div class="mypage-mascot">{header_icon}</div>
    </div>
    """)


    # 메뉴 탭
    tab_names = [
        "내 정책함",
        "소식지 설정",
        "개인정보 설정",
    ]

    tab_icons = [
        ":material/bookmark:",
        ":material/mail:",
        ":material/person:",
    ]

    tab_columns = st.columns(3, gap="small")

    for i, tab in enumerate(tab_names):

        with tab_columns[i]:

            with st.container(key=f"mypage_tab_{i}"):

                selected = st.session_state["mypage_tab"] == tab

                if st.button(
                    tab,
                    icon=tab_icons[i],
                    key=f"mypage_tab_button_{i}",
                    type="primary" if selected else "secondary",
                    use_container_width=True,
                ):
                    st.session_state["mypage_tab"] = tab
                    st.rerun()

    st.write("")

    # 내 정책함
    if st.session_state["mypage_tab"] == "내 정책함":

        logged_in = is_logged_in()
        saved_ids = []
        my_policies = []
        load_failed = False

        if logged_in:
            saved_ids = [str(policy_id) for policy_id in get_saved_ids()]

            if not st.session_state.get("catchup_scrap_error"):
                try:
                    my_policies = load_my_saved_policies(saved_ids)
                except Exception:
                    load_failed = True

        selected_id = ensure_selected_policy(my_policies)
        my_events = calendar_policy_events(my_policies)

        left_col, right_col = st.columns(
            [1.6, 1],
            gap="medium",
        )

        with left_col:
            render_saved_policies(
                logged_in,
                saved_ids,
                my_policies,
                load_failed,
                selected_id,
            )

        with right_col:
            render_calendar_box(my_policies, my_events, selected_id)
            render_upcoming_schedules(my_events)

        st.html(
            '<p class="cu-footnote">'
            '정책별 최종 신청 자격과 모집 일정은 공식 공고를 확인해 주세요.'
            '</p>'
        )



    # 8. 소식지 설정
    elif st.session_state["mypage_tab"] == "소식지 설정":

        # CATCHUP_NEWSLETTER_CONNECTED_V1

        # ------------------------------------
        # 소식지 레이아웃 선택지 (3·4·5분할)
        # ------------------------------------

        NEWSLETTER_LAYOUTS = {
            "layout_3": "3개 레이아웃",
            "layout_4": "4개 레이아웃",
            "layout_5": "5개 레이아웃",
        }
        DEFAULT_LAYOUT = "layout_3"

        def layout_preview_uri(count):
            """레이아웃 미리보기 그림(SVG)을 CSS 배경용 주소로 만든다."""

            box = 'fill="#F3EEED" stroke="#BDB3B1" stroke-width="1.5" rx="6"'
            blocks = [f'<rect x="12" y="12" width="96" height="56" {box}/>']

            if count == 3:
                blocks += [
                    f'<rect x="12" y="76" width="46" height="62" {box}/>',
                    f'<rect x="62" y="76" width="46" height="62" {box}/>',
                ]
            elif count == 4:
                blocks += [
                    f'<rect x="12" y="76" width="46" height="30" {box}/>',
                    f'<rect x="62" y="76" width="46" height="30" {box}/>',
                    f'<rect x="12" y="112" width="96" height="26" {box}/>',
                ]
            else:
                blocks += [
                    f'<rect x="12" y="76" width="46" height="29" {box}/>',
                    f'<rect x="62" y="76" width="46" height="29" {box}/>',
                    f'<rect x="12" y="109" width="46" height="29" {box}/>',
                    f'<rect x="62" y="109" width="46" height="29" {box}/>',
                ]

            svg = (
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 150">'
                '<rect x="2" y="2" width="116" height="146" rx="10" '
                'fill="#FFFFFF" stroke="#8F8583" stroke-width="2"/>'
                + "".join(blocks)
                + "</svg>"
            )

            encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
            return f"data:image/svg+xml;base64,{encoded}"

        NEWSLETTER_CSS = """
        <style>
        /* 소식지 섹션 카드 */
        [class*="st-key-newsletter_card_"] {
            background: #FFFFFF !important;
            border: 1px solid #F0E4E1 !important;
            border-radius: 20px !important;
            padding: 24px !important;
            margin-bottom: 14px !important;
            box-shadow: none;
        }

        .newsletter-heading {
            display: flex;
            align-items: center;
            gap: 10px;
            color: #1F1A19;
            font-size: 20px;
            font-weight: 900;
        }

        .newsletter-desc {
            margin: 4px 0 14px 34px;
            color: #5E5553;
            font-size: 14px;
            line-height: 1.6;
        }

        .newsletter-detail {
            margin-top: 10px;
            color: #5E5553;
            font-size: 13px;
            line-height: 1.6;
        }

        /* 라디오·체크박스 글씨 */
        [class*="st-key-newsletter_card_"] [data-testid="stRadio"] label p,
        [class*="st-key-newsletter_card_"] [data-testid="stRadio"] label span,
        [class*="st-key-newsletter_card_"] [data-testid="stCheckbox"] label p {
            color: #1F1A19 !important;
            -webkit-text-fill-color: #1F1A19 !important;
            opacity: 1 !important;
            font-size: 15px !important;
            font-weight: 600 !important;
        }

        [class*="st-key-newsletter_card_"] [role="radiogroup"] label {
            opacity: 1 !important;
        }

        [class*="st-key-newsletter_card_"] {
            accent-color: #F4403D;
        }

        /* 소식지 유형: 레이아웃 카드 3개 (카드 전체 클릭) */
        [class*="st-key-newsletter_layout_"] {
            position: relative;
            background: #FFFFFF !important;
            border: 1.5px solid #F0E4E1 !important;
            border-radius: 16px !important;
            padding: 14px 16px !important;
        }

        [class*="st-key-newsletter_layout_"]:hover {
            border-color: #F3B5B8 !important;
        }

        [class*="st-key-newsletter_layout_"]:has([class*="st-key-newsletter_pick_"] button:focus-visible) {
            outline: 3px solid #F4403D;
            outline-offset: 2px;
        }

        [class*="st-key-newsletter_pick_"] {
            position: absolute !important;
            inset: 0 !important;
            z-index: 1;
            width: auto !important;
            margin: 0 !important;
        }

        [class*="st-key-newsletter_pick_"] div,
        [class*="st-key-newsletter_pick_"] button {
            width: 100% !important;
            height: 100% !important;
        }

        [class*="st-key-newsletter_pick_"] button {
            opacity: 0;
            cursor: pointer;
            border: 0 !important;
            background: transparent !important;
        }

        .layout-card-head {
            display: flex;
            align-items: center;
            gap: 8px;
            color: #1F1A19;
            font-size: 15px;
            font-weight: 700;
        }

        .layout-check {
            flex: none;
            width: 20px;
            height: 20px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            background: #FFFFFF;
            border: 1.5px solid #BDB3B1;
            border-radius: 6px;
        }

        .layout-check.on {
            background: #F4403D;
            border-color: #F4403D;
        }

        .layout-preview {
            margin-top: 12px;
        }

        .layout-preview img {
            display: block;
            width: 100%;
            height: 150px;
            object-fit: contain;
        }

        @media (max-width: 640px) {
            .newsletter-desc {
                margin-left: 0;
            }
        }

        /* 하단 버튼 */
        .st-key-newsletter_save button,
        .st-key-newsletter_reset button {
            width: 100% !important;
            min-height: 52px !important;
            border-radius: 12px !important;
        }

        .st-key-newsletter_save button {
            background: #DFE9F1 !important;
            border: 1px solid #DFE9F1 !important;
        }

        .st-key-newsletter_save button:hover {
            background: #CFDDE9 !important;
            border-color: #CFDDE9 !important;
        }

        .st-key-newsletter_save button p {
            color: #1F1A19 !important;
            -webkit-text-fill-color: #1F1A19 !important;
            font-size: 16px !important;
            font-weight: 700 !important;
        }

        .st-key-newsletter_reset button {
            background: #FFFFFF !important;
            border: 1px solid #D9CFCD !important;
        }

        .st-key-newsletter_reset button:hover {
            border-color: #F4403D !important;
        }

        .st-key-newsletter_reset button p {
            color: #1F1A19 !important;
            -webkit-text-fill-color: #1F1A19 !important;
            font-size: 16px !important;
            font-weight: 700 !important;
        }
        </style>
        """

        st.html(NEWSLETTER_CSS)

        # 섹션 제목 아이콘 (선형)
        BELL_OFF_PATHS = (
            '<path d="M8.7 3.7A6 6 0 0 1 18 8c0 2.7.6 4.6 1.3 6"></path>'
            '<path d="M17 17H3s3-2 3-9c0-.5 0-1 .1-1.4"></path>'
            '<path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"></path>'
            '<path d="M2 2l20 20"></path>'
        )

        def newsletter_heading(icon_paths, title, desc):
            return f"""
            <div class="newsletter-heading">
                {_svg(icon_paths, size=24, width=2)}
                <span>{title}</span>
            </div>
            <div class="newsletter-desc">{desc}</div>
            """

        # ------------------------------------
        # 로그인 확인
        # ------------------------------------

        if not is_logged_in():
            st.warning(
                "소식지 설정은 로그인 후 이용할 수 있습니다."
            )

        else:
            user_id = get_current_user_id()

            if not user_id:
                st.error(
                    "로그인 정보를 확인할 수 없습니다. "
                    "다시 로그인해 주세요."
                )
                st.stop()

            # --------------------------------
            # Supabase 설정 불러오기
            # --------------------------------

            try:
                saved_settings = (
                    get_newsletter_preferences()
                )

            except Exception as error:
                st.error(
                    "소식지 설정을 불러오지 못했습니다."
                )
                st.caption(str(error))
                st.stop()

            # --------------------------------
            # 사용자별 세션 초기화
            # --------------------------------

            session_owner = (
                st.session_state.get(
                    "newsletter_settings_owner"
                )
            )

            if session_owner != user_id:

                # 다른 회원이 로그인했으면
                # 이전 회원의 입력값을 제거한다.
                for key in [
                    "newsletter_frequency",
                    "newsletter_type",
                    "newsletter_time",
                    "newsletter_refused",
                ]:
                    st.session_state.pop(
                        key,
                        None,
                    )

                st.session_state[
                    "newsletter_settings_owner"
                ] = user_id

            # 저장된 값으로 기본 입력값 설정
            session_defaults = {
                "newsletter_frequency": (
                    saved_settings["frequency"]
                ),
                "newsletter_type": (
                    saved_settings["newsletter_type"]
                ),
                "newsletter_time": (
                    saved_settings["delivery_time"]
                ),
                "newsletter_refused": (
                    not saved_settings["email_enabled"]
                ),
            }

            for key, value in session_defaults.items():
                if key not in st.session_state:
                    st.session_state[key] = value

            # 예전 값(detailed/simple)이 저장돼 있으면
            # 레이아웃 선택지에 없으므로 기본 레이아웃으로 맞춘다.
            if st.session_state["newsletter_type"] not in NEWSLETTER_LAYOUTS:
                st.session_state["newsletter_type"] = DEFAULT_LAYOUT

            # --------------------------------
            # 초기화 함수
            # --------------------------------

            def reset_newsletter_draft():
                """
                화면 입력값만 기본값으로 초기화한다.

                실제 DB 설정은 '설정 저장'을
                눌렀을 때만 변경한다.
                """

                defaults = (
                    DEFAULT_NEWSLETTER_SETTINGS
                )

                st.session_state[
                    "newsletter_frequency"
                ] = defaults["frequency"]

                default_type = defaults["newsletter_type"]

                st.session_state[
                    "newsletter_type"
                ] = (
                    default_type
                    if default_type in NEWSLETTER_LAYOUTS
                    else DEFAULT_LAYOUT
                )

                st.session_state[
                    "newsletter_time"
                ] = defaults["delivery_time"]

                st.session_state[
                    "newsletter_refused"
                ] = not defaults["email_enabled"]

            def choose_layout(value):
                """레이아웃 카드 클릭 콜백"""
                st.session_state["newsletter_type"] = value

            # 선택된 레이아웃 카드 강조
            st.html(f"""
            <style>
            .st-key-newsletter_layout_{st.session_state["newsletter_type"]} {{
                background: #FDECEB !important;
                border-color: #F4403D !important;
                box-shadow: none;
            }}
            </style>
            """)

            # --------------------------------
            # 설정 입력 ('설정 저장'을 눌러야 DB에 반영)
            # --------------------------------

            with st.container(key="newsletter_settings_box"):

                # 1. 발송 주기
                with st.container(
                    key="newsletter_card_frequency"
                ):

                    st.html(newsletter_heading(
                        ICON_PATHS["calendar"],
                        "소식지 주기 설정",
                        "맞춤 정책 소식지를 받아보는 주기를 선택해 주세요.",
                    ))

                    st.radio(
                        "발송 주기",
                        options=[
                            "monthly",
                            "biweekly",
                        ],
                        format_func=lambda value: {
                            "monthly":
                                "1달에 1번 (매월 1일 발송)",
                            "biweekly":
                                "월 2회 (매월 1일, 15일 발송)",
                        }[value],
                        key="newsletter_frequency",
                        horizontal=True,
                        label_visibility="collapsed",
                    )

                # 2. 소식지 유형 (레이아웃)
                with st.container(
                    key="newsletter_card_type"
                ):

                    st.html(newsletter_heading(
                        ICON_PATHS["layers"],
                        "소식지 유형 선택",
                        "받아볼 소식지의 구성 형태를 선택해 주세요.",
                    ))

                    layout_columns = st.columns(3, gap="small")

                    for column, (value, label) in zip(
                        layout_columns,
                        NEWSLETTER_LAYOUTS.items(),
                    ):
                        with column:
                            with st.container(
                                key=f"newsletter_layout_{value}"
                            ):
                                is_on = (
                                    st.session_state["newsletter_type"] == value
                                )

                                # 카드 전체를 덮는 투명 선택 버튼
                                st.button(
                                    f"{label} 선택",
                                    key=f"newsletter_pick_{value}",
                                    on_click=choose_layout,
                                    args=(value,),
                                )

                                check_icon = (
                                    _svg(
                                        '<path d="M5 12l5 5 9-10"></path>',
                                        size=14,
                                        color="#FFFFFF",
                                        width=3,
                                    )
                                    if is_on
                                    else ""
                                )

                                count = int(value.split("_")[1])
                                check_class = "layout-check on" if is_on else "layout-check"

                                st.html(f"""
                                <div class="layout-card-head">
                                    <span class="{check_class}">{check_icon}</span>
                                    <span>{label}</span>
                                </div>
                                <div class="layout-preview">
                                    <img src="{layout_preview_uri(count)}" alt="{label} 미리보기">
                                </div>
                                """)

                    st.html("""
                    <div class="newsletter-detail">
                        선택한 레이아웃에 맞춰 소식지에 정책이 배치돼요.
                        맨 위 큰 칸에 가장 먼저 보여줄 정책이 들어가요.
                    </div>
                    """)

                # 3. 수신 시간
                with st.container(
                    key="newsletter_card_time"
                ):

                    st.html(newsletter_heading(
                        ICON_PATHS["clock"],
                        "수신 시간 설정",
                        "소식지를 받아볼 시간을 선택해 주세요.",
                    ))

                    st.radio(
                        "수신 시간",
                        options=[
                            "08:00",
                            "17:00",
                        ],
                        format_func=lambda value: {
                            "08:00": "오전 8시",
                            "17:00": "오후 5시",
                        }[value],
                        key="newsletter_time",
                        horizontal=True,
                        label_visibility="collapsed",
                    )

                    st.caption(
                        "발송 시간은 한국 시간 기준이에요."
                    )

                # 4. 수신 거부
                with st.container(
                    key="newsletter_card_refuse"
                ):

                    st.html(newsletter_heading(
                        BELL_OFF_PATHS,
                        "수신 거부 설정",
                        "소식지 수신 여부를 설정할 수 있어요.",
                    ))

                    st.radio(
                        "수신 여부",
                        options=[False, True],
                        format_func=lambda refused: (
                            "수신 거부" if refused else "수신 동의"
                        ),
                        key="newsletter_refused",
                        horizontal=True,
                        label_visibility="collapsed",
                    )

                    st.caption(
                        "수신 거부를 선택하고 저장하면 소식지 발송이 중단돼요. "
                        "수신 동의로 저장하면 이메일 수신에 동의한 것으로 처리돼요."
                    )
                    st.markdown(
                        """
                        <div style="display:flex;align-items:center;gap:8px;margin:14px 4px 6px;
                                    font-size:13px;color:#536B85;">
                        <span style="display:inline-flex;align-items:center;justify-content:center;
                                    width:18px;height:18px;border-radius:50%;background:#F4403D;
                                    color:#fff;font-size:12px;font-weight:800;flex:none;">!</span>
                        개인정보 설정 - 나의 조건 설정을 모두 설정하셔야 맞춤 레터가 발송됩니다.
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                    

                # 5. 하단 버튼
                reset_col, save_col = st.columns(
                    2,
                    gap="small",
                )

                with reset_col:
                    with st.container(
                        key="newsletter_reset"
                    ):
                        reset_clicked = st.button(
                            "초기화",
                            key="newsletter_reset_button",
                            use_container_width=True,
                            on_click=reset_newsletter_draft,
                        )

                with save_col:
                    with st.container(
                        key="newsletter_save"
                    ):
                        save_clicked = st.button(
                            "설정 저장",
                            key="newsletter_save_button",
                            use_container_width=True,
                        )

            # --------------------------------
            # 초기화 안내
            # --------------------------------

            if reset_clicked:
                st.info(
                    "입력값을 기본값으로 초기화했습니다. "
                    "저장하려면 '설정 저장'을 눌러 주세요."
                )

            # --------------------------------
            # Supabase 설정 저장
            # --------------------------------

            if save_clicked:

                try:
                    values = {
                        "frequency": (
                            st.session_state[
                                "newsletter_frequency"
                            ]
                        ),
                        "newsletter_type": (
                            st.session_state[
                                "newsletter_type"
                            ]
                        ),
                        "delivery_time": (
                            st.session_state[
                                "newsletter_time"
                            ]
                        ),
                        "email_enabled": (
                            not st.session_state[
                                "newsletter_refused"
                            ]
                        ),
                    }

                    save_newsletter_preferences(
                        values
                    )

                    st.success(
                        "소식지 설정이 저장되었습니다."
                    )

                except Exception as error:
                    st.error(
                        "소식지 설정 저장에 실패했습니다."
                    )
                    st.caption(str(error))






    # 9. 개인정보 설정

    elif st.session_state["mypage_tab"] == "개인정보 설정":

        # --------------------------------------------
        # 개인정보 설정 전용 디자인
        # --------------------------------------------

        st.html("""
        <style>
        .mypref-heading {
            display: flex;
            align-items: center;
            gap: 10px;
            color: #1F1A19;
            font-size: 20px;
            font-weight: 900;
            margin-bottom: 7px;
        }

        .mypref-description {
            color: #777777;
            font-size: 13px;
            margin-bottom: 18px;
        }

        .mypref-section-title {
            font-size: 16px;
            font-weight: 850;
            color: #252525;
            margin: 14px 0 7px;
        }

        .mypref-divider {
            height: 1px;
            background: #F0E9EA;
            margin: 18px 0;
        }

        [class*="st-key-mypref_panel_"] {
            background: #FFFFFF !important;
            border: 1px solid #F1E8EA !important;
            border-radius: 19px !important;
            padding: 22px !important;
        }

        [class*="st-key-mypref_panel_"]
        [data-testid="stWidgetLabel"] p {
            color: #252525 !important;
            font-weight: 800 !important;
        }

        [class*="st-key-mypref_panel_"]
        [data-testid="stTextInput"] input {
            background: #FFFFFF !important;
            color: #252525 !important;
        }

        [class*="st-key-mypref_panel_"]
        [data-testid="stFormSubmitButton"] button {
            background: #DFE9F1 !important;
            border: none !important;
            border-radius: 10px !important;
            min-height: 45px !important;
        }

        [class*="st-key-mypref_panel_"]
        [data-testid="stFormSubmitButton"] button p {
            color: #1F1A19 !important;
            -webkit-text-fill-color: #1F1A19 !important;
            font-weight: 850 !important;
        }

        [class*="st-key-mypref_panel_"]
        [data-testid="stFormSubmitButton"] button:hover {
            background: #CFDDE9 !important;
        }
        </style>
        """)

        # --------------------------------------------
        # 로그인 확인
        # --------------------------------------------

        if not is_logged_in():
            st.warning(
                "개인정보 설정은 로그인 후 이용할 수 있습니다."
            )

        else:
            user_id = get_current_user_id()

            if not user_id:
                st.error(
                    "로그인 세션을 확인할 수 없습니다. "
                    "다시 로그인해 주세요."
                )
                st.stop()

            # ----------------------------------------
            # 기존 회원 프로필 조회
            # ----------------------------------------

            profile = {}

            try:
                response = (
                    get_supabase()
                    .table("profiles")
                    .select("name, phone, region, interests")
                    .eq("user_id", user_id)
                    .limit(1)
                    .execute()
                )

                if response.data:
                    profile = response.data[0]

            except Exception:
                st.warning(
                    "기본 회원정보를 불러오지 못했습니다."
                )

            email = (
                st.session_state.get("cu_user_email")
                or ""
            )

            # ----------------------------------------
            # 기존 맞춤정책 조건 조회
            # ----------------------------------------

            try:
                preferences = get_user_preferences() or {}

            except Exception as error:
                st.error(
                    "저장된 맞춤정책 조건을 불러오지 못했습니다."
                )
                st.caption(str(error))
                st.stop()

            # ----------------------------------------
            # 검색 페이지와 동일한 선택 항목
            # ----------------------------------------

            region_options = [
                "전체", "서울", "경기", "인천", "부산",
                "대구", "대전", "광주", "울산", "세종",
                "강원", "충북", "충남", "전북", "전남",
                "경북", "경남", "제주",
            ]

            # 시·군·구: '경기 고양시' 형식. '전체'면 시·도 전체
            sigungu_options = ["전체"] + build_sigungu_options(
                tuple(region_options[1:])
            )

            marriage_options = [
                "전체", "미혼", "기혼",
            ]

            education_options = [
                "제한없음", "고졸 이하", "고교 재학",
                "고졸", "대학 재학", "대학 휴학",
                "대학 졸업", "대학원 재학",
                "대학원 졸업", "기타",
            ]

            employment_options = [
                "제한없음", "재직자", "자영업자",
                "미취업자", "프리랜서", "일용근로자",
                "예비창업자", "단기근로자",
                "농업종사자", "기타",
            ]

            special_options = [
                "제한없음", "중소기업", "여성",
                "기초생활수급자", "한부모가정",
                "장애인", "농업인", "군인",
                "지역인재", "기타",
            ]

            interest_options = [
                "전체", "일자리", "주거",
                "교육·자립훈련", "금융·복지·문화",
                "참여·기타",
            ]

            # ----------------------------------------
            # 저장값을 화면용 세션에 불러오기
            # ----------------------------------------

            key_prefix = "mypref_"

            saved_region = (
                preferences.get("region")
                or profile.get("region")
                or "전체"
            )

            defaults = {
                "region": saved_region,
                "sigungu": (
                    f"{saved_region} {preferences.get('sigungu')}"
                    if preferences.get("sigungu") and saved_region != "전체"
                    else "전체"
                ),
                "birthdate": preferences.get("birthdate"),
                "marital": (
                    preferences.get("marital")
                    or "전체"
                ),
                "income_min": preferences.get("income_min"),
                "income_max": preferences.get("income_max"),
                "education": (
                    preferences.get("education")
                    or "제한없음"
                ),
                "employment": (
                    preferences.get("employment")
                    or ["제한없음"]
                ),
                "special": (
                    preferences.get("special")
                    or ["제한없음"]
                ),
                "interests": (
                    preferences.get("interests")
                    or profile.get("interests")
                    or ["전체"]
                ),
            }

            # 다른 계정 로그인 시, 또는 방금 저장했을 때 입력값을 저장값으로 다시 채움
            owner_key = "mypref_owner"

            if (
                st.session_state.get(owner_key) != user_id
                or st.session_state.get("mypref_reload")
            ):
                for field in defaults:
                    st.session_state.pop(
                        key_prefix + field,
                        None,
                    )

                st.session_state[owner_key] = user_id
                st.session_state.pop("mypref_reload", None)

            for field, value in defaults.items():
                widget_key = key_prefix + field

                if widget_key not in st.session_state:
                    if field == "birthdate":
                        value = (
                            date.fromisoformat(value)
                            if isinstance(value, str) and value
                            else value
                        )

                    if field in (
                        "employment", "special", "interests"
                    ):
                        if not isinstance(value, list):
                            value = [str(value)]

                    st.session_state[widget_key] = value

            # 저장값이 현재 선택지와 달라도
            # 위젯 오류가 나지 않도록 정리
            for field, options, fallback in [
                ("region", region_options, "전체"),
                ("sigungu", sigungu_options, "전체"),
                ("marital", marriage_options, "전체"),
                ("education", education_options, "제한없음"),
            ]:
                widget_key = key_prefix + field

                if st.session_state[widget_key] not in options:
                    st.session_state[widget_key] = fallback

            for field, options, fallback in [
                ("employment", employment_options, "제한없음"),
                ("special", special_options, "제한없음"),
                ("interests", interest_options, "전체"),
            ]:
                widget_key = key_prefix + field

                values = st.session_state[widget_key]

                values = [
                    item for item in values
                    if item in options
                ]

                st.session_state[widget_key] = (
                    values or [fallback]
                )

            # ----------------------------------------
            # 기본 정보 영역
            # ----------------------------------------



            # CATCHUP_PROFILE_DISPLAY_FIX_V1

            st.html("""
            <style>

            /* 기본 정보 카드의 비활성화된 입력칸 */
            .st-key-mypref_panel_basic
            [data-testid="stTextInput"] input {
                color: #252525 !important;
                -webkit-text-fill-color: #252525 !important;
                background-color: #F7F7F8 !important;
                opacity: 1 !important;
                border: 1px solid #E1E1E5 !important;
                border-radius: 9px !important;
                font-weight: 550 !important;
            }

            .st-key-mypref_panel_basic
            [data-testid="stTextInput"] input:disabled {
                color: #252525 !important;
                -webkit-text-fill-color: #252525 !important;
                background-color: #F7F7F8 !important;
                opacity: 1 !important;
                cursor: default !important;
            }

            /* 입력칸의 라벨 */
            .st-key-mypref_panel_basic
            [data-testid="stWidgetLabel"] p {
                color: #252525 !important;
                -webkit-text-fill-color: #252525 !important;
                opacity: 1 !important;
                font-weight: 800 !important;
            }

            /* 비밀번호 수정 / 번호 수정 버튼 */
            [class*="st-key-mypref_password_edit_btn"] button,
            [class*="st-key-mypref_phone_edit_btn"] button {
                background: #FFFFFF !important;
                border: 1px solid #D9D9DF !important;
                border-radius: 6px !important;
                box-shadow: none !important;
                min-height: 42px !important;
            }

            [class*="st-key-mypref_password_edit_btn"] button p,
            [class*="st-key-mypref_phone_edit_btn"] button p,
            [class*="st-key-mypref_password_edit_btn"] button span,
            [class*="st-key-mypref_phone_edit_btn"] button span {
                color: #252525 !important;
                -webkit-text-fill-color: #252525 !important;
                opacity: 1 !important;
                font-weight: 800 !important;
            }

            [class*="st-key-mypref_password_edit_btn"] button:hover,
            [class*="st-key-mypref_phone_edit_btn"] button:hover {
                background: #FDECEB !important;
                border-color: #F4403D !important;
            }

            </style>
            """)

            # ------------------------------------
            # 회원정보 표시값 준비
            # ------------------------------------

            display_name = (
                profile.get("name") or ""
            )

            display_phone = (
                profile.get("phone") or ""
            )

            # profiles에 정보가 없다면
            # 회원가입 당시 Auth에 저장한
            # 사용자 메타데이터도 확인한다.
            if not display_name or not display_phone:
                try:
                    auth_result = (
                        get_supabase().auth.get_user()
                    )

                    auth_user = auth_result.user

                    if (
                        auth_user is not None
                        and str(auth_user.id) == str(user_id)
                    ):
                        metadata = (
                            auth_user.user_metadata or {}
                        )

                        if not display_name:
                            display_name = (
                                metadata.get("name")
                                or metadata.get("full_name")
                                or ""
                            )

                        if not display_phone:
                            display_phone = (
                                metadata.get("phone")
                                or ""
                            )

                except Exception:
                    # Auth 메타데이터를 불러오지
                    # 못해도 기존 프로필 조회값 유지
                    pass

            # CATCHUP_BASIC_INFO_V1

            with st.container(
                key="mypref_panel_basic"
            ):

                st.html(f"""
                <div class="mypref-heading">
                    {_svg('<circle cx="12" cy="8" r="4"></circle><path d="M4 21v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1"></path>', size=24, width=2)}
                    <span>기본 정보</span>
                </div>
                <div class="mypref-description">
                    계정에 등록된 기본 정보를 확인하고
                    변경할 수 있습니다.
                </div>
                """)

                # ------------------------------------
                # 이메일 (수정 불가)
                # ------------------------------------

                st.text_input(
                    "아이디 (이메일)",
                    value=email,
                    disabled=True,
                    key="mypref_email_display",
                )

                # ------------------------------------
                # 이름 (수정 불가)
                # ------------------------------------

                st.text_input(
                    "이름 (실명)",
                    value=display_name,
                    disabled=True,
                    key="mypref_name_display",
                )

                # ------------------------------------
                # 사용자별 수정 상태
                # ------------------------------------

                if (
                    st.session_state.get(
                        "mypref_basic_owner"
                    ) != user_id
                ):
                    st.session_state[
                        "mypref_basic_owner"
                    ] = user_id

                    st.session_state[
                        "mypref_edit_password"
                    ] = False

                    st.session_state[
                        "mypref_edit_phone"
                    ] = False

                # ------------------------------------
                # 비밀번호 + 수정 버튼
                # ------------------------------------

                password_col, password_btn_col = (
                    st.columns(
                        [4, 1.35],
                        gap="small",
                        vertical_alignment="bottom",
                    )
                )

                with password_col:
                    st.text_input(
                        "비밀번호",
                        value="••••••••••••",
                        disabled=True,
                        key="mypref_password_display",
                    )

                with password_btn_col:
                    if st.session_state.get("mypref_edit_password", False):
                        st.html(
                            "<style>.st-key-mypref_password_edit_btn button p::after"
                            "{transform: rotate(180deg);}</style>"
                        )
                    if st.button(
                        "비밀번호 수정",
                        key="mypref_password_edit_btn",
                        use_container_width=True,
                    ):
                        # CATCHUP_PROFILE_DROPDOWN_V1
                        was_open = st.session_state.get(
                            "mypref_edit_password",
                            False,
                        )

                        st.session_state[
                            "mypref_edit_password"
                        ] = not was_open

                        # 비밀번호 폼을 열면 번호 폼은 접기
                        if not was_open:
                            st.session_state[
                                "mypref_edit_phone"
                            ] = False

                # ------------------------------------
                # 비밀번호 수정 폼
                # ------------------------------------

                if st.session_state.get(
                    "mypref_edit_password",
                    False,
                ):

                    with st.form(
                        "mypref_password_form"
                    ):

                        st.markdown(
                            "**비밀번호 변경**"
                        )

                        current_password = st.text_input(
                            "현재 비밀번호",
                            type="password",
                        )

                        new_password = st.text_input(
                            "새 비밀번호",
                            type="password",
                        )

                        confirm_password = st.text_input(
                            "새 비밀번호 확인",
                            type="password",
                        )

                        password_submit = (
                            st.form_submit_button(
                                "비밀번호 변경하기",
                                use_container_width=True,
                            )
                        )

                    if password_submit:

                        if not current_password:
                            st.error(
                                "현재 비밀번호를 입력해 주세요."
                            )

                        elif len(new_password) < 8:
                            st.error(
                                "새 비밀번호는 8자 이상으로 "
                                "입력해 주세요."
                            )

                        elif (
                            new_password
                            != confirm_password
                        ):
                            st.error(
                                "새 비밀번호가 일치하지 않습니다."
                            )

                        elif (
                            new_password
                            == current_password
                        ):
                            st.error(
                                "현재 비밀번호와 다른 "
                                "비밀번호를 입력해 주세요."
                            )

                        else:
                            try:
                                client = get_supabase()

                                # 현재 비밀번호 확인
                                auth_response = (
                                    client.auth.sign_in_with_password({
                                        "email": email,
                                        "password": current_password,
                                    })
                                )

                                if (
                                    not auth_response.user
                                    or str(
                                        auth_response.user.id
                                    ) != str(user_id)
                                ):
                                    raise PermissionError(
                                        "계정 확인에 실패했습니다."
                                    )

                                # Supabase Auth 비밀번호 변경
                                client.auth.update_user({
                                    "password": new_password,
                                })

                                st.session_state[
                                    "mypref_edit_password"
                                ] = False

                                st.success(
                                    "비밀번호가 변경되었습니다."
                                )

                            except Exception as error:
                                st.error(
                                    "비밀번호 변경에 실패했습니다."
                                )
                                st.caption(str(error))

                # ------------------------------------
                # 전화번호 + 수정 버튼
                # ------------------------------------

                phone_col, phone_btn_col = st.columns(
                    [4, 1.35],
                    gap="small",
                    vertical_alignment="bottom",
                )

                with phone_col:
                    st.text_input(
                        "핸드폰 번호",
                        value=display_phone,
                        disabled=True,
                        key="mypref_phone_display",
                    )

                with phone_btn_col:
                    if st.session_state.get("mypref_edit_phone", False):
                        st.html(
                            "<style>.st-key-mypref_phone_edit_btn button p::after"
                            "{transform: rotate(180deg);}</style>"
                        )
                    if st.button(
                        "번호 수정",
                        key="mypref_phone_edit_btn",
                        use_container_width=True,
                    ):
                        was_open = st.session_state.get(
                            "mypref_edit_phone",
                            False,
                        )

                        st.session_state[
                            "mypref_edit_phone"
                        ] = not was_open

                        # 번호 폼을 열면 비밀번호 폼은 접기
                        if not was_open:
                            st.session_state[
                                "mypref_edit_password"
                            ] = False

                # ------------------------------------
                # 전화번호 수정 폼
                # ------------------------------------

                if st.session_state.get(
                    "mypref_edit_phone",
                    False,
                ):

                    with st.form(
                        "mypref_phone_form"
                    ):

                        st.markdown(
                            "**핸드폰 번호 변경**"
                        )

                        new_phone = st.text_input(
                            "변경할 번호",
                            value=(
                                profile.get("phone")
                                or ""
                            ),
                            placeholder="010-1234-5678",
                        )

                        phone_submit = (
                            st.form_submit_button(
                                "번호 저장",
                                use_container_width=True,
                            )
                        )

                    if phone_submit:

                        import re

                        cleaned_phone = re.sub(
                            r"[^0-9]",
                            "",
                            new_phone,
                        )

                        if not re.fullmatch(
                            r"01[016789][0-9]{7,8}",
                            cleaned_phone,
                        ):
                            st.error(
                                "올바른 휴대전화 번호를 "
                                "입력해 주세요."
                            )

                        else:
                            try:
                                formatted_phone = (
                                    cleaned_phone[:3]
                                    + "-"
                                    + cleaned_phone[3:-4]
                                    + "-"
                                    + cleaned_phone[-4:]
                                )

                                response = (
                                    get_supabase()
                                    .table("profiles")
                                    .update({
                                        "phone": formatted_phone
                                    })
                                    .eq("user_id", user_id)
                                    .select("phone")
                                    .execute()
                                )

                                if not response.data:
                                    raise RuntimeError(
                                        "수정할 회원정보를 "
                                        "찾지 못했습니다."
                                    )

                                st.session_state[
                                    "mypref_edit_phone"
                                ] = False

                                st.session_state[
                                    "mypref_phone_saved"
                                ] = True

                                st.rerun()

                            except Exception as error:
                                st.error(
                                    "전화번호 저장에 실패했습니다."
                                )
                                st.caption(str(error))

                if st.session_state.pop(
                    "mypref_phone_saved",
                    False,
                ):
                    st.success(
                        "전화번호가 변경되었습니다."
                    )

            st.write("")


            # ----------------------------------------
            # 나의 조건 설정 영역
            # ----------------------------------------

            with st.container(
                key="mypref_panel_conditions"
            ):
                st.html(f"""
                <div class="mypref-heading">
                    {_svg('<path d="M3 6h9M16 6h5M3 12h3M10 12h11M3 18h11M18 18h3"></path><circle cx="14" cy="6" r="2"></circle><circle cx="8" cy="12" r="2"></circle><circle cx="16" cy="18" r="2"></circle>', size=24, width=2)}
                    <span>나의 조건 설정</span>
                </div>
                <div class="mypref-description">
                    맞춤정책 추천에 사용할 조건을
                    저장해 주세요.
                </div>
                """)

                with st.form(
                    key="mypref_profile_form"
                ):
                    first, middle, second = st.columns(3)

                    with first:
                        st.selectbox(
                            "지역",
                            region_options,
                            key="mypref_region",
                        )

                    with middle:
                        st.selectbox(
                            "시·군·구",
                            sigungu_options,
                            key="mypref_sigungu",
                            help=(
                                "시·군·구를 고르면 지역(시·도)도 "
                                "그에 맞춰 저장돼요. 이름을 입력해 찾을 수 있어요."
                            ),
                        )

                    with second:
                        st.selectbox(
                            "혼인여부",
                            marriage_options,
                            key="mypref_marital",
                        )

                    birth_col, income_col = st.columns(2)

                    with birth_col:
                        st.date_input(
                            "생년월일",
                            value=None,
                            min_value=date(1970, 1, 1),
                            max_value=date.today(),
                            format="YYYY-MM-DD",
                            key="mypref_birthdate",
                        )

                    with income_col:
                        income_left, income_right = (
                            st.columns(2)
                        )

                        with income_left:
                            st.number_input(
                                "최소 연소득 (만원)",
                                min_value=0,
                                max_value=1000000,
                                value=None,
                                step=100,
                                key="mypref_income_min",
                            )

                        with income_right:
                            st.number_input(
                                "최대 연소득 (만원)",
                                min_value=0,
                                max_value=1000000,
                                value=None,
                                step=100,
                                key="mypref_income_max",
                            )

                    st.html(
                        '<div class="mypref-divider"></div>'
                    )

                    st.selectbox(
                        "학력",
                        education_options,
                        key="mypref_education",
                    )

                    st.multiselect(
                        "취업상태",
                        employment_options,
                        key="mypref_employment",
                    )

                    st.multiselect(
                        "특화분야",
                        special_options,
                        key="mypref_special",
                    )

                    st.multiselect(
                        "관심분야",
                        interest_options,
                        key="mypref_interests",
                    )

                    st.caption(
                        "학력, 취업상태, 특화분야, 관심분야는 "
                        "맞춤정책 검색 페이지의 선택 항목과 "
                        "동일한 기준을 사용합니다."
                    )

                    submitted = st.form_submit_button(
                        "변경 사항 저장",
                        use_container_width=True,
                    )

                # ------------------------------------
                # Supabase 저장
                # ------------------------------------

                if st.session_state.pop("mypref_saved_notice", False):
                    st.success(
                        "나의 조건이 저장되었습니다."
                    )

                if submitted:

                    try:
                        # 제한없음 / 전체는 단독으로 저장
                        def normalize_choices(
                            values,
                            default,
                        ):
                            values = list(values or [])

                            if (
                                default in values
                                and len(values) > 1
                            ):
                                values.remove(default)

                            return values or [default]

                        values = {
                            "region": st.session_state[
                                "mypref_region"
                            ],
                            "birthdate": st.session_state[
                                "mypref_birthdate"
                            ],
                            "marital": st.session_state[
                                "mypref_marital"
                            ],
                            "income_min": st.session_state[
                                "mypref_income_min"
                            ],
                            "income_max": st.session_state[
                                "mypref_income_max"
                            ],
                            "education": st.session_state[
                                "mypref_education"
                            ],
                            "employment": normalize_choices(
                                st.session_state[
                                    "mypref_employment"
                                ],
                                "제한없음",
                            ),
                            "special": normalize_choices(
                                st.session_state[
                                    "mypref_special"
                                ],
                                "제한없음",
                            ),
                            "interests": normalize_choices(
                                st.session_state[
                                    "mypref_interests"
                                ],
                                "전체",
                            ),
                        }

                        # 시·군·구를 골랐으면 그 시·도로 지역을 맞춘다
                        sigungu_label = st.session_state.get(
                            "mypref_sigungu", "전체"
                        )
                        values["sigungu"] = None

                        if sigungu_label and sigungu_label != "전체":
                            (
                                values["region"],
                                values["sigungu"],
                            ) = sigungu_label.split(" ", 1)

                        save_user_preferences(values)

                        st.session_state["mypref_reload"] = True
                        st.session_state["mypref_saved_notice"] = True

                    except Exception as error:
                        st.error(
                            "조건 저장에 실패했습니다."
                        )
                        st.caption(str(error))

                    # 저장값(시·군·구에 맞춘 지역 포함)으로 화면을 다시 채움
                    if st.session_state.get("mypref_reload"):
                        st.rerun()
