
import calendar
from datetime import date
from pathlib import Path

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
from html import escape
from urllib.parse import urlparse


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

# 2. 마이페이지 CSS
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



/* 내 정책함 실제 스크랩 목록 */

.st-key-mypage_scrap_box {
    min-height: 530px;
    background: #FFFFFF !important;
    border: 1px solid #F1E8EA !important;
    border-radius: 19px !important;
    padding: 21px !important;
    box-shadow: 0 5px 20px rgba(40,20,20,.035);
}

.st-key-mypage_saved_item {
    background: #FFFDFD !important;
    border: 1px solid #F0E9EA !important;
    border-radius: 13px !important;
    padding: 13px !important;
    margin-bottom: 9px !important;
}

.saved-policy-category {
    display: inline-block;
    padding: 4px 9px;
    background: #FFF0F2;
    border-radius: 999px;
    color: #E9282D;
    font-size: 11px;
    font-weight: 800;
    margin-bottom: 8px;
}

.saved-policy-title {
    color: #252525;
    font-size: 14px;
    font-weight: 850;
    line-height: 1.6;
    overflow-wrap: anywhere;
    margin-bottom: 7px;
}

.saved-policy-period {
    color: #777777;
    font-size: 12px;
    line-height: 1.6;
}

[class*="st-key-mypage_remove_"] button {
    background: #FFFFFF !important;
    border: 1px solid #F0C7CB !important;
    border-radius: 9px !important;
    box-shadow: none !important;
    min-height: 34px !important;
}

[class*="st-key-mypage_remove_"] button p {
    color: #E9282D !important;
    font-size: 11px !important;
    font-weight: 800 !important;
}

[class*="st-key-mypage_remove_"] button:hover {
    background: #FFF0F2 !important;
}

