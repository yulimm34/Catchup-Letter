
import calendar
from datetime import date
from pathlib import Path

import streamlit as st

from src.navbar import render_navbar


# ============================================================
# 1. 페이지 설정
# ============================================================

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


# ============================================================
# 2. 마이페이지 CSS
# ============================================================

PAGE_CSS = """
<style>

/* 기본 화면 */

.stApp {
    background: #FFFBFC !important;
    color: #202020 !important;
}

[data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"] {
    display: none !important;
}

.block-container {
    max-width: 1140px !important;
    padding-top: 80px !important;
    padding-bottom: 55px !important;
}

.st-key-catchup_mypage {
    max-width: 1060px;
    margin: 0 auto;
}


/* 마이페이지 헤더 */

.mypage-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 20px;
    padding: 27px 12px 24px;
}

.mypage-header h1 {
    color: #202020;
    font-size: 38px;
    font-weight: 900;
    letter-spacing: -1.8px;
    margin: 0 0 13px;
}

.mypage-header p {
    font-size: 14px;
    color: #555555;
    line-height: 1.6;
    margin: 0;
}

.mypage-envelope {
    position: relative;
    width: 145px;
    height: 100px;
    flex-shrink: 0;
    display: flex;
    align-items: center;
    justify-content: center;
}

.mypage-envelope::before {
    content: "";
    position: absolute;
    width: 130px;
    height: 80px;
    border-radius: 50%;
    background: #FFE7EA;
    transform: rotate(-20deg);
}

.mypage-envelope span {
    position: relative;
    font-size: 75px;
    line-height: 1;
}


/* 상단 메뉴 버튼 */

[class*="st-key-mypage_tab_"] button {
    min-height: 54px !important;
    width: 100% !important;

    background: #FFFFFF !important;
    border: 1px solid #F0E9EA !important;
    border-radius: 14px !important;

    box-shadow: 0 5px 15px rgba(40,20,20,.04) !important;
}

[class*="st-key-mypage_tab_"] button p {
    color: #252525 !important;
    -webkit-text-fill-color: #252525 !important;
    font-size: 15px !important;
    font-weight: 800 !important;
}

[class*="st-key-mypage_tab_"] button[kind="primary"] {
    background: #FFF2F3 !important;
    border: 1.5px solid #F02631 !important;
    box-shadow: 0 3px 0 #F02631 !important;
}

[class*="st-key-mypage_tab_"] button[kind="primary"] p {
    color: #EF2330 !important;
    -webkit-text-fill-color: #EF2330 !important;
}

[class*="st-key-mypage_tab_"] button:hover {
    border-color: #F02631 !important;
}


/* 공통 카드 */

.mypage-card {
    background: #FFFFFF;
    border: 1px solid #F1E8EA;
    border-radius: 19px;

    padding: 21px;
    box-shadow: 0 5px 20px rgba(40,20,20,.035);
}

.mypage-card-title {
    display: flex;
    align-items: center;
    gap: 10px;

    color: #222222;
    font-size: 21px;
    font-weight: 900;

    margin: 0 0 17px;
}

.mypage-title-icon {
    color: #F02631;
    font-size: 25px;
    line-height: 1;
}

.mypage-count {
    color: #888888;
    font-size: 14px;
    font-weight: 700;
}


/* 내 정책함 */

.mypage-scrap-card {
    min-height: 530px;
}

.mypage-empty {
    background: #FFFDFD;
    border: 1px dashed #F0DDDF;
    border-radius: 15px;

    min-height: 360px;

    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;

    text-align: center;
    gap: 11px;
    padding: 20px;
}

.mypage-empty-icon {
    font-size: 41px;
    color: #ED2935;
    line-height: 1.3;
}

.mypage-empty strong {
    color: #282828;
    font-size: 17px;
    font-weight: 850;
}

.mypage-empty p {
    color: #888888;
    font-size: 13px;
    line-height: 1.7;
    margin: 0;
}


/* 달력 */

.mypage-calendar-card {
    margin-bottom: 14px;
}

.mypage-month-title {
    text-align: center;
    color: #202020;
    font-size: 17px;
    font-weight: 900;
    line-height: 35px;
}

[class*="st-key-mypage_month_"] button {
    width: 100% !important;
    min-height: 33px !important;
    background: #FFFFFF !important;

    border: none !important;
    border-radius: 8px !important;
    box-shadow: none !important;
}

[class*="st-key-mypage_month_"] button p {
    color: #252525 !important;
    font-weight: 900 !important;
}

[class*="st-key-mypage_month_"] button:hover {
    background: #FFF0F2 !important;
}

.mypage-calendar-grid {
    display: grid;
    grid-template-columns: repeat(7, minmax(0, 1fr));
    gap: 3px;
    width: 100%;
}

.mypage-calendar-weekday,
.mypage-calendar-day {
    min-height: 36px;

    display: flex;
    align-items: center;
    justify-content: center;

    border-radius: 10px;
    font-size: 12px;
    text-align: center;
}

.mypage-calendar-weekday {
    font-weight: 850;
    color: #252525;
}

.mypage-calendar-weekday.sun {
    color: #F02631;
}

.mypage-calendar-weekday.sat {
    color: #4273ED;
}

.mypage-calendar-day {
    font-weight: 650;
    color: #303030;
}

.mypage-calendar-day.muted {
    color: #CACACA;
}

.mypage-calendar-day.today {
    background: #EF2935;
    color: #FFFFFF;
    font-weight: 900;
}

.mypage-calendar-legend {
    display: flex;
    justify-content: center;
    flex-wrap: wrap;
    gap: 15px;

    margin-top: 17px;

    color: #777777;
    font-size: 11px;
}

.mypage-legend-dot {
    display: inline-block;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    margin-right: 5px;
    vertical-align: middle;
}

.mypage-calendar-note {
    margin-top: 13px;
    color: #999999;
    text-align: center;
    font-size: 11px;
    line-height: 1.6;
}


/* 다가오는 일정 */

.mypage-schedule-card {
    min-height: 155px;
}

.mypage-schedule-empty {
    background: #FFF9FA;
    border-radius: 12px;

    padding: 28px 12px;
    text-align: center;

    color: #888888;
    font-size: 13px;
    line-height: 1.8;
}


/* 설정 탭 */

.mypage-setting-panel {
    min-height: 310px;
}

.mypage-setting-panel h3 {
    font-size: 21px;
    color: #242424;
    margin: 0 0 15px;
}

.mypage-setting-panel p {
    color: #777777;
    font-size: 14px;
    line-height: 1.9;
}

.mypage-setting-placeholder {
    background: #FFF7F8;
    padding: 25px;
    border-radius: 12px;
    margin-top: 23px;
    text-align: center;

    color: #888888;
    font-size: 13px;
}


/* 반응형 */

@media (max-width: 768px) {

    .block-container {
        padding-top: 65px !important;
    }

    .mypage-header {
        padding: 20px 5px 15px;
    }

    .mypage-header h1 {
        font-size: 30px;
    }

    .mypage-header p {
        font-size: 12px;
    }

    .mypage-envelope {
        width: 92px;
        height: 75px;
    }

    .mypage-envelope span {
        font-size: 54px;
    }

    .mypage-card {
        padding: 16px;
    }

    .mypage-card-title {
        font-size: 18px;
    }

    [class*="st-key-mypage_tab_"] button p {
        font-size: 12px !important;
    }

    .mypage-scrap-card {
        min-height: 350px;
    }

    .mypage-empty {
        min-height: 240px;
    }
}

</style>
"""

