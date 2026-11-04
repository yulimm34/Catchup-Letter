from pathlib import Path
from html import escape
from urllib.parse import urlparse

import pandas as pd
import streamlit as st

from src.navbar import render_navbar
from src.database import get_policies
from src.scrap_store import (
    is_logged_in,
    get_saved_ids,
    remove_saved,
)

# 1. 페이지 설정
st.set_page_config(
    page_title="마이페이지 | Catch-Up Letter",
    page_icon="💌",
    layout="wide",
    initial_sidebar_state="collapsed",
)

ROOT = Path(__file__).resolve().parents[1]
CSS_PATH = ROOT / "css" / "style.css"

if CSS_PATH.exists():
    st.markdown(
        f"<style>{CSS_PATH.read_text(encoding='utf-8')}</style>",
        unsafe_allow_html=True,
    )


# 2. 스타일
st.markdown("""
<style>
.mypage-title {
    color: #203B2C;
    font-size: 38px;
    font-weight: 850;
    letter-spacing: -1.3px;
    margin: 25px 0 12px;
}

.mypage-subtitle {
    color: #748176;
    font-size: 15px;
    margin-bottom: 30px;
}

[class*="st-key-mypage_card_"] {
    height: 375px !important;
    min-height: 375px !important;
    max-height: 375px !important;
    overflow-y: auto !important;

    padding: 18px !important;
    background: #FFFFFF !important;
    border: 1px solid #E1E8E2 !important;
    border-radius: 14px !important;
}

[class*="st-key-mypage_card_"] h4 {
    color: #203D2D !important;
    font-size: 17px !important;
    min-height: 45px;
}

[class*="st-key-mypage_remove_"] button {
    background: #FFFFFF !important;
    color: #176344 !important;
    border: 1px solid #BCD4C2 !important;
    border-radius: 8px !important;
}

.st-key-mypage-return button {
    background: #176344 !important;
    color: #FFFFFF !important;
    border: 1px solid #176344 !important;
    border-radius: 9px !important;
    min-height: 48px !important;
}

@media(max-width:768px) {
    [class*="st-key-mypage_card_"] {
        height: auto !important;
        min-height: 320px !important;
        max-height: none !important;
    }
}
</style>
""", unsafe_allow_html=True)



# 3. 함수
def text_value(value, default=""):
    if value is None:
        return default

    try:
        if bool(pd.isna(value)):
            return default
    except (TypeError, ValueError):
        pass

    value = str(value).strip()

    return value or default


def safe_url(value):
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



# 4. 공통 상단바
render_navbar()

# 5. 제목
st.markdown("""
<div class="mypage-title">
    마이페이지
</div>
<div class="mypage-subtitle">
    내가 스크랩한 청년정책을 한곳에서 확인해 보세요.
</div>
""", unsafe_allow_html=True)


# 6. 로그인 확인
if not is_logged_in():

    st.info(
        "스크랩한 정책을 확인하려면 로그인이 필요합니다. "
        "상단 로그인 버튼을 이용해 주세요."
    )

    with st.container(key="mypage-return"):
        if st.button(
            "정책 찾기로 돌아가기 →",
            use_container_width=True,
        ):
            st.switch_page(
                "pages/2_맞춤정책추천.py"
            )

    st.stop()


# 7. 저장한 정책 확인
saved_ids = get_saved_ids()

st.metric(
    "스크랩한 정책",
    f"{len(saved_ids)}건",
)

if not saved_ids:

    st.info(
        "아직 스크랩한 정책이 없습니다. "
        "정책 검색 페이지에서 관심 있는 정책을 선택해 보세요."
    )

    with st.container(key="mypage-return"):

        if st.button(
            "정책 찾으러 가기 →",
            use_container_width=True,
        ):
            st.switch_page(
                "pages/2_맞춤정책추천.py"
            )

    st.stop()



# 8. DB 정책 조회
policies = get_policies()

if isinstance(policies, pd.DataFrame):
    policies = policies.to_dict(
        orient="records"
    )
else:
    policies = list(policies or [])

policy_map = {}

for policy in policies:

    policy_id = text_value(
        policy.get("policy_id")
    )

    if policy_id:
        policy_map[policy_id] = policy


saved_policies = [
    policy_map[policy_id]
    for policy_id in saved_ids
    if policy_id in policy_map
]

if len(saved_policies) != len(saved_ids):
    st.warning(
        "일부 스크랩한 정책은 현재 DB에서 찾을 수 없습니다. "
        "정책 ID가 변경되었는지 확인해 주세요."
    )

# 9. 카드 출력
for start in range(0, len(saved_policies), 3):

    columns = st.columns(
        3,
        gap="medium",
    )

    batch = saved_policies[
        start:start + 3
    ]

    for index, policy in enumerate(batch):

        with columns[index]:

            card_key = f"{start}_{index}"

            with st.container(
                key=f"mypage_card_{card_key}",
                border=True,
            ):

                policy_id = text_value(
                    policy.get("policy_id")
                )

                name = text_value(
                    policy.get("policy_name"),
                    "정책명 확인 필요",
                )

                category = text_value(
                    policy.get("category"),
                    "분야 미확인",
                )

                support = text_value(
                    policy.get("support_content"),
                    "지원 내용 확인 필요",
                )

                st.caption(category)

                st.markdown(
                    f"#### {escape(name)}"
                )

                preview = support[:115]

                if len(support) > 115:
                    preview += "..."

                st.write(preview)

                with st.expander("자세히 보기"):

                    st.markdown("**지원 내용**")
                    st.write(support)

                    st.markdown("**신청 기간**")
                    st.write(
                        text_value(
                            policy.get(
                                "application_period_text"
                            ),
                            "확인 필요",
                        )
                    )

                    url = safe_url(
                        policy.get("source_url")
                    )

                    if url:
                        st.link_button(
                            "공식 정책 안내",
                            url,
                            use_container_width=True,
                        )

                    if st.button(
                        "AI 요약 보기",
                        key=f"mypage_ai_{card_key}",
                        use_container_width=True,
                    ):
                        st.session_state[
                            "selected_summary_policy_id"
                        ] = policy_id

                        st.switch_page(
                            "pages/3_AI정책요약.py"
                        )

                with st.container(
                    key=f"mypage_remove_{card_key}"
                ):

                    if st.button(
                        "스크랩 해제",
                        key=f"mypage_remove_btn_{card_key}",
                        use_container_width=True,
                    ):
                        remove_saved(policy_id)
                        st.rerun()


# 10. 검색 페이지로 이동
st.divider()

with st.container(key="mypage-return"):

    if st.button(
        "다른 정책 더 찾아보기 →",
        use_container_width=True,
    ):
        st.switch_page(
            "pages/2_맞춤정책추천.py"
        )

st.caption(
    "스크랩 목록은 현재 로그인 세션에 저장됩니다. "
    "계정별 영구 저장은 DB 연동 후 지원됩니다."
)