@media (max-width: 768px) {
    .st-key-mypage_scrap_box {
        min-height: 350px;
        padding: 16px !important;
    }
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



/* 스크랩한 정책의 신청 일정 */

/* 신청 기간 */
.mypage-calendar-day.policy-period-active {
    background: #FFF0F2;
    color: #A83E4C;
}

/* 신청 시작일 */
.mypage-calendar-day.policy-start {
    position: relative;
}

.mypage-calendar-day.policy-start::after {
    content: "";
    position: absolute;
    width: 6px;
    height: 6px;
    left: calc(50% - 3px);
    bottom: 3px;
    border-radius: 50%;
    background: #9333EA;
}

/* 신청 마감일 */
.mypage-calendar-day.policy-deadline {
    background: #EF2935;
    color: #FFFFFF;
    font-weight: 900;
}

/* 오늘이 신청 기간에 포함되는 경우 */
.mypage-calendar-day.today.policy-period-active {
    outline: 2px solid #EF2935;
    outline-offset: -2px;
}

/* 다가오는 일정 영역 */
.st-key-mypage_schedule_box {
    background: #FFFFFF;
    border: 1px solid #F1E8EA;
    border-radius: 19px;
    padding: 21px;
    box-shadow: 0 5px 20px rgba(40,20,20,.035);
}

.mypage-schedule-item {
    background: #FFF9FA;
    border: 1px solid #F7E8EB;
    border-radius: 11px;
    padding: 13px 14px;
    margin-bottom: 9px;
}

.mypage-schedule-name {
    color: #252525;
    font-size: 12px;
    font-weight: 850;
    line-height: 1.6;
}

.mypage-schedule-date {
    color: #E9282D;
    font-size: 11px;
    margin-top: 5px;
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

# 3. 달력 관련 함수
def move_month(year, month, amount):
    """이전 달 또는 다음 달로 이동한다."""

    index = year * 12 + (month - 1) + amount

    return (
        index // 12,
        index % 12 + 1,
    )


def parse_calendar_date(value):
    """정책 날짜를 date 객체로 변환합니다."""

    if isinstance(value, date):
        return value

    if value is None:
        return None

    try:
        return date.fromisoformat(
            str(value)[:10]
        )
    except (TypeError, ValueError):
        return None


def calendar_policy_events(policies):
    """스크랩한 정책의 신청 일정을 추출합니다."""

    events = []

    for policy in policies:

        start = parse_calendar_date(
            policy.get("application_start")
        )

        end = parse_calendar_date(
            policy.get("application_end")
        )

        if start is None and end is None:
            continue

        events.append({
            "policy_id": policy.get("policy_id"),
            "title": str(
                policy.get("policy_name")
                or "정책명 확인 필요"
            ),
            "start": start,
            "end": end,
        })

    return events


def make_calendar(year, month, policies=None):
    """
    스크랩 정책의 신청 시작일, 기간,
    마감일을 표시하는 달력입니다.
    """

    events = calendar_policy_events(
        policies or []
    )

    cal = calendar.Calendar(firstweekday=6)
    weeks = cal.monthdatescalendar(year, month)

    weekdays = [
        "일", "월", "화", "수", "목", "금", "토"
    ]

    html = [
        '<div class="mypage-calendar-grid">'
    ]

    for index, weekday in enumerate(weekdays):

        cls = ""

        if index == 0:
            cls = " sun"

        elif index == 6:
            cls = " sat"

        html.append(
            f'<div class="mypage-calendar-weekday{cls}">'
            f'{weekday}</div>'
        )

    today = date.today()

    for week in weeks:
        for day in week:

            classes = ["mypage-calendar-day"]

            if day.month != month:
                classes.append("muted")

            else:
                has_start = False
                has_deadline = False
                in_period = False

                for event in events:

                    start = event["start"]
                    end = event["end"]

                    if start == day:
                        has_start = True

                    if end == day:
                        has_deadline = True

                    if (
                        start is not None
                        and end is not None
                        and start <= end
                        and start <= day <= end
                    ):
                        in_period = True

                if in_period:
                    classes.append(
                        "policy-period-active"
                    )

                if has_start:
                    classes.append("policy-start")

                if has_deadline:
                    classes.append("policy-deadline")

            if day == today:
                classes.append("today")

            class_name = " ".join(classes)

            html.append(
                f'<div class="{class_name}">'
                f'{day.day}</div>'
            )

    html.append("</div>")

    return "".join(html)


# ============================================================
# 신청 달력 날짜 클릭 기능
# ============================================================

def render_interactive_calendar(year, month, policies):
    """
    Streamlit 버튼으로 클릭 가능한 달력을 만든다.

    기존 달력과 같은 색상을 사용한다.
    """

    events = calendar_policy_events(policies)

    cal = calendar.Calendar(firstweekday=6)
    weeks = cal.monthdatescalendar(year, month)

    weekdays = ["일", "월", "화", "수", "목", "금", "토"]

    today = date.today()

    # 버튼별 날짜 색상을 CSS로 지정한다.
    styles = [
        """
        <style>
        .st-key-mypage_interactive_calendar
        [data-testid="stHorizontalBlock"] {
            gap: 3px !important;
        }

        .st-key-mypage_interactive_calendar button {
            width: 100% !important;
            min-height: 38px !important;
            border: 0 !important;
            border-radius: 10px !important;
            background: transparent !important;
            box-shadow: none !important;
            padding: 3px !important;
        }

        .st-key-mypage_interactive_calendar button p {
            color: #303030 !important;
            font-size: 12px !important;
            font-weight: 650 !important;
        }

        .st-key-mypage_interactive_calendar button:hover {
            filter: brightness(.97);
        }

        .mypage-click-weekday {
            min-height: 36px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 12px;
            font-weight: 850;
            color: #252525;
        }

        .mypage-click-weekday.sun {
            color: #F02631;
        }

        .mypage-click-weekday.sat {
            color: #4273ED;
        }

        .mypage-click-muted {
            min-height: 38px;
            display: flex;
            align-items: center;
            justify-content: center;
            color: #CACACA;
            font-size: 12px;
        }

        .mypage-selected-event {
            margin-top: 9px;
            padding: 12px;
            border: 1px solid #F1E8EA;
            border-radius: 11px;
            background: #FFF9FA;
        }

        .mypage-selected-event-title {
            font-size: 12px;
            font-weight: 850;
            line-height: 1.6;
            color: #252525;
        }

        .mypage-selected-event-detail {
            font-size: 11px;
            color: #E9282D;
            margin-top: 5px;
        }
        </style>
        """
    ]

    selected_date = st.session_state.get(
        "mypage_selected_date"
    )

    # 각 날짜의 디자인을 계산한다.
    for week in weeks:
        for day in week:

            if day.month != month:
                continue

            is_start = False
            is_deadline = False
            in_period = False

            for event in events:
                start = event["start"]
                end = event["end"]

                if start == day:
                    is_start = True

                if end == day:
                    is_deadline = True

                if (
                    start is not None
                    and end is not None
                    and start <= end
                    and start <= day <= end
                ):
                    in_period = True

            bg = "transparent"
            fg = "#303030"
            outline = "none"

            if in_period:
                bg = "#FFF0F2"
                fg = "#A83E4C"

            if is_deadline:
                bg = "#EF2935"
                fg = "#FFFFFF"

            elif day == today:
                bg = "#EF2935"
                fg = "#FFFFFF"

            if is_start and not is_deadline:
                outline = "2px solid #9333EA"

            # 선택한 날짜에는 검은색 테두리
            if selected_date == day.isoformat():
                outline = "2px solid #252525"

            key = (
                f"mypage_day_{day.year}_"
                f"{day.month}_{day.day}"
            )

            styles.append(f"""
            .st-key-{key} button {{
                background: {bg} !important;
                outline: {outline} !important;
                outline-offset: -2px !important;
            }}

            .st-key-{key} button p {{
                color: {fg} !important;
                -webkit-text-fill-color: {fg} !important;
            }}
            """)

    # 기본 CSS의 닫는 태그를 제거해
    # 날짜별 CSS까지 하나의 style 태그로 묶는다.
    styles[0] = styles[0].replace(
        "</style>",
        ""
    )

    styles.append("</style>")

    st.html("".join(styles))

    with st.container(
        key="mypage_interactive_calendar"
    ):
        # 요일
        cols = st.columns(7, gap="small")

        for i, weekday in enumerate(weekdays):
            with cols[i]:
                cls = ""

                if i == 0:
                    cls = " sun"
                elif i == 6:
                    cls = " sat"

                st.html(
                    f'<div class="mypage-click-weekday{cls}">'
                    f'{weekday}</div>'
                )

        # 날짜
        for week in weeks:
            cols = st.columns(7, gap="small")

            for i, day in enumerate(week):
                with cols[i]:

                    if day.month != month:
                        st.html(
                            '<div class="mypage-click-muted">'
                            f'{day.day}</div>'
                        )
                        continue

                    key = (
                        f"mypage_day_{day.year}_"
                        f"{day.month}_{day.day}"
                    )

                    if st.button(
                        str(day.day),
                        key=key,
                        use_container_width=True,
                    ):
                        st.session_state[
                            "mypage_selected_date"
                        ] = day.isoformat()


def render_selected_day_policies(policies):
    """
    클릭한 날짜에 해당하는 스크랩 정책을
    달력 아래에 표시한다.
    """

    selected = st.session_state.get(
        "mypage_selected_date"
    )

    if not selected:
        st.caption(
            "달력의 날짜를 클릭하면 "
            "해당 날짜의 정책을 확인할 수 있어요."
        )
        return

    try:
        chosen = date.fromisoformat(selected)
    except ValueError:
        return

    matches = []

    for event in calendar_policy_events(policies):

        start = event["start"]
        end = event["end"]

        status = None

        # 마감일을 가장 우선해서 표시
        if end == chosen:
            status = "신청 마감일"

        elif start == chosen:
            status = "신청 시작일"

        elif (
            start is not None
            and end is not None
            and start <= end
            and start <= chosen <= end
        ):
            status = "신청기간 중"

        if status:
            matches.append((event, status))

    st.html(f"""
    <div style="
        margin-top:14px;
        margin-bottom:9px;
        font-size:13px;
        font-weight:850;
        color:#252525;
    ">
        {chosen.year}년 {chosen.month}월
        {chosen.day}일 정책 일정
    </div>
    """)

    if not matches:
        st.caption(
            "이 날짜에 신청 일정이 있는 "
            "스크랩 정책이 없어요."
        )
        return

    for event, status in matches:

        title = escape(event["title"])

        start = event["start"]
        end = event["end"]

        start_text = (
            start.isoformat()
            if start else "시작일 미확인"
        )

        end_text = (
            end.isoformat()
            if end else "마감일 미확인"
        )

        st.html(f"""
        <div class="mypage-selected-event">
            <div class="mypage-selected-event-title">
                {title}
            </div>

            <div class="mypage-selected-event-detail">
                {status}
                · {start_text} ~ {end_text}
            </div>
        </div>
        """)




def upcoming_policy_events(policies):
    """오늘 이후의 신청 시작 및 마감 일정을 조회합니다."""

    today = date.today()
    result = []

    for event in calendar_policy_events(policies):

        start = event["start"]
        end = event["end"]

        # 신청 시작 예정
        if start is not None and start >= today:

            result.append({
                **event,
                "event_date": start,
                "label": "신청 시작",
            })

        # 신청 마감 예정
        if end is not None and end >= today:

            result.append({
                **event,
                "event_date": end,
                "label": "신청 마감",
            })

    result.sort(
        key=lambda item: item["event_date"]
    )

    return result[:5]


def render_upcoming_schedules(policies):
    """기존 다가오는 일정 카드에 실제 일정을 표시합니다."""

    schedules = upcoming_policy_events(policies)

    st.html("""
    <div class="mypage-card-title">
        <span class="mypage-title-icon">▣</span>
        다가오는 일정
    </div>
    """)

    if not schedules:

        st.html("""
        <div class="mypage-schedule-empty">
            다가오는 신청 일정이 없습니다.<br>
            스크랩한 정책의 모집 일정을 확인해 주세요.
        </div>
        """)

        return

    for event in schedules:

        title = escape(event["title"])

        event_date = (
            event["event_date"].isoformat()
        )

        label = event["label"]

        st.html(f"""
        <div class="mypage-schedule-item">

            <div class="mypage-schedule-name">
                {title}
            </div>

            <div class="mypage-schedule-date">
                {label}: {event_date}
            </div>

        </div>
        """)



# Supabase - 내가 저장한 정책 조회
def load_my_saved_policies():
    """
    로그인한 사용자의 스크랩 ID를 조회하고
    전체 정책 데이터와 연결한다.

    반환:
        list[dict]
    """

    saved_ids = [
        str(policy_id)
        for policy_id in get_saved_ids()
    ]

    if not saved_ids:
        return []

    all_policies = get_policies()

    policy_map = {
        str(policy["policy_id"]): policy
        for policy in all_policies
        if policy.get("policy_id") is not None
    }

    result = []

    for policy_id in saved_ids:
        policy = policy_map.get(policy_id)

        if policy is not None:
            result.append(policy)

    return result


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


def render_saved_policies():
    """기존 마이페이지 내 정책함에 정책을 출력한다."""

    with st.container(key="mypage_scrap_box"):

        # 로그인하지 않은 경우
        if not is_logged_in():

            st.html("""
            <div class="mypage-card-title">
                <span class="mypage-title-icon">♧</span>
                내 정책함
                <span class="mypage-count">(0)</span>
            </div>

            <div class="mypage-empty">
                <div class="mypage-empty-icon">♡</div>
                <strong>로그인이 필요해요</strong>
                <p>
                    로그인하면 스크랩한 정책을<br>
                    이곳에서 확인할 수 있어요.
                </p>
            </div>
            """)

            return

        # 스크랩 ID 조회
        saved_ids = get_saved_ids()

        # 조회 실패와 빈 목록 구분
        scrap_error = st.session_state.get(
            "catchup_scrap_error"
        )

        if scrap_error:
            st.error(
                "스크랩 목록을 불러오지 못했습니다. "
                "로그인 상태와 DB 연결을 확인해 주세요."
            )
            return

        # 실제 정책 조회
        try:
            policies = load_my_saved_policies()

        except Exception:
            st.error(
                "저장한 정책 정보를 불러오지 못했습니다."
            )
            return

        count = len(saved_ids)

        st.html(f"""
        <div class="mypage-card-title">
            <span class="mypage-title-icon">♧</span>
            내 정책함
            <span class="mypage-count">({count})</span>
        </div>
        """)

        # 스크랩이 없는 경우 기존 빈 화면
        if not saved_ids:

            st.html("""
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
            """)

            return

        # 저장 ID는 있지만 정책 정보가 조회되지 않는 경우
        if not policies:
            st.info(
                "스크랩 기록은 있지만 현재 조회할 수 있는 "
                "정책 정보가 없습니다."
            )
            return

        # 실제 스크랩 정책 표시
        for index, policy in enumerate(policies):

            policy_id = str(
                policy.get("policy_id", "")
            )

            title = escape(
                str(
                    policy.get("policy_name")
                    or "정책명 확인 필요"
                )
            )

            category = escape(
                str(
                    policy.get("category")
                    or "분야 미확인"
                )
            )

            period = escape(
                str(
                    policy.get("application_period_text")
                    or "공식 공고 확인 필요"
                )
            )

            with st.container(
                key=f"mypage_saved_item_{index}"
            ):

                info_col, button_col = st.columns(
                    [4, 1.3],
                    vertical_alignment="center",
                    gap="small",
                )

                with info_col:

                    st.html(f"""
                    <div class="saved-policy-category">
                        {category}
                    </div>

                    <div class="saved-policy-title">
                        {title}
                    </div>

                    <div class="saved-policy-period">
                        신청기간: {period}
                    </div>
                    """)

                with button_col:

                    with st.container(
                        key=f"mypage_remove_{index}"
                    ):

                        if st.button(
                            "스크랩 해제",
                            key=f"remove_policy_{index}",
                            use_container_width=True,
                        ):

                            success = remove_saved(
                                policy_id
                            )

                            if success:
                                st.rerun()
                            else:
                                st.error(
                                    "스크랩 해제에 실패했습니다."
                                )

                official_url = safe_policy_link(
                    policy.get("source_url")
                )

                if official_url:

                    st.link_button(
                        "정책 공식 공고 보기",
                        official_url,
                        use_container_width=True,
                    )

        # 현재 DB에 없는 정책이 있는 경우
        missing_count = len(saved_ids) - len(policies)

        if missing_count > 0:
            st.caption(
                f"저장된 정책 중 {missing_count}건은 "
                "현재 정책 DB에서 조회되지 않습니다."
            )

# 4. 세션 상태
today = date.today()

if "mypage_tab" not in st.session_state:
    st.session_state["mypage_tab"] = "내 정책함"

if "mypage_year" not in st.session_state:
    st.session_state["mypage_year"] = today.year

if "mypage_month" not in st.session_state:
    st.session_state["mypage_month"] = today.month

# 5. 기존 상단 네비게이션
render_navbar()

# 6. 마이페이지 메인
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

    # 메뉴 탭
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

    # 7. 내 정책함
    if st.session_state["mypage_tab"] == "내 정책함":

        # 스크랩 정책의 신청 일정 데이터
        try:
            calendar_policies = (
                load_my_saved_policies()
                if is_logged_in()
                else []
            )

        except Exception:
            calendar_policies = []



        left_col, right_col = st.columns(
            [1.12, 0.88],
            gap="medium",
        )

        # 왼쪽: 스크랩 정책함
        with left_col:

            # Supabase 스크랩 정책함 출력
            render_saved_policies()

        # 오른쪽: 신청 달력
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

                render_interactive_calendar(
                    year,
                    month,
                    calendar_policies,
                )

                render_selected_day_policies(
                    calendar_policies
                )

                # 달력 범례
                st.html("""
                <div class="mypage-calendar-legend">

                    <span>
                        <i class="mypage-legend-dot"
                           style="background:#9333EA;"></i>
                        신청 시작일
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
                    스크랩한 정책의 실제 신청 일정입니다.
                </div>
                """)

            # 다가오는 일정
            st.write("")

            with st.container(
                key="mypage_schedule_box"
            ):
                render_upcoming_schedules(
                    calendar_policies
                )


    # 8. 소식지 설정
    elif st.session_state["mypage_tab"] == "소식지 설정":

        # CATCHUP_NEWSLETTER_CONNECTED_V1

        st.html("""
        <style>
        /* 소식지 카드 */
        [class*="st-key-newsletter_card_"] {
            background: #FFFFFF !important;
            border: 1px solid #F1E8EA !important;
            border-radius: 18px !important;
            padding: 23px !important;
            margin-bottom: 15px !important;
            box-shadow: 0 5px 20px rgba(40,20,20,.035);
        }

        .newsletter-heading {
            display: flex;
            align-items: center;
            gap: 10px;
            color: #232323;
            font-size: 20px;
            font-weight: 900;
            margin-bottom: 7px;
        }

        .newsletter-heading-icon {
            color: #F02631;
            font-size: 22px;
        }

        .newsletter-desc {
            color: #777777;
            font-size: 12px;
            margin-bottom: 15px;
            line-height: 1.7;
        }

        .newsletter-detail {
            color: #777777;
            font-size: 12px;
            line-height: 1.7;
            margin-top: 5px;
        }

        /* 선택 위젯의 포인트 색상 */
        [class*="st-key-newsletter_card_"] {
            accent-color: #EF1420;
        }

        /* 저장 버튼 */
        .st-key-newsletter_save button {
            background: #EF1420 !important;
            border: 1px solid #EF1420 !important;
            border-radius: 10px !important;
            min-height: 46px !important;
            width: 100% !important;
        }

        .st-key-newsletter_save button p {
            color: #FFFFFF !important;
            -webkit-text-fill-color: #FFFFFF !important;
            font-weight: 850 !important;
        }

        /* 초기화 버튼 */
        .st-key-newsletter_reset button {
            background: #FFFFFF !important;
            border: 1px solid #DADADA !important;
            border-radius: 10px !important;
            min-height: 46px !important;
            width: 100% !important;
        }

        .st-key-newsletter_reset button p {
            color: #252525 !important;
            -webkit-text-fill-color: #252525 !important;
            font-weight: 800 !important;
        }

        /* CATCHUP_NEWSLETTER_TEXT_FIX_V1 */

        /* 라디오 버튼 선택지 글씨 */
        [class*="st-key-newsletter_card_"]
        [data-testid="stRadio"] label p {
            color: #252525 !important;
            -webkit-text-fill-color: #252525 !important;
            opacity: 1 !important;
            font-weight: 650 !important;
        }

        /* 라디오 버튼 내부 전체 텍스트 */
        [class*="st-key-newsletter_card_"]
        [data-testid="stRadio"] label span {
            color: #252525 !important;
            -webkit-text-fill-color: #252525 !important;
            opacity: 1 !important;
        }

        /* 체크박스 글씨 */
        [class*="st-key-newsletter_card_"]
        [data-testid="stCheckbox"] label p {
            color: #252525 !important;
            -webkit-text-fill-color: #252525 !important;
            opacity: 1 !important;
            font-weight: 650 !important;
        }

        /* 비활성화되지 않은 옵션 가독성 */
        [class*="st-key-newsletter_card_"]
        [role="radiogroup"] label {
            opacity: 1 !important;
        }

        </style>
        """)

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

                st.session_state[
                    "newsletter_type"
                ] = defaults["newsletter_type"]

                st.session_state[
                    "newsletter_time"
                ] = defaults["delivery_time"]

                st.session_state[
                    "newsletter_refused"
                ] = not defaults["email_enabled"]

            # --------------------------------
            # 설정 입력 폼
            # --------------------------------

            with st.form(
                key="newsletter_settings_form",
                border=False,
            ):

                # 1. 발송 주기
                with st.container(
                    key="newsletter_card_frequency"
                ):

                    st.html("""
                    <div class="newsletter-heading">
                        <span class="newsletter-heading-icon">
                            ▦
                        </span>
                        소식지 주기 설정
                    </div>

                    <div class="newsletter-desc">
                        맞춤 정책 소식지를 받아보는
                        주기를 선택해 주세요.
                    </div>
                    """)

                    st.radio(
                        "발송 주기",
                        options=[
                            "monthly",
                            "biweekly",
                        ],
                        format_func=lambda value: {
                            "monthly":
                                "1달에 1번 (매월 1일)",
                            "biweekly":
                                "월 2회 (매월 1일, 15일)",
                        }[value],
                        key="newsletter_frequency",
                        label_visibility="collapsed",
                    )

                # 2. 소식지 유형
                with st.container(
                    key="newsletter_card_type"
                ):

                    st.html("""
                    <div class="newsletter-heading">
                        <span class="newsletter-heading-icon">
                            ◈
                        </span>
                        소식지 유형 선택
                    </div>

                    <div class="newsletter-desc">
                        받아볼 소식지의 구성 형태를
                        선택해 주세요.
                    </div>
                    """)

                    st.radio(
                        "소식지 유형",
                        options=[
                            "detailed",
                            "simple",
                        ],
                        format_func=lambda value: {
                            "detailed":
                                "소식지 1안 · 상세형",
                            "simple":
                                "소식지 2안 · 간결형",
                        }[value],
                        key="newsletter_type",
                        horizontal=True,
                        label_visibility="collapsed",
                    )

                    st.html("""
                    <div class="newsletter-detail">
                        <b>상세형</b>:
                        정책 요약, 지원 내용,
                        신청 정보 등을 자세히 안내합니다.
                        <br>
                        <b>간결형</b>:
                        핵심 정책 정보를 간단하게
                        확인할 수 있습니다.
                    </div>
                    """)

                # 3. 수신 시간
                with st.container(
                    key="newsletter_card_time"
                ):

                    st.html("""
                    <div class="newsletter-heading">
                        <span class="newsletter-heading-icon">
                            ◷
                        </span>
                        수신 시간 설정
                    </div>

                    <div class="newsletter-desc">
                        소식지를 받아볼 시간을
                        선택해 주세요.
                    </div>
                    """)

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
                        "발송 시간은 한국 시간 기준으로 "
                        "설정할 예정입니다."
                    )

                # 4. 수신 거부
                with st.container(
                    key="newsletter_card_refuse"
                ):

                    st.html("""
                    <div class="newsletter-heading">
                        <span class="newsletter-heading-icon">
                            ♧
                        </span>
                        수신 거부 설정
                    </div>

                    <div class="newsletter-desc">
                        소식지 수신 여부를
                        설정할 수 있어요.
                    </div>
                    """)

                    st.checkbox(
                        "소식지 수신 거부",
                        key="newsletter_refused",
                    )

                    st.caption(
                        "수신 거부를 해제하고 설정을 "
                        "저장하면 이메일 수신에 동의합니다. "
                        "수신 거부가 선택되어 있으면 "
                        "소식지가 발송되지 않습니다."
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
                        reset_clicked = (
                            st.form_submit_button(
                                "초기화",
                                use_container_width=True,
                                on_click=(
                                    reset_newsletter_draft
                                ),
                            )
                        )

                with save_col:
                    with st.container(
                        key="newsletter_save"
                    ):
                        save_clicked = (
                            st.form_submit_button(
                                "설정 저장",
                                use_container_width=True,
                            )
                        )

            # --------------------------------
            # 초기화 안내
            # --------------------------------

            if reset_clicked:
                st.info(
                    "입력값을 기본값으로 초기화했습니다. "
                    "Supabase에도 반영하려면 "
                    "'설정 저장'을 눌러 주세요."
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
            color: #222222;
            font-size: 21px;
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
            background: #EF1420 !important;
            border: none !important;
            border-radius: 10px !important;
            min-height: 45px !important;
        }

        [class*="st-key-mypref_panel_"]
        [data-testid="stFormSubmitButton"] button p {
            color: #FFFFFF !important;
            font-weight: 850 !important;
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

            defaults = {
                "region": (
                    preferences.get("region")
                    or profile.get("region")
                    or "전체"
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

            # 다른 계정 로그인 시 이전 입력값 제거
            owner_key = "mypref_owner"

            if st.session_state.get(owner_key) != user_id:
                for field in defaults:
                    st.session_state.pop(
                        key_prefix + field,
                        None,
                    )

                st.session_state[owner_key] = user_id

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
                border-radius: 9px !important;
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
                background: #FFF0F2 !important;
                border-color: #EF2935 !important;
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

                st.html("""
                <div class="mypref-heading">
                    ♙ 기본 정보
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
                    if st.button(
                        (
                            "비밀번호 수정 ▲"
                            if st.session_state.get(
                                "mypref_edit_password",
                                False,
                            )
                            else "비밀번호 수정 ▼"
                        ),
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
                    if st.button(
                        (
                            "번호 수정 ▲"
                            if st.session_state.get(
                                "mypref_edit_phone",
                                False,
                            )
                            else "번호 수정 ▼"
                        ),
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
                st.html("""
                <div class="mypref-heading">
                    나의 조건 설정
                </div>
                <div class="mypref-description">
                    맞춤정책 추천에 사용할 조건을
                    저장해 주세요.
                </div>
                """)

                with st.form(
                    key="mypref_profile_form"
                ):
                    first, second = st.columns(2)

                    with first:
                        st.selectbox(
                            "지역",
                            region_options,
                            key="mypref_region",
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

                        save_user_preferences(values)

                        st.success(
                            "나의 조건이 저장되었습니다."
                        )

                    except Exception as error:
                        st.error(
                            "조건 저장에 실패했습니다."
                        )
                        st.caption(str(error))
