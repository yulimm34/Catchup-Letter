# 사용자가 직접 추천 조건을 입력하고 결과를 확인하는 웹앱 화면
"""
Catch-Up Letter - 맞춤형 청년정책 추천 웹앱

[주요 기능]
1. 사용자 지역·나이·관심 분야 입력
2. SQLite 기반 청년정책 추천 조건 검토
3. 신청 기간 및 모집 상태 검토
4. 추천 결과 카드와 정책 상세 정보 표시
5. 공식 정책 안내 페이지 연결
6. 추천 정책을 AI 요약 페이지로 전달 (STEP 3-2)

[연결 파일]
- src/recommendation_engine.py
    : 사용자 조건 기반 정책 추천

- src/application_status.py
    : 신청 기간 검토

- pages/3_AI정책요약.py
    : 추천 정책을 전달받아 AI 요약 생성

[주의사항]
추천 결과는 사용자의 입력 조건을 비교한 결과이며
실제 정책 신청 자격을 최종 판정하지 않는다.
"""

import pandas as pd
import streamlit as st
from datetime import date

from src.recommendation_engine import (
    CATEGORIES,
    recommend_policies,
)

from src.application_status import review_application_status



# 1. 사용자가 선택할 수 있는 지역
REGIONS = [
    "서울", "경기", "인천", "부산",
    "대구", "대전", "광주", "울산",
    "세종", "강원", "충북", "충남",
    "전북", "전남", "경북", "경남", "제주",
]



# 2. 정책 데이터 출력 형식 정리
def display_value(value):
    """
    NULL 또는 비어 있는 정책 데이터를
    사용자에게 보여줄 문자열로 변환한다.
    """

    if value is None:
        return "확인 필요"

    try:
        if bool(pd.isna(value)):
            return "확인 필요"
    except (TypeError, ValueError):
        pass

    text = str(value).strip()

    return text if text else "확인 필요"



# 3. 조건별 검토 결과 출력
def show_review(label, status):
    """
    연령·지역·관심 분야의 검토 결과를 출력한다.

    일치: ✅
    불일치: ❌
    미확인: ❔
    """

    icon = {
        "일치": "✅",
        "불일치": "❌",
        "미확인": "❔",
    }.get(status, "❔")

    st.write(f"{icon} **{label}:** {status}")