st.html(PAGE_CSS)


# ============================================================
# 3. 달력 관련 함수
# ============================================================

def move_month(year, month, amount):
    """이전 달 또는 다음 달로 이동한다."""

    index = year * 12 + (month - 1) + amount

    return (
        index // 12,
        index % 12 + 1,
    )


def make_calendar(year, month):
    """일요일부터 시작하는 달력을 HTML로 만든다."""

    cal = calendar.Calendar(firstweekday=6)
    weeks = cal.monthdatescalendar(year, month)

    weekdays = ["일", "월", "화", "수", "목", "금", "토"]

    html = ['<div class="mypage-calendar-grid">']

    for i, weekday in enumerate(weekdays):

        cls = ""

        if i == 0:
            cls = " sun"

        elif i == 6:
            cls = " sat"

        html.append(
            f'<div class="mypage-calendar-weekday{cls}">'
            f'{weekday}</div>'
        )

    today = date.today()

    for week in weeks:
        for day in week:

            cls = "mypage-calendar-day"

            if day.month != month:
                cls += " muted"

            if day == today:
                cls += " today"

            html.append(
                f'<div class="{cls}">{day.day}</div>'
            )

    html.append("</div>")

    return "".join(html)


# ============================================================
# 4. 세션 상태
# ============================================================