# 4. 개별 정책 추천 카드
def show_policy_card(policy, today):
    """
    정책 하나의 추천 결과와 상세 정보를 출력한다.

    주요 표시 정보:
    - 정책명
    - 조건 검토 상태
    - 신청 기간 상태
    - 연령·지역·관심 분야 검토
    - 지원 내용 및 추가 자격 조건
    - 공식 정책 안내 URL
    - AI 요약 페이지 이동 버튼
    """

    # DataFrame 행을 딕셔너리로 변환
    policy_data = policy.to_dict()

    # 정책 신청 기간 검토
    application = review_application_status(
        policy_data,
        today=today,
    )

    # 정책명과 추천 검토 상태
    name = display_value(
        policy_data.get("policy_name")
    )

    review_status = policy_data.get(
        "추천 상태",
        "추가 확인 필요",
    )

    
    # 정책 카드 생성
    with st.container(border=True):

        st.markdown(f"### {name}")

        col1, col2 = st.columns(2)

        # 왼쪽: 조건 검토 상태
        with col1:
            st.write(
                f"**조건 검토:** {review_status}"
            )

        # 오른쪽: 신청 기간 상태
        with col2:
            st.write(
                f"**신청 기간 상태:** {application['status']}"
            )

        st.caption(
            "지원 조건 검토와 신청 기간 상태는 "
            "각각 별도로 확인한 결과입니다."
        )

        
        # 연령·지역·관심 분야 검토
        st.markdown("**조건별 확인 결과**")

        show_review(
            "연령",
            policy_data.get("연령 검토", "미확인"),
        )

        show_review(
            "지역",
            policy_data.get("지역 검토", "미확인"),
        )

        show_review(
            "관심 분야",
            policy_data.get("분야 검토", "미확인"),
        )

        
        # 신청 기간 안내
        st.markdown("**신청 기간 안내**")

        st.write(application["reason"])

        
        # 정책 상세 정보
        with st.expander(
            "정책 상세 정보 및 추가 확인 사항"
        ):

            st.markdown("**정책 분류**")

            st.write(
                display_value(
                    policy_data.get("category")
                ),
                " / ",
                display_value(
                    policy_data.get("category_detail")
                ),
            )

            st.markdown("**지원 내용**")

            st.write(
                display_value(
                    policy_data.get("support_content")
                )
            )

            st.markdown("**신청 기간 원문**")

            st.write(
                display_value(
                    policy_data.get(
                        "application_period_text"
                    )
                )
            )

            st.markdown("**추가 지원 자격**")

            st.write(
                display_value(
                    policy_data.get("eligibility_text")
                )
            )

            # 정보가 부족하여 확인하지 못한 조건 수집
            unknown = []

            for column, label in [
                ("연령 검토", "연령"),
                ("지역 검토", "거주 지역"),
                ("분야 검토", "관심 분야"),
            ]:

                if policy_data.get(column) == "미확인":
                    unknown.append(label)

            # 미확인 항목이 있으면 안내
            if unknown:

                st.warning(
                    "추가 확인이 필요한 조건: "
                    + ", ".join(unknown)
                )

            # 신청 기간이 불명확한 경우
            if application["status"] == "확인 필요":

                st.warning(
                    "신청 기간을 확인할 수 없습니다. "
                    "공식 안내 페이지를 확인하세요."
                )

            # 최종 신청 자격 검토가 아님을 안내
            st.caption(
                "소득, 학력, 취업 상태 및 다른 자격 조건은 "
                "이 화면에서 모두 검증하지 않습니다."
            )

        
        # 공식 정책 안내 페이지 연결
        url = policy_data.get("source_url")

        if (
            isinstance(url, str)
            and url.strip().startswith(
                ("https://", "http://")
            )
        ):

            st.link_button(
                "공식 정책 안내 확인",
                url.strip(),
            )

        else:

            st.warning(
                "저장된 정책 안내 URL이 없습니다. "
                "공식 운영기관 정보를 추가 확인해야 합니다."
            )

        
        # AI 정책 요약 페이지 이동
        
        # 정책의 고유 ID 추출
        policy_id = str(
            policy_data.get("policy_id") or ""
        ).strip()

        # 정책 ID가 있을 때만 요약 페이지 이동 가능
        if policy_id:

            # 정책 카드마다 서로 다른 key 사용, 여러 카드가 표시되어도 버튼 충돌을 방지
            if st.button(
                "✨ 이 정책 AI 요약하기",
                key=f"summarize_{policy_id}",
                use_container_width=True,
            ):

                # 현재 사용자가 선택한 정책 ID를 Streamlit 세션 상태에 저장, 이 값은 AI 정책 요약 페이지에서 읽음
                st.session_state[
                    "selected_summary_policy_id"
                ] = policy_id

                # AI 정책 요약 페이지로 이동
                #
                # 이 단계에서는 OpenAI API를 호출하지 않음, 페이지 이동 후 요약 생성 버튼을 눌러야 실제 API 호출이 발생
                st.switch_page(
                    "pages/3_AI정책요약.py"
                )



# 5. Streamlit 페이지 기본 화면
st.title("💌 Catch-Up Letter")

st.subheader("나에게 맞는 청년정책 찾기")

st.caption(
    "사용자 조건과 실제 청년정책 데이터를 비교하여 "
    "추천 후보와 추가 확인이 필요한 정책을 안내합니다."
)

st.divider()

# 6. 사용자 추천 조건 입력
st.markdown("### 나의 조건")

# Form을 사용하여 검색 버튼을 누를 때 입력 조건을 한 번에 제출
with st.form("recommendation_form"):

    col1, col2 = st.columns(2)

    with col1:

        # 사용자 거주 지역
        region = st.selectbox(
            "거주 지역",
            REGIONS,
        )

    with col2:

        # 사용자 나이
        age = st.number_input(
            "나이",
            min_value=0,
            max_value=100,
            value=26,
        )

    # 관심 분야 선택
    interest = st.selectbox(
        "관심 분야",
        list(CATEGORIES.keys()),
    )

    # 추천 검색 실행 버튼
    submitted = st.form_submit_button(
        "맞춤 정책 찾기",
        type="primary",
        use_container_width=True,
    )

# 7. 사용자 입력 조건 저장

# 검색 버튼을 클릭한 경우
if submitted:

    # Streamlit 세션에 사용자 입력 조건 저장

    # 다른 페이지로 이동했다가 돌아와도 동일 브라우저 세션에서는 조건을 재사용 가능
    st.session_state["recommendation"] = {
        "region": region,
        "age": age,
        "interest": interest,
    }



# 8. 맞춤 정책 추천 실행
if "recommendation" in st.session_state:

    # 이전에 저장한 사용자 입력 조건 조회
    user = st.session_state["recommendation"]

    # SQLite 정책 데이터에 추천 엔진 적용
    df = recommend_policies(
        region=user["region"],
        age=user["age"],
        interest=user["interest"],
    )

    st.divider()

    st.markdown("### 맞춤 정책 검토 결과")

    st.caption(
        f"지역: {user['region']} · "
        f"나이: {user['age']}세 · "
        f"관심 분야: {user['interest']}"
    )

    # 등록된 정책이 없는 경우
    if df.empty:

        st.info(
            "등록된 청년정책 데이터가 없습니다."
        )

        st.stop()

    
    # 신청 기간 검토
    
    # 실행 시점의 날짜를 기준일로 사용
    today = date.today()

    # 정책마다 신청 기간을 검토하고 결과 컬럼 추가
    df["신청 상태"] = df.apply(
        lambda row: review_application_status(
            row.to_dict(),
            today=today,
        )["status"],
        axis=1,
    )

    
    # 추천 상태별 정책 분류
    matched = df[
        df["추천 상태"] == "조건 일치"
    ]

    uncertain = df[
        df["추천 상태"] == "추가 확인 필요"
    ]

    unmatched = df[
        df["추천 상태"] == "조건 불일치"
    ]

    # 결과 현황을 세 개의 카드로 표시
    c1, c2, c3 = st.columns(3)

    c1.metric(
        "조건 일치",
        len(matched),
    )

    c2.metric(
        "추가 확인 필요",
        len(uncertain),
    )

    c3.metric(
        "조건 불일치",
        len(unmatched),
    )

    st.caption(
        f"신청 기간 검토 기준일: {today.isoformat()}"
    )

    st.info(
        "조건 일치는 연령·지역·관심 분야의 비교 결과이며, "
        "최종 신청 자격을 의미하지 않습니다. "
        "모집 상태도 별도로 확인해야 합니다."
    )

    
    # 추천 후보 표시
    st.markdown("### 추천 후보")

    # 명확히 불일치하지 않는 정책만 사용자에게 표시
    visible = df[
        df["추천 상태"] != "조건 불일치"
    ].copy()

    if visible.empty:

        st.warning(
            "현재 입력한 조건에서 추천하거나 "
            "추가 확인할 정책이 없습니다."
        )

    else:

        
        # 조건 검토 상태 필터
        status_filter = st.selectbox(
            "조건 검토 상태",
            [
                "전체",
                "조건 일치",
                "추가 확인 필요",
            ],
        )

        
        # 신청 기간 상태 필터
        application_filter = st.selectbox(
            "신청 기간 상태",
            [
                "전체",
                "모집 중",
                "모집 예정",
                "모집 종료",
                "확인 필요",
            ],
        )

        # 조건 검토 필터 적용
        if status_filter != "전체":

            visible = visible[
                visible["추천 상태"] == status_filter
            ]

        # 신청 기간 필터 적용
        if application_filter != "전체":

            visible = visible[
                visible["신청 상태"] == application_filter
            ]

        # 필터 적용 후 정책 개수 표시
        st.write(
            f"표시할 정책: {len(visible)}건"
        )

        if visible.empty:

            st.info(
                "선택한 필터 조건에 해당하는 정책이 없습니다."
            )

        else:

            
            # 정책 카드 출력 개수
            

            # 한 번에 표시할 정책 수를 제한
            # 처음에는 최대 10건 표시
            limit = st.number_input(
                "한 번에 표시할 정책 수",
                min_value=1,
                max_value=30,
                value=10,
            )

            
            # 정책별 카드 출력
            

            for _, policy in visible.head(limit).iterrows():

                # 각 정책 카드 안에 AI 요약 이동 버튼도 포함되어 있음
                show_policy_card(
                    policy,
                    today,
                )

            # 더 많은 검색 결과가 존재하는 경우
            if len(visible) > limit:

                st.caption(
                    f"전체 {len(visible)}건 중 "
                    f"{limit}건을 표시하고 있습니다."
                )

    
    # 9. 최종 안내
    st.divider()

    st.caption(
        "Catch-Up Letter는 정책 탐색을 돕는 서비스입니다. "
        "실제 신청 자격과 모집 상태는 "
        "공식 운영기관에서 확인해 주세요."
    )