today = date.today()

if "mypage_tab" not in st.session_state:
    st.session_state["mypage_tab"] = "내 정책함"

if "mypage_year" not in st.session_state:
    st.session_state["mypage_year"] = today.year

if "mypage_month" not in st.session_state:
    st.session_state["mypage_month"] = today.month


# ============================================================
# 5. 기존 상단 네비게이션
# ============================================================

render_navbar()


# ============================================================
# 6. 마이페이지 메인
# ============================================================

with st.container(key="catchup_mypage"):

    # 상단 소개
    st.html("""
    <div class="mypage-header">

        <div>
            <h1>마이페이지</h1>

            <p>
                나만의 정책을 관리하고,<br>
                맞춤형 추천과 소식지 설정을 확인해보세요.
            </p>
        </div>

        <div class="mypage-envelope">
            <span>💌</span>
        </div>

    </div>
    """)

    # --------------------------------------------------------
    # 메뉴 탭
    # --------------------------------------------------------

    tab_names = [
        "내 정책함",
        "소식지 설정",
        "개인정보 설정",
    ]

    tab_icons = [
        "♧",
        "✉",
        "⚙",
    ]

    tab_columns = st.columns(3, gap="small")

    for i, tab in enumerate(tab_names):

        with tab_columns[i]:

            with st.container(
                key=f"mypage_tab_{i}"
            ):

                selected = (
                    st.session_state["mypage_tab"] == tab
                )

                if st.button(
                    f"{tab_icons[i]}  {tab}",
                    key=f"mypage_tab_button_{i}",
                    type=(
                        "primary"
                        if selected
                        else "secondary"
                    ),
                    use_container_width=True,
                ):

                    st.session_state["mypage_tab"] = tab
                    st.rerun()

    st.write("")

    # ========================================================
    # 7. 내 정책함
    # ========================================================

    if st.session_state["mypage_tab"] == "내 정책함":

        left_col, right_col = st.columns(
            [1.12, 0.88],
            gap="medium",
        )

        # ----------------------------------------------------
        # 왼쪽: 스크랩 정책함
        # ----------------------------------------------------

        with left_col:

            st.html("""
            <div class="mypage-card mypage-scrap-card">

                <div class="mypage-card-title">
                    <span class="mypage-title-icon">
                        ♧
                    </span>

                    내 정책함

                    <span class="mypage-count">
                        (0)
                    </span>
                </div>

                <div class="mypage-empty">

                    <div class="mypage-empty-icon">
                        ♡
                    </div>

                    <strong>
                        아직 스크랩한 정책이 없어요
                    </strong>

                    <p>
                        관심 있는 청년정책을 스크랩하면<br>
                        이곳에서 모아볼 수 있어요.
                    </p>

                </div>

            </div>
            """)

        # ----------------------------------------------------
        # 오른쪽: 신청 달력
        # ----------------------------------------------------

        with right_col:

            with st.container(border=False):

                st.html("""
                <div class="mypage-card-title"
                     style="margin:0 0 9px;">

                    <span class="mypage-title-icon">
                        ▣
                    </span>

                    신청 달력

                </div>
                """)

                prev_col, title_col, next_col = st.columns(
                    [1, 3, 1],
                    gap="small",
                    vertical_alignment="center",
                )

                # 이전 달
                with prev_col:

                    with st.container(
                        key="mypage_month_prev"
                    ):

                        if st.button(
                            "❮",
                            key="mypage_prev_button",
                            use_container_width=True,
                        ):

                            year, month = move_month(
                                st.session_state["mypage_year"],
                                st.session_state["mypage_month"],
                                -1,
                            )

                            st.session_state["mypage_year"] = year
                            st.session_state["mypage_month"] = month

                            st.rerun()

                # 현재 선택된 월
                with title_col:

                    year = st.session_state["mypage_year"]
                    month = st.session_state["mypage_month"]

                    st.html(f"""
                    <div class="mypage-month-title">
                        {year}년 {month}월
                    </div>
                    """)

                # 다음 달
                with next_col:

                    with st.container(
                        key="mypage_month_next"
                    ):

                        if st.button(
                            "❯",
                            key="mypage_next_button",
                            use_container_width=True,
                        ):

                            year, month = move_month(
                                st.session_state["mypage_year"],
                                st.session_state["mypage_month"],
                                1,
                            )

                            st.session_state["mypage_year"] = year
                            st.session_state["mypage_month"] = month

                            st.rerun()

                year = st.session_state["mypage_year"]
                month = st.session_state["mypage_month"]

                st.html(
                    make_calendar(year, month)
                )

                # 달력 범례
                st.html("""
                <div class="mypage-calendar-legend">

                    <span>
                        <i class="mypage-legend-dot"
                           style="background:#9333EA;"></i>
                        관심 정책
                    </span>

                    <span>
                        <i class="mypage-legend-dot"
                           style="background:#F02631;"></i>
                        신청 마감일
                    </span>

                    <span>
                        <i class="mypage-legend-dot"
                           style="background:#FFD5DA;"></i>
                        신청 기간
                    </span>

                </div>

                <div class="mypage-calendar-note">
                    정책 일정은 스크랩 기능 연결 후 표시됩니다.
                </div>
                """)

            # ------------------------------------------------
            # 다가오는 일정
            # ------------------------------------------------

            st.write("")

            st.html("""
            <div class="mypage-card mypage-schedule-card">

                <div class="mypage-card-title">
                    <span class="mypage-title-icon">
                        ▣
                    </span>

                    다가오는 일정
                </div>

                <div class="mypage-schedule-empty">
                    표시할 일정이 없습니다.<br>
                    정책을 스크랩하면 신청 일정이 나타납니다.
                </div>

            </div>
            """)

    # ========================================================
    # 8. 소식지 설정
    # ========================================================

    elif st.session_state["mypage_tab"] == "소식지 설정":

        st.html("""
        <div class="mypage-card mypage-setting-panel">

            <h3>✉ 소식지 설정</h3>

            <p>
                나에게 맞는 청년정책 소식지를<br>
                받아볼 수 있도록 설정하는 공간입니다.
            </p>

            <div class="mypage-setting-placeholder">
                메일 발송 에이전트 연결 후<br>
                수신 주기, 관심분야, 구독 상태 등을
                설정할 수 있습니다.
            </div>

        </div>
        """)

    # ========================================================
    # 9. 개인정보 설정
    # ========================================================

    elif st.session_state["mypage_tab"] == "개인정보 설정":

        st.html("""
        <div class="mypage-card mypage-setting-panel">

            <h3>⚙ 개인정보 설정</h3>

            <p>
                회원정보를 확인하고 수정하는 공간입니다.
            </p>

            <div class="mypage-setting-placeholder">
                Supabase 회원 프로필을 연결하여<br>
                이름, 연락처, 관심분야 등을
                관리할 예정입니다.
            </div>

        </div>
        """)
